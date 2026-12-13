"""估算指定年级学生独立作答的时长，只处理尚无预估时间的题目。"""
import json
import time

from app.core.errors import AppError, BadRequest
from app.domain.teaching.homework_generation import FIELD_LIMITS, _model_json
from app.domain.teaching.homework_set import MAX_QUESTIONS


def _valid_minutes(value):
    return type(value) is int and 1 <= value <= 120


def estimate_minutes(settings, token, grade, payload):
    questions = payload.get("questions")
    if not isinstance(questions, list) or not 1 <= len(questions) <= MAX_QUESTIONS:
        raise BadRequest(f"估时题量须为 1 至 {MAX_QUESTIONS} 题。")
    minutes, missing = [], []
    for index, question in enumerate(questions):
        if not isinstance(question, dict):
            raise BadRequest(f"请检查第 {index + 1} 题的内容。")
        stem = question.get("stem")
        if not isinstance(stem, str) or not 1 <= len(stem.strip()) <= FIELD_LIMITS["stem"]:
            raise BadRequest(f"请提供第 {index + 1} 题的完整题干（最多 {FIELD_LIMITS['stem']} 字）。")
        value = question.get("estimated_minutes")
        if value is not None and not _valid_minutes(value):
            raise BadRequest(f"第 {index + 1} 题的时长须为 1 至 120 的整数。")
        minutes.append(value)
        if value is not None:
            continue
        row = {"index": index, "stem": stem.strip()}
        for field, limit in (("answer", FIELD_LIMITS["answer"]), ("type", 64), ("difficulty", 64)):
            text = question.get(field)
            if text is None:
                continue
            if not isinstance(text, str) or len(text) > limit:
                raise BadRequest(f"第 {index + 1} 题的参考答案、题型或难度格式不正确。")
            if text.strip():
                row[field] = text.strip()
        missing.append(row)

    deadline = time.monotonic() + 180
    def estimate_batch(batch):
        expected = {row["index"] for row in batch}
        body = {
            "stream": False, "max_tokens": 2048 + 256 * len(batch),
            "system": (
                "你是该学科的任课教师。估计该年级一位普通学生独立完成每道作业所需的分钟数。"
                "逐题考虑阅读量、所需概念、推理步骤、运算和书写或作图的用时；参考答案仅用于了解步骤。"
                "按实际内容估时。只返回 JSON 数组，每项为原始 index 和 minutes，minutes 为 1 到 120 的整数。"
                "保留输入的 index，不重编号、不重复、不遗漏；无需输出解答或说明。"
            ),
            "messages": [{"role": "user", "content": json.dumps({
                "grade": grade, "subject": payload["subject"], "questions": batch,
            }, ensure_ascii=False)}],
        }
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise AppError(504, "estimate_timeout", "估算作答时长超时，请重试。")
        try:
            items = _model_json(settings, token, body, timeout=min(60, remaining))
        except AppError as exc:
            if exc.code in ("generation_truncated", "invalid_generation"):
                return
            raise
        if not isinstance(items, list):
            return
        # Ambiguous duplicate IDs must not assign an estimate to the wrong question.
        reported = [item["index"] for item in items if isinstance(item, dict) and type(item.get("index")) is int]
        for item in items:
            if not isinstance(item, dict):
                continue
            index, duration = item.get("index"), item.get("minutes")
            if type(index) is int and index in expected and reported.count(index) == 1 and _valid_minutes(duration):
                minutes[index] = duration

    for start in range(0, len(missing), 8):
        batch = missing[start:start + 8]
        try:
            estimate_batch(batch)
            pending = [q for q in batch if minutes[q["index"]] is None]
            for offset in range(0, len(pending), 2):
                estimate_batch(pending[offset:offset + 2])
        except AppError as exc:
            if exc.status not in (502, 503, 504) or all(value is None for value in minutes):
                raise
            break
    if all(value is None for value in minutes):
        raise AppError(502, "invalid_estimate", "学校模型暂未给出可用时长，请重新估时。")
    return {"minutes": minutes}
