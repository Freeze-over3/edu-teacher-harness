"""通用文稿润色：把教师自己的记录交给学校模型改写，不携带学生个人信息。"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request

from app.core.config import Settings
from app.core.errors import AppError, BadRequest

STYLES = ("日常沟通", "教学反思", "会议记录", "评语")
MAX_CHARS = 12000


def _clean(text: str) -> str:
    value = (text or "").strip()
    value = re.sub(r"^```[a-zA-Z]*\s*", "", value)
    value = re.sub(r"\s*```$", "", value)
    return value.strip()


def polish(settings: Settings, text: str, style: str = "") -> dict:
    """返回润色后的正文；风格只影响语气，不改变事实。"""
    clean = (text or "").strip()
    if len(clean) < 10:
        raise BadRequest("文稿太短，至少写 10 个字", code="text_too_short")
    if len(clean) > MAX_CHARS:
        raise BadRequest(f"文稿不能超过 {MAX_CHARS} 字", code="text_too_long")
    tone = style if style in STYLES else STYLES[0]
    system = (
        "你是中小学教师的文稿编辑。只做润色：保留原意和事实，不添加原文没有的信息，"
        "不编造学生姓名、成绩或事件；语气自然、具体、克制。"
        "只输出润色后的正文，不要标题、解释、Markdown 代码块或“以下是”之类的前置提示。"
    )
    body = json.dumps({
        "max_tokens": 2400,
        "stream": False,
        "system": system,
        "messages": [{"role": "user", "content": f"语气：{tone}\n\n原文：\n{clean}"}],
    }, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        (settings.center_url or "").rstrip("/") + "/api/llm/v1/messages",
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "x-api-key": settings.token or "",
            "anthropic-version": "2023-06-01",
            "x-edu-data-class": "private",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            payload = json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")
        raise AppError(502, "llm_failed", "模型生成失败：" + detail[:200]) from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise AppError(502, "llm_unreachable", f"模型网关不可达：{type(exc).__name__}") from exc
    blocks = payload.get("content") or []
    result = _clean("".join(str(block.get("text") or "") for block in blocks if isinstance(block, dict)))
    if not result:
        raise BadRequest("模型没有返回润色结果", code="empty_result")
    if payload.get("stop_reason") == "max_tokens":
        raise AppError(502, "result_truncated", "润色结果被截断，请缩短文稿后重试")
    return {"text": result, "style": tone, "model": payload.get("model") or ""}
