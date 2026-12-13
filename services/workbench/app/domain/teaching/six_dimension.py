"""六维学情分析：按《学情分析六维量化规格》计算，缺数据的维度不出分。

规则要点：
- 时间衰减 w(t)=2^(-Δt/30)；
- 难度权重 1/1.5/2；
- 置信度 conf=min(1,n/5)；
- 有效作答剔除：用时低于班级中位用时 20%（无用时数据时不剔除，标“未校验”）；
- 缺任何一个子项的维度标“未计算”，不填默认分；
- 只输出班级聚合，不输出个人明细。
"""

from __future__ import annotations

import json
import math
import uuid
from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.core.clock import now, now_iso
from app.core.db import Database
from app.domain.teaching import score_statistics, survey_defs

HALF_LIFE_DAYS = 30
DEFAULT_TIMEZONE = "Asia/Shanghai"
BLOOM_ALPHA = {1: 0.10, 2: 0.15, 3: 0.20, 4: 0.20, 5: 0.15, 6: 0.20}
DIFFICULTY_WEIGHT = {1: 1.0, 2: 1.5, 3: 2.0}


def _local_today(timezone: str = DEFAULT_TIMEZONE) -> date:
    """今天按配置时区算：不要用本机时区，也不要用 UTC。"""
    try:
        zone = ZoneInfo(timezone)
    except Exception:  # 时区配置写错时退回产品默认值
        zone = ZoneInfo(DEFAULT_TIMEZONE)
    return now().astimezone(zone).date()


def _days(value: str, timezone: str = DEFAULT_TIMEZONE) -> float:
    try:
        moment = datetime.fromisoformat(str(value).replace("Z", "+00:00")).date()
    except ValueError:
        return 0.0
    return max(0.0, (_local_today(timezone) - moment).days)


def _weight(value: str, timezone: str = DEFAULT_TIMEZONE) -> float:
    return 2 ** (-_days(value, timezone) / HALF_LIFE_DAYS)


def _conf(n: int) -> float:
    return min(1.0, n / 5)


def _score(value: float) -> float:
    return round(max(0.0, min(100.0, value)), 1)


def _valid_attempts(rows: list[dict]) -> tuple[list[dict], bool]:
    """按题统计用时中位数，剔除低于 20% 的作答；无用时数据时返回全部并标记未校验。"""
    timed = [row for row in rows if row.get("time_spent_sec")]
    if not timed:
        return rows, False
    by_question: dict[str, list[int]] = {}
    for row in timed:
        by_question.setdefault(str(row["question_no"]), []).append(int(row["time_spent_sec"]))
    medians = {key: sorted(values)[len(values) // 2] for key, values in by_question.items() if values}
    kept = []
    for row in rows:
        seconds = row.get("time_spent_sec")
        if not seconds:
            kept.append(row)
            continue
        median = medians.get(str(row["question_no"]), 0)
        if median and int(seconds) < median * 0.2:
            continue
        kept.append(row)
    return kept, True


def _mastery(rows: list[dict], timezone: str = DEFAULT_TIMEZONE) -> tuple[float | None, dict[str, float], int]:
    grouped: dict[str, list[dict]] = {}
    for row in rows:
        for kp in json.loads(row["kp_ids"] or "[]"):
            grouped.setdefault(str(kp), []).append(row)
    values: dict[str, float] = {}
    for kp, items in grouped.items():
        total = 0.0
        hit = 0.0
        for item in items:
            weight = _weight(item["answered_at"], timezone) * DIFFICULTY_WEIGHT.get(int(item["difficulty"] or 1), 1.0)
            total += weight
            hit += weight * (1.0 if int(item["correct"]) else 0.0)
        if total > 0:
            values[kp] = _score(hit / total * 100)
    if not values:
        return None, {}, 0
    return _score(sum(values.values()) / len(values)), values, len(rows)


def _retention(rows: list[dict], timezone: str = DEFAULT_TIMEZONE) -> tuple[float | None, str]:
    if not rows:
        return None, "无作答"
    # 没有“学习发生日”，用最近 2 天与 7 天前分别近似近/远两次观测。
    recent = [row for row in rows if _days(row["answered_at"], timezone) <= 2]
    older = [row for row in rows if _days(row["answered_at"], timezone) >= 7]
    if not recent or not older:
        return 100.0, "样本不足，按规格默认 R=100 待观察；当前用≤2天/≥7天作答近似学习后观测"
    near = sum(int(row["correct"]) for row in recent) / len(recent) * 100
    far = sum(int(row["correct"]) for row in older) / len(older) * 100
    return _score(min(100.0, far / max(near, 20) * 100)), ""


def _gap(db: Database, mastery: dict[str, float], conf: float) -> tuple[float | None, str]:
    if conf < 0.6:
        return None, "置信度不足（conf < 0.6），前置缺口 G 不计算"
    graph = db.query("SELECT kp_id, prereq_kp_id FROM analysis_kp_graph")
    if not graph:
        return None, "未配置知识点前置关系（kp_graph），G 未计算"
    parents: dict[str, set[str]] = {}
    for row in graph:
        parents.setdefault(str(row["kp_id"]), set()).add(str(row["prereq_kp_id"]))
    if not parents:
        return None, "前置关系为空"

    def ancestors(kp: str) -> set[str]:
        found: set[str] = set()
        stack = list(parents.get(kp, set()))
        while stack:
            current = stack.pop()
            if current in found:
                continue
            found.add(current)
            stack.extend(parents.get(current, set()))
        return found

    prerequisites: set[str] = set()
    for kp in mastery:
        prerequisites |= ancestors(kp)
    if not prerequisites:
        return None, "当前知识点没有可追溯的前置关系"
    unmastered = sum(1 for prereq in prerequisites if mastery.get(prereq, 0) < 60)
    return _score(unmastered / len(prerequisites) * 100), ""


def _student_where(student_id: str) -> tuple[str, tuple]:
    return (" AND student_id = ?", (student_id,)) if student_id else ("", ())


def _behavior(db: Database, class_id: str, student_id: str = "", subject: str = "") -> dict | None:
    clause, extra = _student_where(student_id)
    if subject:
        clause += " AND subject = ?"
        extra = (*extra, subject)
    rows = db.query("SELECT * FROM analysis_behaviors WHERE class_id = ?" + clause, (class_id, *extra))
    if not rows:
        return None
    effective = sum(float(row["effective_minutes"] or 0) for row in rows)
    planned = sum(float(row["planned_minutes"] or 0) for row in rows)
    correction_done = sum(int(row["corrections_done"] or 0) for row in rows)
    correction_total = sum(int(row["corrections_total"] or 0) for row in rows)
    second = [float(row["second_correct_rate"]) for row in rows if row["second_correct_rate"] is not None]
    tasks_done = sum(int(row["tasks_done"] or 0) for row in rows)
    tasks_planned = sum(int(row["tasks_planned"] or 0) for row in rows)
    reviews = sum(int(row["reviews"] or 0) for row in rows)
    e = min(100.0, effective / planned * 100) if planned > 0 else None
    c = (0.6 * (correction_done / correction_total) + 0.4 * (sum(second) / len(second) if second else 0.0)) * 100 if correction_total > 0 and second else None
    p = tasks_done / tasks_planned * 100 if tasks_planned > 0 else None
    m = min(100.0, reviews / effective * 1000) if effective > 0 else None
    return {"E": e, "C": c, "P": p, "M": m, "count": len(rows)}


def _latest_survey_round(db: Database, class_id: str) -> str:
    row = db.query_one(
        "SELECT id FROM analysis_survey_rounds WHERE class_id = ? ORDER BY created_at DESC, id DESC LIMIT 1",
        (class_id,),
    )
    return str(row["id"]) if row else ""


def _survey_alphas(db: Database, class_id: str, round_id: str) -> dict[str, float]:
    """按最近一轮、跨学生算各构念 Cronbach α；仅 source='student' 且多题(≥3)参与。"""
    rows = db.query(
        "SELECT scale, item_scores FROM analysis_surveys "
        "WHERE class_id = ? AND source = 'student' AND survey_round = ?",
        (class_id, round_id),
    )
    by_scale: dict[str, list[list[float]]] = {}
    for row in rows:
        scale = str(row["scale"])
        if scale not in ("efficacy", "attribution", "mindset", "anxiety"):
            continue
        scores = [float(item) for item in json.loads(row["item_scores"] or "[]")]
        if len(scores) < 3:
            continue
        by_scale.setdefault(scale, []).append(survey_defs.score_scale(scores, scale))
    result: dict[str, float] = {}
    for scale, matrix in by_scale.items():
        alpha = survey_defs.cronbach_alpha(matrix)
        if alpha is not None:
            result[scale] = alpha
    return result


def _surveys(db: Database, class_id: str, student_id: str = "") -> dict | None:
    """D5 情意量表：只接受「学生自陈（最近一轮，多题）」或「手动导入标准化量表（alpha≥0.7）」。

    单题数据（len<2）与教师观察（source='teacher'）不再冒充量表，一律不计入 D5。
    """
    clause, extra = _student_where(student_id)
    round_id = _latest_survey_round(db, class_id)
    rows: list[dict] = []
    if round_id:
        rows += db.query(
            "SELECT student_id, scale, item_scores FROM analysis_surveys "
            "WHERE class_id = ? AND source = 'student' AND survey_round = ?" + clause,
            (class_id, round_id, *extra),
        )
    rows += db.query(
        "SELECT student_id, scale, item_scores FROM analysis_surveys "
        "WHERE class_id = ? AND source = 'manual' AND alpha >= 0.7" + clause,
        (class_id, *extra),
    )
    if not rows:
        return None
    alphas = _survey_alphas(db, class_id, round_id) if round_id else {}
    by_scale: dict[str, list[float]] = {}
    students: set[str] = set()
    for row in rows:
        students.add(str(row["student_id"]))
        scale = str(row["scale"])
        if scale not in ("efficacy", "attribution", "mindset", "anxiety"):
            continue
        scores = [float(item) for item in json.loads(row["item_scores"] or "[]")]
        if len(scores) < 2:
            continue
        by_scale.setdefault(scale, []).append(survey_defs.scale_mean(scores, scale))
    if not by_scale:
        return None

    def convert(scale: str) -> float | None:
        values = by_scale.get(scale)
        if not values:
            return None
        alpha = alphas.get(scale)
        if alpha is not None and alpha < 0.7:
            return None  # 学生自陈信度不足，不合成
        return round(sum(values) / len(values), 1)

    return {"efficacy": convert("efficacy"), "attribution": convert("attribution"),
            "mindset": convert("mindset"), "anxiety": convert("anxiety"),
            "count": len(rows), "students": len(students), "alphas": alphas}


def _trend(db: Database, class_id: str, student_id: str = "", subject: str = "",
           timezone: str = DEFAULT_TIMEZONE) -> dict | None:
    clause, extra = _student_where(student_id)
    if subject:
        clause += " AND subject = ?"
        extra = (*extra, subject)
    # 决策点 1：有年级常模时用年级排名百分位（成绩诊断模块），替代班内标准化
    grade_pct = score_statistics.percentile_rank(db, class_id, student_id, subject)
    rows = db.query("SELECT exam_on, score, full_score FROM analysis_exams WHERE class_id = ?" + clause + " ORDER BY exam_on", (class_id, *extra))
    if len(rows) < 6:
        return None
    rows = rows[-6:]
    percents = [float(row["score"]) / max(1.0, float(row["full_score"])) * 100 for row in rows]
    # 无年级常模时用班内标准化代替，报告中明确标注。
    mean = sum(percents) / len(percents)
    sd = math.sqrt(sum((value - mean) ** 2 for value in percents) / len(percents)) or 1.0
    ts = [50 + 10 * (value - mean) / sd for value in percents]
    today = _local_today(timezone)
    days = [max(0.0, (today - datetime.fromisoformat(str(row["exam_on"])).date()).days) for row in rows]
    x = [-day / 30 for day in days]
    x_mean = sum(x) / len(x)
    y_mean = sum(ts) / len(ts)
    denom = sum((value - x_mean) ** 2 for value in x)
    slope = sum((x[i] - x_mean) * (ts[i] - y_mean) for i in range(len(x))) / denom if denom else 0.0
    trend = _score(50 + 50 * slope / 5)
    stability = _score(100 - 3 * (sum((value - y_mean) ** 2 for value in ts) / len(ts)) ** 0.5)
    return {"trend": trend, "stability": stability, "slope": slope, "count": len(rows), "grade_pct": grade_pct}


def _structure(rows: list[dict]) -> float | None:
    buckets = {1: [], 2: [], 3: []}
    for row in rows:
        buckets.setdefault(int(row["difficulty"] or 1), []).append(int(row["correct"]))
    rates = {level: (sum(values) / len(values) * 100 if values else None) for level, values in buckets.items()}
    if rates[1] is None or rates[2] is None or rates[3] is None:
        return None
    return _score(0.4 * rates[1] + 0.4 * rates[2] + 0.2 * rates[3])


# 已撤销的发布不计入六维统计（回收与统计随撤销一起下架）。
_CANCELLED = (" AND NOT EXISTS(SELECT 1 FROM homework_sets s WHERE s.id = analysis_attempts.set_id"
              " AND s.status = 'cancelled')")


def layer_summary(db: Database, class_id: str, timezone: str = DEFAULT_TIMEZONE) -> list[dict]:
    """按学生知识掌握度做四档分档（优/良/中/待提升，阈值见口径底座），只返回层级汇总，不返回个人排名。"""
    rows = [dict(row) for row in db.query("SELECT * FROM analysis_attempts WHERE class_id = ?" + _CANCELLED, (class_id,))]
    by_student: dict[str, list[dict]] = {}
    for row in rows:
        by_student.setdefault(str(row["student_id"]), []).append(row)
    scored = []
    for student_id, items in by_student.items():
        total = hit = 0.0
        for item in items:
            weight = _weight(item["answered_at"], timezone) * DIFFICULTY_WEIGHT.get(int(item["difficulty"] or 1), 1.0)
            total += weight
            hit += weight * (1.0 if int(item["correct"]) else 0.0)
        if total > 0:
            scored.append((student_id, hit / total * 100))
    if not scored:
        return []
    count = len(scored)
    groups = [
        ("excellent", "优", [s for s in scored if s[1] >= 85]),
        ("good", "良", [s for s in scored if 70 <= s[1] < 85]),
        ("middle", "中", [s for s in scored if 60 <= s[1] < 70]),
        ("improving", "待提升", [s for s in scored if s[1] < 60]),
    ]
    result = []
    for key, name, items in groups:
        if not items:
            continue
        result.append({
            "key": key,
            "name": name,
            "student_count": len(items),
            "share": round(len(items) / count * 100),
            "avg_mastery": round(sum(value for _id, value in items) / len(items), 1),
        })
    return result


def _risk_hits(db: Database, class_id: str, student_id: str, values: list[dict]) -> list[str]:
    """规格 §6.2 的四条风险规则；数据不足不命中，不补默认值。"""
    hits: list[str] = []
    if len(values) >= 3:
        for key, label in (("d1", "掉队"), ("d3", "掉队")):
            latest, middle, oldest = values[0].get(key), values[1].get(key), values[2].get(key)
            if latest is not None and middle is not None and oldest is not None and latest < middle < oldest and oldest - latest > 5:
                hits.append("掉队（" + ("D1" if key == "d1" else "D3") + " 连续下降）")
                break
    clause, extra = _student_where(student_id)
    behavior_rows = db.query("SELECT day, effective_minutes, planned_minutes FROM analysis_behaviors WHERE class_id = ?" + clause + " ORDER BY day", (class_id, *extra))
    weekly: dict[str, list[float]] = {}
    for row in behavior_rows:
        try:
            week = datetime.fromisoformat(str(row["day"])[:10]).isocalendar()[:2]
        except ValueError:
            continue
        key = f"{week[0]}-{week[1]:02d}"
        planned = float(row["planned_minutes"] or 0)
        if planned > 0:
            weekly.setdefault(key, []).append(min(100.0, float(row["effective_minutes"] or 0) / planned * 100))
    weekly_e = [sum(items) / len(items) for items in weekly.values()]
    if len(weekly_e) >= 3 and weekly_e[-1] < weekly_e[-2] * 0.8 and weekly_e[-2] < weekly_e[-3] * 0.8:
        hits.append("倦怠（D4 连续两周下降 >20%）")

    recent = [row for row in values if row.get("computed_at") and _days(row["computed_at"]) <= 30]
    if len(recent) >= 2:
        def overall(row):
            items = [row.get(key) for key in ("d1", "d2", "d3", "d4", "d5")]
            items = [float(item) for item in items if item is not None]
            return sum(items) / len(items) if items else None
        newest, oldest = overall(recent[0]), overall(recent[-1])
        try:
            newest_mbar = json.loads(recent[0].get("detail") or "{}").get("mbar")
            oldest_mbar = json.loads(recent[-1].get("detail") or "{}").get("mbar")
        except (TypeError, ValueError):
            newest_mbar = oldest_mbar = None
        if newest is not None and oldest is not None and abs(newest - oldest) < 2 and newest_mbar is not None and oldest_mbar is not None and newest_mbar <= oldest_mbar:
            hits.append("停滞（30 天内综合分变化 <2 且 M̄ 无提升）")

    # 行为信号：任务完成率连续下降（客观行为信号，非心理测量，无量表时仍可预警）
    clauses, extras = _student_where(student_id)
    behavior_rows = db.query("SELECT day, tasks_done, tasks_planned FROM analysis_behaviors WHERE class_id = ?" + clauses + " ORDER BY day", (class_id, *extras))
    weekly_tasks: dict[str, list[float]] = {}
    for row in behavior_rows:
        try:
            week = datetime.fromisoformat(str(row["day"])[:10]).isocalendar()[:2]
        except ValueError:
            continue
        key = f"{week[0]}-{week[1]:02d}"
        planned = float(row["tasks_planned"] or 0)
        if planned > 0:
            weekly_tasks.setdefault(key, []).append(min(100.0, float(row["tasks_done"] or 0) / planned * 100))
    weekly_t = [sum(items) / len(items) for items in weekly_tasks.values()]
    if len(weekly_t) >= 3 and weekly_t[-1] < weekly_t[-2] < weekly_t[-3]:
        hits.append("行为信号预警（任务完成率连续下降）")
    return hits


def _class_structure(db: Database, class_id: str) -> dict | None:
    rows = db.query(
        "SELECT student_id, score, full_score, exam_on FROM analysis_exams WHERE class_id = ? ORDER BY exam_on DESC",
        (class_id,),
    )
    if not rows:
        return None
    latest = rows[0]
    latest_on = str(latest["exam_on"])
    by_student: dict[str, list[float]] = {}
    for row in rows:
        if str(row["exam_on"]) != latest_on:
            continue
        full = float(row["full_score"] or 0)
        if full > 0:
            by_student.setdefault(str(row["student_id"]), []).append(float(row["score"]) / full * 100)
    rates = [sum(values) / len(values) for values in by_student.values() if values]
    if not rates:
        return None
    mean = sum(rates) / len(rates)
    variance = sum((value - mean) ** 2 for value in rates) / len(rates)
    return {"exam_on": latest_on, "count": len(rates), "mean": _score(mean), "std": _score(math.sqrt(variance))}


def _focus_counts(db: Database, class_id: str) -> dict | None:
    rows = db.query(
        "SELECT student_id, score, full_score, exam_on FROM analysis_exams WHERE class_id = ? ORDER BY exam_on DESC",
        (class_id,),
    )
    if not rows:
        return None
    latest_on = str(rows[0]["exam_on"])
    by_student: dict[str, list[float]] = {}
    for row in rows:
        if str(row["exam_on"]) != latest_on:
            continue
        full = float(row["full_score"] or 0)
        if full > 0:
            by_student.setdefault(str(row["student_id"]), []).append(float(row["score"]) / full * 100)
    rates = [sum(values) / len(values) for values in by_student.values() if values]
    if not rates:
        return None
    pass_near = sum(1 for value in rates if 55 <= value < 60)
    excellent_near = sum(1 for value in rates if 82 <= value < 85)
    low = sum(1 for value in rates if value < 40)
    return {
        "exam_on": latest_on,
        "student_count": len(rates),
        "pass_near": pass_near,
        "excellent_near": excellent_near,
        "low": low,
        "attention_total": pass_near + excellent_near,
    }


def report(db: Database, class_id: str, student_id: str = "", subject: str = "",
            timezone: str = DEFAULT_TIMEZONE) -> dict:
    students = {str(row["id"]) for row in db.query("SELECT id FROM class_edu_students WHERE class_id = ? AND deleted_at IS NULL", (class_id,))}
    clause, extra = _student_where(student_id)
    if subject:
        clause += " AND subject = ?"
        extra = (*extra, subject)
    rows = [dict(row) for row in db.query("SELECT * FROM analysis_attempts WHERE class_id = ?" + clause + _CANCELLED, (class_id, *extra))]
    rows, valid_checked = _valid_attempts(rows)
    mastery, kp_values, attempts_n = _mastery(rows, timezone)
    # 决策点 1：优先用成绩诊断模块的考试知识点掌握度（A+ 级证据），缺考试数据时回退作业作答
    exam_mastery = score_statistics.kp_mastery(db, class_id, student_id, subject)
    if exam_mastery:
        kp_values = {**kp_values, **exam_mastery}  # 考试掌握度覆盖作业作答
        mastery = _score(sum(kp_values.values()) / len(kp_values))
        attempts_n = max(attempts_n, len(exam_mastery))
    conf = _conf(attempts_n)
    retention, retention_note = _retention(rows, timezone)
    gap, gap_note = _gap(db, kp_values, conf)
    dimensions = []
    reasons: list[str] = []

    if mastery is None:
        d1 = None
        reasons.append("D1：没有带知识点标签的作答，未计算")
    else:
        reasons.append("D1：未提供课标课时占比，M̄ 按知识点等权平均")
        if gap is None:
            d1 = None
            reasons.append("D1：缺前置知识关系，" + gap_note)
        else:
            d1 = _score(0.5 * mastery + 0.3 * retention + 0.2 * (100 - gap))
    dimensions.append({"key": "D1", "name": "知识掌握", "value": d1, "conf": conf, "detail": {"Mbar": mastery, "R": retention, "G": gap}, "note": retention_note + ("；" + gap_note if gap_note else "")})

    bloom: dict[int, list[bool]] = {}
    solo = []
    scenario: dict[str, list[bool]] = {"常规": [], "新情境": []}
    for row in rows:
        if row["bloom_level"]:
            bloom.setdefault(int(row["bloom_level"]), []).append(bool(row["correct"]))
        if row["solo_level"] is not None:
            solo.append(float(row["solo_level"]))
        if row["scenario_type"] in scenario:
            scenario[str(row["scenario_type"])].append(bool(row["correct"]))
    if not bloom or not solo or not scenario["常规"] or not scenario["新情境"]:
        d2 = None
        reasons.append("D2：缺 bloom/SOLO/情境标注之一，未计算")
    else:
        bbar = sum(BLOOM_ALPHA[level] * (sum(values) / len(values) * 100) for level, values in bloom.items())
        s = sum(solo) / len(solo) / 4 * 100
        regular = sum(scenario["常规"]) / len(scenario["常规"]) * 100
        novel = sum(scenario["新情境"]) / len(scenario["新情境"]) * 100
        if regular < 20:
            d2 = None
            reasons.append("D2：常规题正确率 < 20%，迁移比 T 不参与合成，D2 未计算")
        else:
            t = max(0.0, min(100.0, novel / regular * 100))
            d2 = _score(0.6 * bbar + 0.2 * s + 0.2 * t)
    dimensions.append({"key": "D2", "name": "认知与能力", "value": d2, "conf": conf, "detail": {}, "note": ""})

    trend = _trend(db, class_id, student_id, subject, timezone)
    structure = _structure(rows)
    target_row = db.query_one("SELECT target_score FROM analysis_student_targets WHERE student_id = ?", (student_id,)) if student_id else db.query_one("SELECT target_score FROM analysis_targets WHERE class_id = ?", (class_id,))
    target = float(target_row["target_score"]) if target_row else None
    if trend is None or structure is None or target is None:
        d3 = None
        if trend is None or structure is None:
            reasons.append("D3：缺至少 6 次测验或三档难度作答，未计算")
        else:
            reasons.append("D3：缺教师设定的目标分，未计算")
    else:
        latest = db.query_one(
            "SELECT score, full_score FROM analysis_exams WHERE class_id = ?" + clause + " ORDER BY exam_on DESC LIMIT 1", (class_id, *extra)
        )
        actual = float(latest["score"]) / max(1.0, float(latest["full_score"])) * 100 if latest else 0.0
        goal = _score(actual / max(1.0, target) * 100)
        if trend.get("grade_pct") is not None:
            trend_value = trend["grade_pct"]
            reasons.append("D3：有年级常模，趋势用年级排名百分位")
        else:
            trend_value = trend["trend"]
            reasons.append("D3：无年级常模，趋势用班内标准化替代")
        d3 = _score(0.35 * trend_value + 0.25 * trend["stability"] + 0.25 * structure + 0.15 * goal)
    dimensions.append({"key": "D3", "name": "学业表现与趋势", "value": d3, "conf": _conf(trend["count"] if trend else 0), "detail": {}, "note": ""})

    behavior = _behavior(db, class_id, student_id, subject)
    if behavior is None:
        d4 = None
        reasons.append("D4：没有学习行为记录，未计算")
    else:
        if all(behavior[key] is not None for key in ("E", "C", "P", "M")):
            d4 = _score(0.3 * behavior["E"] + 0.3 * behavior["C"] + 0.25 * behavior["P"] + 0.15 * behavior["M"])
        else:
            d4 = None
            reasons.append("D4：行为子项不齐，未计算")
    dimensions.append({"key": "D4", "name": "学习行为与投入", "value": d4, "conf": _conf(behavior["count"] if behavior else 0), "detail": behavior or {}, "note": ""})

    # D5：有完整标准化量表（各构念 α≥0.7）时计算量表分；
    # 无量表时不出 D5 分，只把可观察行为事实放进 detail，供教师参考。
    surveys = _surveys(db, class_id, student_id) if not subject else None
    behavior_facts = _behavior(db, class_id, student_id) if not subject else None
    if subject:
        d5 = None
        reasons.append("D5：单科视图不计算")
    elif surveys and all(surveys.get(key) is not None for key in ("efficacy", "attribution", "mindset", "anxiety")):
        d5 = _score(0.3 * surveys["efficacy"] + 0.3 * surveys["attribution"] + 0.2 * surveys["mindset"] + 0.2 * (100 - surveys["anxiety"]))
        reasons.append("D5：使用标准化量表（各构念 α ≥ 0.7），仅作教师参考")
    else:
        d5 = None
        reasons.append("D5 为事实维度：没有标准化量表时只报可观察行为事实（发言、求助、订正闭环、提交、耗时），不出心理评分")
    detail = {"survey_reference": surveys or None, "behavior_facts": behavior_facts or None}
    dimensions.append({"key": "D5", "name": "情意态度", "value": d5, "conf": _conf(behavior["count"] if behavior else 0), "detail": detail, "note": "可观察行为事实，非心理测量；无完整标准化量表时不出 D5 分"})

    snapshots = [] if subject else db.query("SELECT d1,d2,d3,d4,d5,d6,computed_at,detail FROM analysis_snapshots WHERE class_id = ?" + clause + " ORDER BY computed_at DESC LIMIT 4", (class_id, *extra))
    values = [dict(row) for row in snapshots if all(row[key] is not None for key in ("d1", "d2", "d3", "d4", "d5"))]
    risk_hits: list[str] = []
    risk_level = None
    if len(values) < 4:
        d6 = None
        reasons.append("D6：六维快照不足（规格要求近 4 期可比较数据），未计算")
    else:
        risk_hits = _risk_hits(db, class_id, student_id, values)
        # D6 不再出 0-100 分：趋势已归 D3，本维度只输出风险信号 + 等级（避免重复计趋势）
        d6 = None
        risk_level = "预警" if len(risk_hits) >= 2 else ("关注" if len(risk_hits) == 1 else "无")
    dimensions.append({"key": "D6", "name": "风险与预警", "value": d6, "conf": _conf(len(values)), "detail": {"risk": risk_hits if len(values) >= 4 else [], "risk_level": risk_level}, "note": "；".join(risk_hits)})

    computed = [item for item in dimensions if item["value"] is not None]
    weakest = min(computed, key=lambda item: item["value"]) if computed else None
    return {
        "class_id": class_id,
        "student_count": len(students),
        "attempts": attempts_n,
        "valid_time_checked": valid_checked,
        "dimensions": dimensions,
        "weakest": weakest,
        "student_id": student_id,
        "subject": subject,
        "scope": "subject" if subject else "class",
        "layers": layer_summary(db, class_id, timezone) if not student_id and not subject else [],
        "conf": conf,
        "reasons": reasons,
        "limitations": [
            "学生个人报告" if student_id else "班级聚合报告",
            "D1 的保持度样本不足时按规格默认 100；前置缺口需要知识点图谱",
            "D3 无年级常模时用班内标准化替代，结论仅作校内参考",
            "D5 采用可观察行为事实（投入/订正/执行），量表分仅作教师参考、不下心理评价结论",
            "D4/D5/D6 合成公式与风险规则按规格 §4/§5/§6.2 执行",
            "背景变量（睡眠、家庭支持、班级氛围）永不打分",
        ],
        "class_structure": _class_structure(db, class_id) if not student_id and not subject else None,
        "focus_counts": _focus_counts(db, class_id) if not student_id and not subject else None,
        "knowledge_points": [
            {"kp": key, "mastery": value}
            for key, value in sorted(kp_values.items(), key=lambda item: item[1])
        ],
        "gates": [
            {"key": "attempts", "label": "结构化作答明细", "ok": attempts_n > 0},
            {"key": "valid", "label": "无效作答剔除", "ok": valid_checked},
            {"key": "conf", "label": "有效观测次数满足 conf", "ok": conf >= 0.6},
            {"key": "d5", "label": "D5 数据口径（量表 α≥0.7 或行为事实）", "ok": d5 is not None or bool(behavior_facts and any(behavior_facts.get(key) is not None for key in ("E", "C", "P", "M")))},
            {"key": "consent", "label": "个体数据授权（班级聚合无需）", "ok": not student_id},
        ],
    }


# ---- 快照 ----


def _insert_snapshot(db: Database, class_id: str, student_id: str, period: str, data: dict, stamp: str) -> None:
    values = {item["key"].lower(): item["value"] for item in data["dimensions"]}
    detail = {
        "reasons": data["reasons"],
        "mbar": next((item.get("detail", {}).get("Mbar") for item in data["dimensions"] if item["key"] == "D1"), None),
    }
    db.execute(
        """INSERT INTO analysis_snapshots
               (id, class_id, student_id, period, d1, d2, d3, d4, d5, d6, conf, detail, computed_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            uuid.uuid4().hex, class_id, student_id, period,
            values.get("d1"), values.get("d2"), values.get("d3"), values.get("d4"),
            values.get("d5"), values.get("d6"),
            data["conf"], json.dumps(detail, ensure_ascii=False), stamp,
        ),
    )


def save_snapshots(db: Database, class_id: str, *, period: str = "",
                   timezone: str = DEFAULT_TIMEZONE) -> dict:
    """写班级级与学生级快照。

    学生视图按 student_id 过滤快照；只写班级级快照时，学生六维永远是"未计算"。
    """
    stamp = now_iso()
    period = str(period or stamp[:7])
    class_data = report(db, class_id, timezone=timezone)
    _insert_snapshot(db, class_id, "", period, class_data, stamp)
    students = db.query(
        "SELECT id FROM class_edu_students WHERE class_id = ? AND deleted_at IS NULL ORDER BY id",
        (class_id,),
    )
    for row in students:
        student_id = str(row["id"])
        data = report(db, class_id, student_id, timezone=timezone)
        _insert_snapshot(db, class_id, student_id, period, data, stamp)
    return {"saved": True, "period": period, "student_count": len(students), "report": class_data}
