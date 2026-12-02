#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Compute group-level statistics from user-provided score / pre-test data.

Design rules (do not weaken these):
  - Only computes from the file that actually exists on disk. Never invents data.
  - Refuses to guess an ambiguous scoring convention; errors out with a clear message.
  - Never prints per-student rows (privacy): only group aggregates.
  - All numbers written into a 学情分析 must come from this script's output.

Usage:
  python analyze_scores.py --file <path.csv|.xlsx> [--score-col NAME]
                           [--full-mark N] [--bins "60,70,80,90"]
                           [--sheet NAME] [--json-out PATH]

Examples:
  python analyze_scores.py --file pretest.csv
  python analyze_scores.py --file pretest.xlsx --full-mark 1 --bins "60,70,80,90"
"""
import argparse
import csv
import json
import statistics
import sys
from pathlib import Path

SCORE_HINTS = ("分数", "成绩", "总分", "得分", "score", "total", "mark")
ITEM_HINTS = ("题", "q", "t", "item", "question")
BINARY_TRUE = {"1", "对", "√", "正确", "true", "yes", "y", "✓"}
BINARY_FALSE = {"0", "错", "×", "错误", "false", "no", "n", "✗", "-"}


def read_csv(path):
    last_err = None
    for enc in ("utf-8-sig", "gbk", "utf-8"):
        try:
            with open(path, "r", encoding=enc, newline="") as fh:
                reader = csv.DictReader(fh)
                rows = [dict(r) for r in reader]
                headers = list(reader.fieldnames or [])
            return headers, rows, enc
        except UnicodeDecodeError as exc:
            last_err = exc
            continue
    raise SystemExit(f"[ERROR] 无法解码 CSV 文件（尝试 utf-8-sig/gbk/utf-8）：{last_err}")


def read_xlsx(path, sheet_name):
    try:
        from openpyxl import load_workbook
    except ImportError:
        raise SystemExit("[ERROR] 读取 .xlsx 需要 openpyxl：python -m pip install openpyxl")
    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb[sheet_name] if sheet_name else wb.active
    data = list(ws.values)
    wb.close()
    if not data:
        raise SystemExit("[ERROR] 工作表为空，无可用数据")
    headers = [str(h).strip() if h is not None else f"col{i}" for i, h in enumerate(data[0])]
    rows = []
    for raw in data[1:]:
        if all(v is None or str(v).strip() == "" for v in raw):
            continue
        rows.append({headers[i]: ("" if raw[i] is None else str(raw[i]).strip())
                     for i in range(len(headers))})
    return headers, rows, f"xlsx:{ws.title}"


def find_score_column(headers, explicit):
    if explicit:
        if explicit not in headers:
            raise SystemExit(f"[ERROR] 指定的分数列 '{explicit}' 不存在。可用列：{headers}")
        return explicit
    for h in headers:
        if any(k in h.lower() for k in SCORE_HINTS):
            return h
    return None


def find_item_columns(headers, score_col):
    out = []
    for h in headers:
        if h == score_col:
            continue
        hl = h.lower()
        # q1 / T1 / 第1题 / 题1 / item1 ...
        if any(k in hl for k in ITEM_HINTS) and any(c.isdigit() for c in hl):
            out.append(h)
    return out


def to_number(v):
    if v is None:
        return None
    s = str(v).strip()
    if s == "":
        return None
    try:
        return float(s)
    except ValueError:
        return None


def parse_bins(spec):
    if not spec:
        return None
    try:
        vals = [float(x.strip()) for x in spec.split(",") if x.strip()]
    except ValueError:
        raise SystemExit("[ERROR] --bins 必须是逗号分隔的数字，如 60,70,80,90")
    if vals != sorted(vals) or len(set(vals)) != len(vals):
        raise SystemExit("[ERROR] --bins 必须严格递增且不重复")
    return vals


def main():
    ap = argparse.ArgumentParser(description="群体学情数据统计（不输出个人明细）")
    ap.add_argument("--file", required=True, help="CSV 或 XLSX 数据文件路径")
    ap.add_argument("--score-col", help="分数列名；不指定则自动识别")
    ap.add_argument("--full-mark", type=float, help="单题满分，用于判定'答对'；不指定则不逐题判定")
    ap.add_argument("--bins", help="分数段边界，逗号分隔，如 60,70,80,90")
    ap.add_argument("--sheet", help="XLSX 工作表名")
    ap.add_argument("--json-out", help="可选：把 JSON 结果写到指定路径")
    args = ap.parse_args()

    path = Path(args.file)
    if not path.is_file():
        raise SystemExit(f"[ERROR] 文件不存在：{path}")

    if path.suffix.lower() in (".xlsx", ".xlsm"):
        headers, rows, enc = read_xlsx(str(path), args.sheet)
    elif path.suffix.lower() == ".csv":
        headers, rows, enc = read_csv(str(path))
    else:
        raise SystemExit(f"[ERROR] 仅支持 .csv / .xlsx，当前：{path.suffix}")

    headers = [h.strip() for h in headers]
    rows = [{k.strip(): v for k, v in r.items()} for r in rows]
    if not rows:
        raise SystemExit("[ERROR] 没有数据行")

    score_col = find_score_column(headers, args.score_col)
    result = {
        "source_file": str(path),
        "sheet_or_encoding": enc,
        "n_rows": len(rows),
        "score_column": score_col,
        "notes": [],
        "score": None,
        "bands": None,
        "items": None,
    }

    # --- Overall score stats ---
    if score_col:
        vals = [n for n in (to_number(r.get(score_col)) for r in rows) if n is not None]
        missing = len(rows) - len(vals)
        if vals:
            result["score"] = {
                "n_valid": len(vals),
                "n_missing": missing,
                "mean": round(statistics.mean(vals), 2),
                "median": round(statistics.median(vals), 2),
                "stdev": round(statistics.stdev(vals), 2) if len(vals) > 1 else None,
                "min": min(vals),
                "max": max(vals),
            }
            bins = parse_bins(args.bins)
            if bins:
                edges = [float("-inf")] + bins + [float("inf")]
                labels = ([f"<{bins[0]:g}"] +
                          [f"{bins[i]:g}–{bins[i+1]:g}" for i in range(len(bins) - 1)] +
                          [f"≥{bins[-1]:g}"])
                counts = [0] * len(labels)
                for v in vals:
                    for i in range(len(edges) - 1):
                        if edges[i] <= v < edges[i + 1]:
                            counts[i] += 1
                            break
                result["bands"] = [
                    {"range": labels[i], "count": counts[i],
                     "pct": round(counts[i] / len(vals) * 100, 1)}
                    for i in range(len(labels))
                ]
        else:
            result["notes"].append("分数列未解析出任何数值，请检查列名与内容")
    else:
        result["notes"].append(
            "未识别到分数列，跳过总分统计。可用 --score-col 指定；"
            "不猜测列名，避免把无关数值当作成绩。"
        )

    # --- Per-item accuracy ---
    item_cols = find_item_columns(headers, score_col)
    if item_cols:
        if args.full_mark is None:
            result["notes"].append(
                f"检测到 {len(item_cols)} 个题目列，但未指定 --full-mark，"
                "无法判定'答对'口径，故不输出正确率（不猜测判定规则）。"
            )
        else:
            fm = args.full_mark
            items = []
            for col in item_cols:
                seen_binary = False
                correct = 0
                n_valid = 0
                for r in rows:
                    raw = r.get(col)
                    if raw is None or str(raw).strip() == "":
                        continue
                    s = str(raw).strip().lower()
                    if s in BINARY_TRUE or s in BINARY_FALSE:
                        seen_binary = True
                        n_valid += 1
                        correct += 1 if s in BINARY_TRUE else 0
                    else:
                        num = to_number(raw)
                        if num is not None:
                            n_valid += 1
                            correct += 1 if num >= fm else 0
                if n_valid:
                    items.append({
                        "item": col,
                        "n_valid": n_valid,
                        "n_correct": correct,
                        "correct_rate_pct": round(correct / n_valid * 100, 1),
                        "judge": "binary" if seen_binary else f"score >= {fm:g}",
                    })
            result["items"] = items or None

    result["notes"].append("统计仅输出群体聚合量，未输出任何个人明细行。")
    result["notes"].append("写入学情分析时须注明本文件名、统计口径与人数。")

    payload = json.dumps(result, ensure_ascii=False, indent=2)
    print(payload)
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(payload, encoding="utf-8")
        print(f"[OK] JSON 已写入：{out}", file=sys.stderr)


if __name__ == "__main__":
    main()
