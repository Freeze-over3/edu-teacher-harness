"""学情手工录入与文件解析：只处理结构整齐的 CSV/XLSX，不猜自由文本。"""

from __future__ import annotations

import csv
import io
from datetime import date

from app.core.errors import BadRequest

HEADER_ALIASES = {
    "日期": "date", "考试日期": "date", "date": "date", "day": "date",
    "得分": "score", "分数": "score", "成绩": "score", "score": "score",
    "满分": "full_score", "full_score": "full_score",
    "学科": "subject", "subject": "subject",
    "有效分钟": "effective_minutes", "计划分钟": "planned_minutes",
    "订正完成": "corrections_done", "错题总数": "corrections_total",
    "完成任务": "tasks_done", "计划任务": "tasks_planned", "回顾次数": "reviews", "二次正确率": "second_correct_rate", "second_correct_rate": "second_correct_rate",
    "量表": "scale", "题目得分": "scores", "α": "alpha", "alpha": "alpha",
    "知识点": "kp_ids", "对错": "correct", "难度": "difficulty",
    "知识点id": "kp_id", "kp_id": "kp_id", "前置知识点": "prereq_kp_id", "prereq_kp_id": "prereq_kp_id",
    "bloom": "bloom_level", "solo": "solo_level", "情境": "scenario_type", "用时": "time_spent_sec",
}


def _rows_from_csv(content: bytes) -> list[dict]:
    text = content.decode("utf-8-sig", "replace")
    reader = csv.DictReader(io.StringIO(text))
    return [dict(row) for row in reader]


def _rows_from_xlsx(content: bytes) -> list[dict]:
    from openpyxl import load_workbook
    book = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    sheet = book.active
    values = list(sheet.iter_rows(values_only=True))
    if not values:
        return []
    headers = [str(item or "").strip() for item in values[0]]
    return [dict(zip(headers, row)) for row in values[1:] if any(item is not None for item in row)]


def parse(filename: str, content: bytes) -> tuple[str, list[dict]]:
    suffix = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if suffix == "csv":
        rows = _rows_from_csv(content)
    elif suffix in ("xlsx", "xlsm"):
        rows = _rows_from_xlsx(content)
    else:
        raise BadRequest("只支持 .csv 或 .xlsx 模板", code="unsupported_template")
    if not rows:
        raise BadRequest("文件没有数据行", code="empty_template")
    normalized = []
    for raw in rows:
        item = {}
        for key, value in raw.items():
            field = HEADER_ALIASES.get(str(key or "").strip())
            if field:
                item[field] = value
        normalized.append(item)
    headers = set().union(*(item.keys() for item in normalized))
    if "date" in headers and "score" in headers:
        return "exams", normalized
    if "effective_minutes" in headers or "tasks_done" in headers:
        return "behaviors", normalized
    if "scale" in headers or "scores" in headers:
        return "surveys", normalized
    if "kp_id" in headers or "prereq_kp_id" in headers:
        return "kp-graph", normalized
    if "kp_ids" in headers or "correct" in headers:
        return "attempts", normalized
    raise BadRequest("无法识别模板：需要成绩、行为、量表或作答表头", code="unknown_template")


def month_day(value, month: str) -> str:
    text = str(value or "").strip()
    if text:
        return text[:10]
    if month:
        return month + "-01"
    return date.today().isoformat()
