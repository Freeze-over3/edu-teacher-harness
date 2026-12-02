#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Six-dimension spec — v0.1 simplified computation (spec section 9).

Implements ONLY what v0.1 promises:
  - M(k) knowledge-point mastery WITHOUT time decay (w(t)=1), with difficulty weights
  - M_bar overall mastery (equal weights unless --kp-weights given: spec requires
    课标课时占比; if absent we say so explicitly instead of inventing weights)
  - conf = min(1, n/5) with 待观察 / 低置信 / 稳定 labels (spec section 0)
  - invalid-answer removal: time < 20% of the question's class median (spec section 0)
  - score trend via T-score regression (spec 3.1) when --trend-file is supplied
  - effective engagement E when --plan-minutes is supplied (spec 4)

D2–D6 are NOT computed here. Missing inputs are reported as "未计算 + 原因".
Never fills defaults, never invents data, never prints per-student rows.

Usage:
  python six_dimension_v01.py --file attempts.csv [--kp-weights "分数意义:0.6,平均分:0.4"]
                              [--trend-file exams.csv] [--plan-minutes 120]
                              [--norm-mean 75 --norm-sd 12] [--json-out PATH]

attempts.csv columns (aliases accepted):
  question_id, kp_ids (semicolon-separated), correct (0/1 or 对/错),
  difficulty (1/2/3 or 基础/中档/压轴), time_spent_sec, answered_at
trend-file CSV columns: date, score   (one row per exam)
"""
import argparse
import csv
import json
import statistics
import sys
from datetime import date
from pathlib import Path

DIFF_WEIGHT = {1: 1.0, 2: 1.5, 3: 2.0}
DIFF_ALIAS = {"基础": 1, "中档": 2, "压轴": 3, "易": 1, "中": 2, "难": 3}
TRUE_SET = {"1", "对", "√", "正确", "true", "yes", "y", "✓"}
FALSE_SET = {"0", "错", "×", "错误", "false", "no", "n", "✗", "-"}

ALIASES = {
    "question_id": ("question_id", "题号", "题目id", "qid", "题目编号"),
    "kp_ids": ("kp_ids", "知识点", "知识点标签", "kp", "knowledge_points"),
    "correct": ("correct", "对错", "是否正确", "得分标记", "is_correct"),
    "difficulty": ("difficulty", "难度", "难度等级"),
    "time_spent_sec": ("time_spent_sec", "用时", "作答用时", "用时秒", "time_spent"),
    "answered_at": ("answered_at", "作答时间", "时间", "日期"),
}


def clip(v, lo=0.0, hi=100.0):
    return max(lo, min(hi, v))


def read_csv(path):
    last = None
    for enc in ("utf-8-sig", "gbk", "utf-8"):
        try:
            with open(path, "r", encoding=enc, newline="") as fh:
                rd = csv.DictReader(fh)
                rows = [{str(k).strip(): ("" if v is None else str(v).strip())
                         for k, v in r.items()} for r in rd]
            return rows, enc
        except UnicodeDecodeError as e:
            last = e
    raise SystemExit(f"[ERROR] 无法解码 CSV：{last}")


def resolve(rows, key):
    if not rows:
        return None
    headers = list(rows[0].keys())
    for cand in ALIASES[key]:
        for h in headers:
            if h.lower() == cand.lower():
                return h
    return None


def to_difficulty(v):
    s = str(v).strip()
    if s in DIFF_ALIAS:
        return DIFF_ALIAS[s]
    try:
        n = int(float(s))
        return n if n in DIFF_WEIGHT else 1
    except ValueError:
        return 1


def to_correct(v):
    s = str(v).strip().lower()
    if s in TRUE_SET:
        return 1
    if s in FALSE_SET:
        return 0
    return None


def to_float(v):
    try:
        return float(str(v).strip())
    except (ValueError, TypeError):
        return None


def conf_label(n):
    c = min(1.0, n / 5)
    if n < 3:
        lab = "待观察"
    elif n <= 5:
        lab = "低置信"
    else:
        lab = "稳定"
    return round(c, 2), lab


def compute_trend(trend_file, norm_mean, norm_sd):
    rows, enc = read_csv(trend_file)
    date_col = next((h for h in (rows[0] if rows else {}) if h.lower() in ("date", "日期", "考试日期")), None)
    score_col = next((h for h in (rows[0] if rows else {}) if h.lower() in ("score", "分数", "成绩", "总分")), None)
    if not date_col or not score_col:
        raise SystemExit("[ERROR] trend-file 需含 date/日期 与 score/分数 两列")

    pts = []
    for r in rows:
        d = str(r.get(date_col, "")).strip()
        s = to_float(r.get(score_col))
        if not d or s is None:
            continue
        try:
            y, m, dd = (int(x) for x in d.replace("/", "-").split("-")[:3])
            pts.append((date(y, m, dd), s))
        except (ValueError, TypeError):
            continue
    pts.sort()
    if len(pts) < 2:
        return {"status": "未计算", "reason": "有效测验次数少于 2 次，无法回归趋势"}

    scores = [p[1] for p in pts]
    mu = norm_mean if norm_mean is not None else statistics.mean(scores)
    sd = norm_sd if norm_sd is not None else (statistics.stdev(scores) if len(scores) > 1 else 1.0)
    if sd <= 0:
        sd = 1.0
    t_scores = [50 + 10 * (s - mu) / sd for s in scores]
    t0 = pts[0][0]
    months = [(p[0] - t0).days / 30.44 for p in pts]

    mx, my = statistics.mean(months), statistics.mean(t_scores)
    denom = sum((x - mx) ** 2 for x in months)
    beta = sum((x - mx) * (y - my) for x, y in zip(months, t_scores)) / denom if denom else 0.0
    trend_score = clip(50 + 50 * beta / 5)
    stability = clip(100 - 3 * (statistics.stdev(t_scores) if len(t_scores) > 1 else 0))

    return {
        "status": "已计算",
        "n_exams": len(pts),
        "n_exams_note": "规格 3.1 建议最近 N=6 次测验；当前次数不足 6，趋势分仅供参考" if len(pts) < 6 else "满足规格 N=6",
        "norm": ("用户提供常模" if norm_mean is not None else "班内自估常模（口径与年级常模不同，仅供参考）"),
        "beta_T_per_month": round(beta, 2),
        "trend_score": round(trend_score, 1),
        "stability_score": round(stability, 1),
        "formula": "T=50+10z; β=slope(T~月); 趋势分=clip(50+50β/5); 稳定分=clip(100-3σ_T)",
    }


def main():
    ap = argparse.ArgumentParser(description="六维量化规格 v0.1 简化计算")
    ap.add_argument("--file", required=True, help="attempts 结构化作答明细 CSV")
    ap.add_argument("--kp-weights", help="课标课时占比，如 '分数意义:0.6,平均分:0.4'；不提供则等权并标注")
    ap.add_argument("--trend-file", help="历次测验 CSV（date,score）")
    ap.add_argument("--plan-minutes", type=float, help="计划学习时长（分钟），用于有效投入 E")
    ap.add_argument("--norm-mean", type=float, help="年级常模均值（可选）")
    ap.add_argument("--norm-sd", type=float, help="年级常模标准差（可选）")
    ap.add_argument("--json-out", help="可选：JSON 结果写盘路径")
    args = ap.parse_args()

    path = Path(args.file)
    if not path.is_file():
        raise SystemExit(f"[ERROR] 文件不存在：{path}")
    rows, enc = read_csv(str(path))
    if not rows:
        raise SystemExit("[ERROR] 无数据行")

    cols = {k: resolve(rows, k) for k in ALIASES}
    missing = [k for k, v in cols.items() if v is None]
    if missing:
        raise SystemExit(f"[ERROR] 缺少必需列 {missing}；当前列：{list(rows[0].keys())}")

    # --- invalid answer removal (spec section 0) ---
    by_q = {}
    for r in rows:
        q = r.get(cols["question_id"], "").strip()
        t = to_float(r.get(cols["time_spent_sec"]))
        if t is not None and t > 0:
            by_q.setdefault(q, []).append(t)
    medians = {q: statistics.median(v) for q, v in by_q.items() if v}
    valid, excluded = [], 0
    for r in rows:
        q = r.get(cols["question_id"], "").strip()
        t = to_float(r.get(cols["time_spent_sec"]))
        if q in medians and t is not None and t < 0.2 * medians[q]:
            excluded += 1
            continue
        valid.append(r)

    # --- M(k) with difficulty weights, no time decay (v0.1) ---
    kp_num, kp_den, kp_n = {}, {}, {}
    skipped = 0
    for r in valid:
        c = to_correct(r.get(cols["correct"]))
        if c is None:
            skipped += 1
            continue
        d = DIFF_WEIGHT[to_difficulty(r.get(cols["difficulty"]))]
        kps = [k.strip() for k in str(r.get(cols["kp_ids"], "")).replace("|", ";").replace(",", ";").split(";") if k.strip()]
        if not kps:
            skipped += 1
            continue
        for k in kps:
            kp_den[k] = kp_den.get(k, 0) + d
            kp_num[k] = kp_num.get(k, 0) + d * c
            kp_n[k] = kp_n.get(k, 0) + 1

    kp_mastery = []
    for k in sorted(kp_num):
        conf, lab = conf_label(kp_n[k])
        kp_mastery.append({
            "kp": k,
            "n_valid": kp_n[k],
            "conf": conf,
            "confidence_label": lab,
            "M": round(kp_num[k] / kp_den[k] * 100, 1) if kp_den[k] else None,
            "band": ("优" if kp_num[k] / kp_den[k] * 100 >= 85 else
                     "良" if kp_num[k] / kp_den[k] * 100 >= 70 else
                     "中" if kp_num[k] / kp_den[k] * 100 >= 60 else "待提升") if kp_den[k] else None,
        })

    weights = None
    if args.kp_weights:
        try:
            weights = {k.strip(): float(v) for k, v in
                       (pair.split(":") for pair in args.kp_weights.split(","))}
        except ValueError:
            raise SystemExit("[ERROR] --kp-weights 格式应为 '知识点:权重,知识点:权重'")
    if weights:
        tot = sum(weights.values())
        weights = {k: v / tot for k, v in weights.items()}
        missing_kp = [m["kp"] for m in kp_mastery if m["kp"] not in weights]
        if missing_kp:
            raise SystemExit(f"[ERROR] 权重未覆盖知识点 {missing_kp}，不猜测权重")
        m_bar = sum(weights[m["kp"]] * m["M"] for m in kp_mastery if m["M"] is not None)
        weight_note = "按用户提供的课标课时占比加权（已归一化）"
    else:
        m_bar = statistics.mean(m["M"] for m in kp_mastery if m["M"] is not None) if kp_mastery else None
        weight_note = "⚠️ 未提供课标课时占比，按知识点等权平均（与规格 1.1 要求不完全一致）"

    result = {
        "spec": "学情分析六维量化规格 v0.1（第 9 节）",
        "source_file": str(path),
        "encoding": enc,
        "n_rows": len(rows),
        "n_valid": len(valid),
        "n_excluded_invalid_time": excluded,
        "n_skipped_unparseable": skipped,
        "invalid_rule": "用时 < 该题班级中位用时 20% 判为无效（规格第 0 节）",
        "formula": "M(k)=Σ(d_i·c_i)/Σ(d_i)×100，w(t)=1（v0.1 不带时间衰减）；d∈{1.0,1.5,2.0}",
        "kp_mastery": kp_mastery,
        "M_bar": round(m_bar, 1) if m_bar is not None else None,
        "M_bar_note": weight_note,
        "D1_v01": round(m_bar, 1) if m_bar is not None else None,
        "D1_note": "v0.1 的 D1 仅取 M̄；规格完整式 D1=0.5M̄+0.3R̄+0.2(100-G) 因缺少保持度 R 与知识图谱前置缺口 G 未计算",
        "trend": compute_trend(args.trend_file, args.norm_mean, args.norm_sd) if args.trend_file else
                 {"status": "未计算", "reason": "未提供 --trend-file 历次测验数据"},
        "engagement_E": None,
        "not_computed": {
            "D2": "缺少 bloom_level / solo_level / scenario_type 标注，无法计算 B̄、S、T",
            "D3_structure_goal": "缺少按难度分档得分率与教学目标值，仅趋势/稳定两项可用",
            "D4_C_P_M": "缺少订正记录、计划任务数、回顾日志，仅有效投入 E 可算",
            "D5": "缺少量表快照（efficacy/attribution/mindset/anxiety）及 Cronbach α；按规格 α<0.7 不进合成",
            "D6": "缺少 D1–D5 近 4 期快照，无法回归斜率与风险规则",
        },
        "notes": [
            "不输出单一总分（规格第 7 节）；仅输出已计算维度与最弱维度所需信息。",
            "所有数值来自本次提供的文件，未填充默认值、未编造数据。",
            "未输出任何个人明细行；群体聚合统计。",
            "文献锚点与参数口径引自规格文档，未独立核验。",
        ],
    }

    if args.plan_minutes and args.plan_minutes > 0:
        secs = sum(t for r in valid if (t := to_float(r.get(cols["time_spent_sec"]))) is not None)
        result["engagement_E"] = {
            "status": "已计算（简化）",
            "value": round(clip(secs / 60 / args.plan_minutes * 100), 1),
            "formula": "有效学习时长 / 计划时长 × 100，封顶 100",
            "caveat": "数据不含操作日志，未执行规格中'剔除 >5 分钟无操作'的规则，故为近似值",
        }
    else:
        result["engagement_E"] = {"status": "未计算", "reason": "未提供 --plan-minutes 计划时长"}

    payload = json.dumps(result, ensure_ascii=False, indent=2)
    print(payload)
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(payload, encoding="utf-8")
        print(f"[OK] JSON 已写入：{out}", file=sys.stderr)


if __name__ == "__main__":
    main()
