"""成绩诊断统计层：把考试/作业原始数据聚合成确定性统计量，供技能层 LLM 成文。

设计约定（对齐《成绩诊断报告框架与Prompt模板》）：
- 只用确定性算术，不调用模型；结论与措辞由技能层 LLM 生成。
- 缺数据标 None 或注明，绝不编造。
- 得分率统一用百分比（0-100），避免满分不同无法横向比较。
- 排名为教师端诊断专用，不出现在任何对家长/学生/评优的通道。
- 分层与需重点关注只用「优/良/中/待提升」「需重点关注（距及格/优秀线 ±3 分）」等中性措辞，不贴标签（口径见 `_shared/caliber-spec.md`）。
"""

from __future__ import annotations

import json
import statistics
from datetime import date, datetime

from app.core.db import Database

PASS_RATE = 60.0        # 及格线（得分率 %）
GOOD_RATE = 70.0        # 良档下界（得分率 %）
EXCELLENT_RATE = 85.0   # 优秀线（得分率 %）
LOW_RATE = 40.0         # 低分线（得分率 %）
CRITICAL_PASS = 5.0     # 及格临界带宽（±5 分，按满分 100 折算为得分率 ±5）
CRITICAL_EXCELLENT = 3.0  # 优秀临界带宽（±3）
D_BAND = 0.27           # 区分度高低分组比例


def _rate(score: float, full: float) -> float:
    """得分率（%），满分缺省或为 0 时返回 None。"""
    try:
        full = float(full)
    except (TypeError, ValueError):
        return None
    if full <= 0:
        return None
    try:
        return round(float(score) / full * 100, 1)
    except (TypeError, ValueError):
        return None


def _mean(values: list[float]) -> float | None:
    return round(statistics.mean(values), 1) if values else None


def _median(values: list[float]) -> float | None:
    return round(statistics.median(values), 1) if values else None


def _std(values: list[float]) -> float | None:
    if len(values) < 2:
        return None
    return round(statistics.stdev(values), 1)


def _histogram(rates: list[float]) -> list[dict]:
    """按 10 分一档的得分率分布（0-10…90-100）。"""
    buckets: dict[int, int] = {}
    for rate in rates:
        key = min(9, int(rate // 10))
        buckets[key] = buckets.get(key, 0) + 1
    return [
        {"range": f"{low}-{high}", "low": low, "high": high, "count": buckets.get(low // 10, 0)}
        for low, high in ((0, 9.9), (10, 19.9), (20, 29.9), (30, 39.9), (40, 49.9), (50, 59.9), (60, 69.9), (70, 79.9), (80, 89.9), (90, 100))
    ]


# ---------------------------------------------------------------------------
# 试卷头与题目
# ---------------------------------------------------------------------------

def paper_meta(db: Database, paper_id: str) -> dict | None:
    row = db.query_one("SELECT * FROM exam_papers WHERE id = ?", (paper_id,))
    if row is None:
        return None
    questions = db.query(
        "SELECT question_no, full_score, kp_ids FROM exam_paper_questions WHERE paper_id = ? ORDER BY question_no",
        (paper_id,),
    )
    return {
        "id": str(row["id"]),
        "class_id": str(row["class_id"]),
        "name": str(row["name"]),
        "subject": str(row["subject"]),
        "exam_on": str(row["exam_on"]),
        "full_score": float(row["full_score"]),
        "grade_count": int(row["grade_count"] or 0),
        "questions": [
            {
                "question_no": str(q["question_no"]),
                "full_score": float(q["full_score"]),
                "kp_ids": [str(k) for k in json.loads(q["kp_ids"] or "[]")],
            }
            for q in questions
        ],
    }


# ---------------------------------------------------------------------------
# 模块一：大考/段考
# ---------------------------------------------------------------------------

def _load_exam_scores(db: Database, paper_id: str) -> list[dict]:
    return [dict(row) for row in db.query("SELECT * FROM exam_scores WHERE paper_id = ?", (paper_id,))]


def _load_question_scores(db: Database, paper_id: str) -> dict[str, dict[str, float]]:
    """返回 {student_id: {question_no: score}}。"""
    rows = db.query("SELECT student_id, question_no, score FROM exam_question_scores WHERE paper_id = ?", (paper_id,))
    out: dict[str, dict[str, float]] = {}
    for row in rows:
        out.setdefault(str(row["student_id"]), {})[str(row["question_no"])] = float(row["score"] or 0)
    return out


def _knowledge_rates(db: Database, paper_id: str, qs: dict[str, dict[str, float]]) -> list[dict]:
    """按知识点聚合得分率（sum score / sum full），从低到高排序。"""
    questions = db.query("SELECT question_no, full_score, kp_ids FROM exam_paper_questions WHERE paper_id = ?", (paper_id,))
    agg: dict[str, dict] = {}
    for q in questions:
        no = str(q["question_no"])
        full = float(q["full_score"] or 0)
        if full <= 0:
            continue
        kps = [str(k) for k in json.loads(q["kp_ids"] or "[]")] or ["未标注知识点"]
        for kp in kps:
            bucket = agg.setdefault(kp, {"score": 0.0, "full": 0.0})
            for student in qs.values():
                bucket["score"] += student.get(no, 0.0)
                bucket["full"] += full
    result = []
    for kp, bucket in agg.items():
        rate = _rate(bucket["score"], bucket["full"])
        result.append({"kp": kp, "score_rate": rate, "score": round(bucket["score"], 1), "full": round(bucket["full"], 1)})
    result.sort(key=lambda item: (item["score_rate"] is None, item["score_rate"] or 0))
    return result


def _discrimination(rates: list[float]) -> float | None:
    """整体区分度：高分组（前 27%）与低分组（后 27%）平均得分率之差。"""
    if len(rates) < 4:
        return None
    ordered = sorted(rates, reverse=True)
    n = max(1, round(len(ordered) * D_BAND))
    high = ordered[:n]
    low = ordered[-n:]
    return round(_mean(high) - _mean(low), 1) if high and low else None


def _cronbach_alpha(qs: dict[str, dict[str, float]], questions: list[dict]) -> float | None:
    """Cronbach's alpha：逐题连续得分的一致性，k 题。"""
    q_nos = [str(q["question_no"]) for q in questions]
    if len(q_nos) < 2:
        return None
    students = list(qs.values())
    if len(students) < 2:
        return None
    per_question: dict[str, list[float]] = {no: [] for no in q_nos}
    totals: list[float] = []
    for student in students:
        total = 0.0
        for no in q_nos:
            score = student.get(no, 0.0)
            per_question[no].append(score)
            total += score
        totals.append(total)
    if not totals:
        return None
    total_var = statistics.pvariance(totals)
    if total_var <= 0:
        return None
    item_var_sum = sum(statistics.pvariance(v) for v in per_question.values() if len(v) >= 2)
    k = len(q_nos)
    alpha = k / (k - 1) * (1 - item_var_sum / total_var)
    return round(max(0.0, min(1.0, alpha)), 3)


def _exam_trend(db: Database, class_id: str, subject: str) -> list[dict]:
    """同班同学科的历次考试班级均分（得分率）走势。"""
    rows = db.query(
        """SELECT p.name, p.exam_on, AVG(s.total_score) AS mean_score, p.full_score
             FROM exam_papers p JOIN exam_scores s ON s.paper_id = p.id
            WHERE p.class_id = ? AND p.subject = ?
            GROUP BY p.id ORDER BY p.exam_on""",
        (class_id, subject),
    )
    out = []
    for row in rows:
        rate = _rate(row["mean_score"], row["full_score"])
        out.append({"exam_name": str(row["name"]), "exam_on": str(row["exam_on"]), "class_mean_rate": rate})
    return out


def class_exam_stats(db: Database, paper_id: str) -> dict | None:
    meta = paper_meta(db, paper_id)
    if meta is None:
        return None
    scores = _load_exam_scores(db, paper_id)
    qs = _load_question_scores(db, paper_id)
    rates = [r for r in (_rate(s["total_score"], meta["full_score"]) for s in scores) if r is not None]
    full = meta["full_score"]

    overview = {
        "student_count": len(rates),
        "mean": _mean(rates),
        "median": _median(rates),
        "max": max(rates) if rates else None,
        "min": min(rates) if rates else None,
        "std": _std(rates),
        "pass_rate": round(sum(1 for r in rates if r >= PASS_RATE) / len(rates) * 100, 1) if rates else None,
        "excellent_rate": round(sum(1 for r in rates if r >= EXCELLENT_RATE) / len(rates) * 100, 1) if rates else None,
        "low_rate": round(sum(1 for r in rates if r < LOW_RATE) / len(rates) * 100, 1) if rates else None,
    }

    # 分层（优/良/中/待提升，四档阈值 85/70/60）+ 需重点关注
    layers = {"excellent": 0, "good": 0, "middle": 0, "improving": 0}
    critical: list[dict] = []
    for s in scores:
        rate = _rate(s["total_score"], full)
        if rate is None:
            continue
        if rate >= EXCELLENT_RATE:      # 优 ≥85
            layers["excellent"] += 1
        elif rate >= GOOD_RATE:          # 良 70–84
            layers["good"] += 1
        elif rate >= PASS_RATE:          # 中 60–69
            layers["middle"] += 1
        else:                            # 待提升 <60
            layers["improving"] += 1
        if PASS_RATE - CRITICAL_PASS <= rate < PASS_RATE:
            critical.append({"student_id": str(s["student_id"]), "rate": rate, "kind": "pass"})
        elif EXCELLENT_RATE - CRITICAL_EXCELLENT <= rate < EXCELLENT_RATE:
            critical.append({"student_id": str(s["student_id"]), "rate": rate, "kind": "excellent"})
    critical.sort(key=lambda item: item["rate"])

    # 年级排名分布（有 grade_rank 时）
    rank_rows = [s for s in scores if s.get("grade_rank") is not None]
    rank_distribution = None
    if rank_rows and meta["grade_count"] > 0:
        gc = meta["grade_count"]
        bands = {"top25": 0, "mid50": 0, "low25": 0}
        for s in rank_rows:
            pct = int(s["grade_rank"]) / gc * 100
            if pct <= 25:
                bands["top25"] += 1
            elif pct <= 75:
                bands["mid50"] += 1
            else:
                bands["low25"] += 1
        rank_distribution = {"grade_count": gc, "bands": bands, "ranked_students": len(rank_rows)}

    quality = {
        "difficulty_P": _mean(rates),  # 难度系数 = 平均得分率
        "discrimination_D": _discrimination(rates),
        "reliability_alpha": _cronbach_alpha(qs, meta["questions"]),
    }

    return {
        "paper": meta,
        "overview": overview,
        "distribution": _histogram(rates),
        "knowledge": _knowledge_rates(db, paper_id, qs),
        "layers": layers,
        "critical": critical,
        "quality": quality,
        "rank_distribution": rank_distribution,
        "trend": _exam_trend(db, meta["class_id"], meta["subject"]),
    }


def student_exam_stats(db: Database, paper_id: str, student_id: str) -> dict | None:
    meta = paper_meta(db, paper_id)
    if meta is None:
        return None
    score = db.query_one("SELECT * FROM exam_scores WHERE paper_id = ? AND student_id = ?", (paper_id, student_id))
    if score is None:
        return None
    total = float(score["total_score"])
    full = meta["full_score"]
    rate = _rate(total, full)

    # 班级平均（用于知识点强弱对比）
    scores = _load_exam_scores(db, paper_id)
    class_rates = [r for r in (_rate(s["total_score"], full) for s in scores) if r is not None]
    class_mean = _mean(class_rates)

    qs = _load_question_scores(db, paper_id)
    mine = qs.get(student_id, {})

    # 个人各知识点得分率 vs 班级平均
    class_knowledge = {item["kp"]: item["score_rate"] for item in _knowledge_rates(db, paper_id, qs)}
    per_kp: dict[str, dict] = {}
    for q in meta["questions"]:
        no = q["question_no"]
        if no not in mine:
            continue
        kps = q["kp_ids"] or ["未标注知识点"]
        for kp in kps:
            bucket = per_kp.setdefault(kp, {"score": 0.0, "full": 0.0})
            bucket["score"] += mine[no]
            bucket["full"] += q["full_score"]
    knowledge = []
    for kp, bucket in per_kp.items():
        self_rate = _rate(bucket["score"], bucket["full"])
        knowledge.append({
            "kp": kp,
            "self_rate": self_rate,
            "class_rate": class_knowledge.get(kp),
            "gap": round(self_rate - class_knowledge[kp], 1) if self_rate is not None and class_knowledge.get(kp) is not None else None,
        })
    knowledge.sort(key=lambda item: (item["self_rate"] is None, item["self_rate"] or 0))

    # 失分题（得分率从低到高）
    misses = []
    for q in meta["questions"]:
        no = q["question_no"]
        got = mine.get(no, 0.0)
        if got < q["full_score"]:
            misses.append({
                "question_no": no,
                "score": got,
                "full_score": q["full_score"],
                "kp_ids": q["kp_ids"],
                "loss": round(q["full_score"] - got, 1),
            })
    misses.sort(key=lambda item: -item["loss"])

    # 个人历次走势
    trend_rows = db.query(
        """SELECT p.name, p.exam_on, s.total_score, p.full_score
             FROM exam_scores s JOIN exam_papers p ON p.id = s.paper_id
            WHERE p.class_id = ? AND p.subject = ? AND s.student_id = ?
            ORDER BY p.exam_on""",
        (meta["class_id"], meta["subject"], student_id),
    )
    trend = [{"exam_name": str(r["name"]), "exam_on": str(r["exam_on"]), "rate": _rate(r["total_score"], r["full_score"])} for r in trend_rows]

    return {
        "paper": meta,
        "position": {
            "total_score": total,
            "full_score": full,
            "score_rate": rate,
            "class_rank": score["class_rank"],
            "grade_rank": score["grade_rank"],
            "class_mean_rate": class_mean,
        },
        "knowledge": knowledge,
        "misses": misses,
        "trend": trend,
    }


# ---------------------------------------------------------------------------
# 模块二：平时作业统计（复用 homework 体系）
# ---------------------------------------------------------------------------

def _confirmed_homework_sets(db: Database, class_id: str, subject: str = "") -> list[dict]:
    sql = "SELECT * FROM homework_sets WHERE class_id = ? AND document_kind = 'homework' AND status = 'confirmed'"
    params: list = [class_id]
    if subject:
        sql += " AND subject = ?"
        params.append(subject)
    sql += " ORDER BY created_at"
    return [dict(row) for row in db.query(sql, params)]


def _class_size(db: Database, class_id: str) -> int:
    return int(db.scalar("SELECT COUNT(*) FROM class_edu_students WHERE class_id = ? AND deleted_at IS NULL", (class_id,)) or 0)


def class_homework_stats(db: Database, class_id: str, subject: str = "") -> dict:
    sets = _confirmed_homework_sets(db, class_id, subject)
    size = _class_size(db, class_id)
    submissions: list[dict] = []
    for s in sets:
        rows = db.query("SELECT * FROM homework_submissions WHERE set_id = ? AND grade_status = 'confirmed'", (s["id"],))
        submissions.extend(dict(row) for row in rows)

    # 提交情况
    submitted_students = {str(r["student_id"]) for r in submissions}
    late_count = sum(1 for r in submissions if int(r["is_late"] or 0))
    submission_rate = round(len(submitted_students) / size * 100, 1) if size else None

    # 正确率分布（跨所有作业，按得分率聚合）
    rates = [r for r in (_rate(r["total_score"], r["max_score"]) for r in submissions) if r is not None]
    grade_buckets = {"A": 0, "B": 0, "C": 0, "D": 0}
    for rate in rates:
        if rate >= EXCELLENT_RATE:
            grade_buckets["A"] += 1
        elif rate >= 70:
            grade_buckets["B"] += 1
        elif rate >= PASS_RATE:
            grade_buckets["C"] += 1
        else:
            grade_buckets["D"] += 1

    # 知识点正确率（跨所有作业的 grade JSON + questions JSON）
    kp_agg: dict[str, dict] = {}
    for s in sets:
        questions = {q["no"]: q for q in json.loads(s["questions"])}
        for sub in submissions:
            if sub["set_id"] != s["id"]:
                continue
            for mark in json.loads(sub["grade"]):
                q = questions.get(mark.get("no"))
                if not q or not q.get("knowledge_point"):
                    continue
                kp = str(q["knowledge_point"])
                bucket = kp_agg.setdefault(kp, {"score": 0.0, "full": 0.0})
                bucket["score"] += float(mark.get("score") or 0)
                bucket["full"] += float(mark.get("max") or 0)
    knowledge = []
    for kp, bucket in kp_agg.items():
        rate = _rate(bucket["score"], bucket["full"])
        knowledge.append({"kp": kp, "score_rate": rate, "score": round(bucket["score"], 1), "full": round(bucket["full"], 1)})
    knowledge.sort(key=lambda item: (item["score_rate"] is None, item["score_rate"] or 0))

    return {
        "class_id": class_id,
        "subject": subject,
        "set_count": len(sets),
        "submission": {
            "class_size": size,
            "submitted_students": len(submitted_students),
            "submission_rate": submission_rate,
            "late_count": late_count,
            "missed_students": size - len(submitted_students),
            "correction_rate": _correction_rate(db, class_id, subject),  # 降级：无量表/无订正记录时为 None
        },
        "accuracy": {
            "mean": _mean(rates),
            "median": _median(rates),
            "std": _std(rates),
        },
        "knowledge": knowledge,
        "grades": grade_buckets,
    }


def student_homework_stats(db: Database, class_id: str, student_id: str, subject: str = "") -> dict:
    sets = _confirmed_homework_sets(db, class_id, subject)
    rows = db.query(
        """SELECT g.*, s.scope FROM homework_submissions g JOIN homework_sets s ON s.id = g.set_id
            WHERE g.student_id = ? AND g.grade_status = 'confirmed'
            ORDER BY g.confirmed_at""",
        (student_id,),
    )
    # 过滤到本班本学科（避免跨班）
    rows = [r for r in rows if any(s["id"] == r["set_id"] for s in sets)]

    trend = [{"scope": str(r["scope"]), "rate": _rate(r["total_score"], r["max_score"])} for r in rows]
    submitted = len(rows)
    late = sum(1 for r in rows if int(r["is_late"] or 0))
    missed = len(sets) - submitted

    points: dict[str, int] = {}
    for r in rows:
        s = next((x for x in sets if x["id"] == r["set_id"]), None)
        if not s:
            continue
        questions = {q["no"]: q for q in json.loads(s["questions"])}
        for mark in json.loads(r["grade"]):
            q = questions.get(mark.get("no"))
            if not q:
                continue
            if float(mark.get("score") or 0) < float(mark.get("max") or 0):
                kp = str(q.get("knowledge_point") or "未标注知识点")
                points[kp] = points.get(kp, 0) + 1

    rates = [r["rate"] for r in trend if r["rate"] is not None]
    return {
        "class_id": class_id,
        "student_id": student_id,
        "subject": subject,
        "submission": {
            "total": len(sets),
            "submitted": submitted,
            "late": late,
            "missed": missed,
        },
        "trend": trend,
        "mean_rate": _mean(rates),
        "weak_points": [{"kp": kp, "count": n} for kp, n in sorted(points.items(), key=lambda x: -x[1])],
        "correction_rate": _correction_rate(db, class_id, subject, student_id),
    }


def _correction_rate(db: Database, class_id: str, subject: str = "", student_id: str = "") -> float | None:
    """订正率降级：优先 analysis_behaviors（订正数/应订正数），无记录返回 None。"""
    clause = " AND subject = ?" if subject else ""
    params: list = [class_id]
    if subject:
        params.append(subject)
    if student_id:
        clause += " AND student_id = ?"
        params.append(student_id)
    rows = db.query(
        "SELECT corrections_done, corrections_total FROM analysis_behaviors WHERE class_id = ?" + clause,
        params,
    )
    if not rows:
        return None
    done = sum(int(r["corrections_done"] or 0) for r in rows)
    total = sum(int(r["corrections_total"] or 0) for r in rows)
    if total <= 0:
        return None
    return round(done / total * 100, 1)


# ---------------------------------------------------------------------------
# 供学情分析 D1/D3 复用（决策点 1）
# ---------------------------------------------------------------------------

def kp_mastery(db: Database, class_id: str, student_id: str = "", subject: str = "") -> dict[str, float] | None:
    """考试知识点掌握度：从大考/段考逐题得分按知识点聚合得分率（0-100）。

    作为学情分析 D1（知识掌握）的更强证据（A+ 级：持续结构化的考试作答），
    优先于作业作答（analysis_attempts）。个体视图返回该生各知识点得分率，
    班级视图返回全班聚合。缺考试逐题数据返回 None。
    """
    where = ["p.class_id = ?"]
    params: list = [class_id]
    if subject:
        where.append("p.subject = ?")
        params.append(subject)
    if student_id:
        where.append("qs.student_id = ?")
        params.append(student_id)
    rows = db.query(
        "SELECT q.kp_ids, q.full_score, qs.score "
        "FROM exam_paper_questions q "
        "JOIN exam_papers p ON p.id = q.paper_id "
        "JOIN exam_question_scores qs ON qs.paper_id = q.paper_id AND qs.question_no = q.question_no "
        "WHERE " + " AND ".join(where),
        params,
    )
    agg: dict[str, dict] = {}
    for row in rows:
        full = float(row["full_score"] or 0)
        if full <= 0:
            continue
        kps = [str(k) for k in json.loads(row["kp_ids"] or "[]")] or ["未标注知识点"]
        for kp in kps:
            bucket = agg.setdefault(kp, {"score": 0.0, "full": 0.0})
            bucket["score"] += float(row["score"] or 0)
            bucket["full"] += full
    if not agg:
        return None
    return {kp: round(bucket["score"] / bucket["full"] * 100, 1) for kp, bucket in agg.items()}


def percentile_rank(db: Database, class_id: str, student_id: str = "", subject: str = "") -> float | None:
    """年级排名百分位：最近一次大考/段考的年级排名 → 超过年级多少百分比（0-100，越高越好）。

    有年级常模时用于学情分析 D3（学业表现与趋势）的定位，替代班内标准化。
    缺年级排名 / 年级人数为 0 时返回 None。
    """
    where = ["p.class_id = ?", "s.grade_rank IS NOT NULL", "p.grade_count > 0"]
    params: list = [class_id]
    if subject:
        where.append("p.subject = ?")
        params.append(subject)
    if student_id:
        where.append("s.student_id = ?")
        params.append(student_id)
    row = db.query_one(
        "SELECT s.grade_rank, p.grade_count FROM exam_scores s "
        "JOIN exam_papers p ON p.id = s.paper_id "
        "WHERE " + " AND ".join(where) + " ORDER BY p.exam_on DESC LIMIT 1",
        params,
    )
    if row is None:
        return None
    gc = int(row["grade_count"] or 0)
    gr = int(row["grade_rank"] or 0)
    if gc <= 0 or gr <= 0:
        return None
    return round(max(0.0, min(100.0, (1 - gr / gc) * 100)), 1)
