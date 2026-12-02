"""中心侧图像理解：用多模态模型读图，返回文字/要点。

不再依赖本地 OCR。DeepSeek 的多模态入口在 Anthropic 兼容路径上
（``{EDU_LLM_BASE_URL}/v1/messages``，图片用 base64 content block）。
密钥只在校内中心，教师端不接触。
"""

from __future__ import annotations

import base64

import httpx
from app.core.config import Settings
from app.core.errors import AppError

TIMEOUT = 120.0
DEFAULT_PROMPT = (
    "请读取这张图片：先原样输出其中的文字（板书、教材页、题目、表格），"
    "再简要说明关键信息（课题、例题、图示含义）。看不清的地方标注“不确定”，不要编造。"
)


def _messages_url(settings: Settings) -> str:
    base = (settings.llm_base_url or "").strip().rstrip("/")
    if not base:
        return ""
    if base.endswith("/v1/messages"):
        return base
    return base + "/v1/messages"


def _media_type(image_base64: str) -> str:
    """按文件头判断图片类型；不信任客户端声明的扩展名。"""
    try:
        head = base64.b64decode(image_base64[:64])
    except Exception:  # 交给模型接口报错，这里只兜底 PNG
        return "image/png"
    if head.startswith(b"\xff\xd8"):
        return "image/jpeg"
    if head.startswith(b"RIFF") and head[8:12] == b"WEBP":
        return "image/webp"
    if head.startswith(b"GIF8"):
        return "image/gif"
    return "image/png"


def analyze(settings: Settings, image_base64: str, prompt: str = "") -> dict:
    url = _messages_url(settings)
    if not url or not settings.llm_api_key:
        raise AppError(503, "vision_not_configured", "未配置多模态模型（EDU_LLM_BASE_URL / EDU_LLM_API_KEY）")
    payload = {
        "model": settings.vision_model or "deepseek-flash",
        "max_tokens": 2048,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "image", "source": {"type": "base64", "media_type": _media_type(image_base64), "data": image_base64}},
                    {"type": "text", "text": (prompt or "").strip() or DEFAULT_PROMPT},
                ],
            }
        ],
    }
    headers = {"x-api-key": settings.llm_api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
    try:
        with httpx.Client(timeout=TIMEOUT) as client:
            response = client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()
    except httpx.HTTPStatusError as exc:
        raise AppError(502, "vision_failed", f"多模态模型返回 {exc.response.status_code}") from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise AppError(502, "vision_unavailable", f"多模态模型不可用：{type(exc).__name__}") from exc
    blocks = data.get("content") or []
    text = "\n".join(str(block.get("text", "")).strip() for block in blocks if block.get("type") == "text").strip()
    if not text:
        raise AppError(502, "vision_empty", "模型没有返回文字，请重试或换一张更清晰的图片")
    return {"text": text, "engine": str(data.get("model") or "multimodal")}


__all__ = ["analyze"]
