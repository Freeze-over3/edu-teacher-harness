"""请求速率限制：按"令牌或来源 IP"滑动窗口计数。

为什么放在中心：教师端能无限重试，但中心只有一套 SQLite 与一条出网线路，
一次误配置（例如模型循环调用）就足以把学校带宽和配额打满。限流在这里是**保护**
而不是"防教师"：正常备课每分钟十几次调用，离默认上限很远。

约定：

- 只统计 `/api/*`，健康检查与管理控制台放行；
- 身份优先取 `Authorization: Bearer`（哈希后计数，不存令牌），否则用来源 IP；
- 超限返回 429 + `Retry-After`，客户端按提示等待，不在服务端排队。
"""

from __future__ import annotations

import hashlib
import threading
import time
from collections import deque

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

WINDOW_SECONDS = 60
EXEMPT_PREFIXES = ("/api/health", "/admin", "/api/docs", "/api/openapi.json")


class RateLimiter:
    """进程内滑动窗口。单 worker 部署（SQLite）下足够；多副本时改用反代限流。"""

    def __init__(self, per_minute: int) -> None:
        self.per_minute = max(0, per_minute)
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str) -> tuple[bool, int]:
        """返回 ``(是否放行, 需要等待的秒数)``。"""
        if self.per_minute <= 0:
            return True, 0
        now = time.monotonic()
        with self._lock:
            bucket = self._hits.setdefault(key, deque())
            while bucket and now - bucket[0] > WINDOW_SECONDS:
                bucket.popleft()
            if len(bucket) >= self.per_minute:
                retry = max(1, int(WINDOW_SECONDS - (now - bucket[0])) + 1)
                return False, retry
            bucket.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


class RateLimitMiddleware(BaseHTTPMiddleware):
    """挂到应用上：超出预算直接 429，不进入路由与数据库。"""

    async def dispatch(self, request: Request, call_next):
        settings = request.app.state.settings
        limiter = request.app.state.rate_limiter
        path = request.url.path
        if not path.startswith("/api/") or any(path.startswith(prefix) for prefix in EXEMPT_PREFIXES):
            return await call_next(request)
        allowed, retry = limiter.allow(identity(request))
        if not allowed:
            return JSONResponse(
                {"error": {"code": "rate_limited", "message": f"请求过于频繁，请 {retry} 秒后再试"}},
                status_code=429,
                headers={"Retry-After": str(retry)},
            )
        return await call_next(request)


def identity(request: Request) -> str:
    token = (request.headers.get("authorization") or "").strip()
    if token.lower().startswith("bearer "):
        digest = hashlib.sha256(token[7:].strip().encode("utf-8")).hexdigest()[:16]
        return f"token:{digest}"
    client = request.client.host if request.client else "unknown"
    return f"ip:{client}"


__all__ = ["RateLimitMiddleware", "RateLimiter", "identity"]
