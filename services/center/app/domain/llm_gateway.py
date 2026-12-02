"""学校模型网关。

教师端的模型请求不直接出网，也不携带学校的密钥：harness 把 `baseURL` 指向本服务，
用教师令牌作为 `x-api-key`；本服务校验令牌后，用学校统一配置的上游地址与密钥转发。

三件事在这里统一：

1. **模型由学校定**：上游模型名从配置写入请求体，教师端传什么都不生效；
2. **数据分级路由**：请求头 ``x-edu-data-class`` 为 ``controlled``（受控数据）时直接拒绝，
   不做"看起来像在本地"的静默降级；
3. **可追溯**：每次调用记审计（路径、模型、状态、字节数），不记提示词正文。
"""

from __future__ import annotations

import json
import time

import httpx
from fastapi import APIRouter, Depends, Request
from starlette.background import BackgroundTask
from starlette.responses import StreamingResponse

from app.api.deps import get_db, get_settings, load_principal
from app.core.config import Settings
from app.core.db import Database
from app.core.errors import AppError, Forbidden, TooManyAttempts, Unauthorized
from app.domain import audit

router = APIRouter(prefix="/api/llm", tags=["llm"])

# 只转发协议需要的头；不透传 Host、Cookie 与客户端密钥。
FORWARD_HEADERS = ("content-type", "accept", "anthropic-version", "anthropic-beta")
DATA_CLASS_HEADER = "x-edu-data-class"
ALLOWED_DATA_CLASSES = ("public", "private")
BLOCKED_DATA_CLASSES = ("controlled", "restricted")


def _rate_allow(db: Database, teacher_id: str, limit: int, window: float = 60.0) -> bool:
    """持久化限流：把每次调用落库，滑动窗口内计数，进程重启不丢。

    中心是单进程部署，所有写操作经 RLock 串行；这里的三步（删旧、计数、插入）
    都在同一把锁内完成，天然原子。每条命中只保留窗口内的，老记录随每次检查清理。
    """
    cutoff = time.time() - window
    db.execute("DELETE FROM llm_rate_hits WHERE teacher_id = ? AND ts < ?", (teacher_id, cutoff))
    count = int(db.scalar("SELECT COUNT(*) FROM llm_rate_hits WHERE teacher_id = ?", (teacher_id,)) or 0)
    if count >= limit:
        return False
    db.execute("INSERT INTO llm_rate_hits (teacher_id, ts) VALUES (?, ?)", (teacher_id, time.time()))
    return True


def default_client_factory(settings: Settings):
    def factory() -> httpx.AsyncClient:
        return httpx.AsyncClient(
            timeout=httpx.Timeout(settings.llm_timeout, connect=10.0),
            follow_redirects=False,
            # 让上游不要压缩：SSE 逐块转发时压缩只会让下游拿到二进制，解析直接失败。
            headers={"accept-encoding": "identity"},
        )

    return factory


@router.post("/{path:path}")
async def proxy(
    path: str,
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> StreamingResponse:
    token = (request.headers.get("x-api-key") or "").strip()
    if not token:
        raise Unauthorized("缺少教师令牌")
    principal = load_principal(db, token)  # 无效/过期/停用都会抛 401

    data_class = (request.headers.get(DATA_CLASS_HEADER) or "private").strip().lower()
    if data_class in BLOCKED_DATA_CLASSES:
        audit.record(
            db,
            school_id=principal.school_id,
            teacher_id=principal.teacher_id,
            action="llm.blocked",
            subject=path,
            detail={"data_class": data_class},
        )
        raise Forbidden("这次请求包含受控数据，不能发往云端模型")

    if not settings.llm_base_url:
        raise AppError(503, "llm_not_configured", "学校还没有配置模型网关（EDU_LLM_BASE_URL）")
    if not settings.llm_api_key:
        raise AppError(503, "llm_not_configured", "学校还没有配置模型密钥（EDU_LLM_API_KEY）")

    if settings.llm_rate_per_minute > 0 and not _rate_allow(db, principal.teacher_id, settings.llm_rate_per_minute):
        audit.record(
            db,
            school_id=principal.school_id,
            teacher_id=principal.teacher_id,
            action="llm.rate_limited",
            subject=path,
            detail={"limit_per_minute": settings.llm_rate_per_minute},
        )
        raise TooManyAttempts("模型调用过于频繁，请稍后再试")

    body = await request.body()
    if len(body) > settings.llm_max_request_bytes:
        audit.record(
            db,
            school_id=principal.school_id,
            teacher_id=principal.teacher_id,
            action="llm.blocked",
            subject=path,
            detail={"reason": "payload_too_large", "request_bytes": len(body)},
        )
        raise AppError(413, "payload_too_large", "请求体超过允许上限")
    body, model = _pin_model(body, settings.llm_model, settings.llm_max_tokens)
    headers = {name: request.headers[name] for name in FORWARD_HEADERS if name in request.headers}
    headers["x-api-key"] = settings.llm_api_key
    headers.setdefault("content-type", "application/json")

    client: httpx.AsyncClient = request.app.state.llm_client_factory()
    upstream = client.build_request(
        "POST",
        f"{settings.llm_base_url.rstrip('/')}/{path.lstrip('/')}",
        content=body,
        headers=headers,
    )
    try:
        response = await client.send(upstream, stream=True)
    except httpx.HTTPError as exc:
        await client.aclose()
        audit.record(
            db,
            school_id=principal.school_id,
            teacher_id=principal.teacher_id,
            action="llm.call",
            subject=path,
            detail={"model": model, "status": 0, "error": type(exc).__name__},
        )
        raise AppError(502, "llm_upstream_unreachable", f"模型上游不可达：{type(exc).__name__}") from exc

    audit.record(
        db,
        school_id=principal.school_id,
        teacher_id=principal.teacher_id,
        action="llm.call",
        subject=path,
        detail={
            "model": model,
            "status": response.status_code,
            "request_bytes": len(body),
            "data_class": data_class,
        },
    )

    async def cleanup() -> None:
        await response.aclose()
        await client.aclose()

    return StreamingResponse(
        # aiter_bytes 会按上游的 content-encoding 解码；即使上游仍然压缩，下游拿到的也是明文 SSE。
        response.aiter_bytes(),
        status_code=response.status_code,
        media_type=response.headers.get("content-type", "text/event-stream"),
        background=BackgroundTask(cleanup),
    )


def _pin_model(body: bytes, model: str, max_tokens: int = 0) -> tuple[bytes, str]:
    """把请求体里的模型名改成学校配置的那个，并钳制 max_tokens 上限；解析失败就原样转发。"""
    if not model or not body:
        return body, ""
    try:
        payload = json.loads(body)
    except ValueError:
        return body, ""
    if not isinstance(payload, dict):
        return body, ""
    requested = str(payload.get("model") or "")
    payload["model"] = model
    if max_tokens and isinstance(payload.get("max_tokens"), int) and payload["max_tokens"] > max_tokens:
        payload["max_tokens"] = max_tokens
    return json.dumps(payload, ensure_ascii=False).encode("utf-8"), model or requested


__all__ = ["DATA_CLASS_HEADER", "default_client_factory", "proxy", "router"]
