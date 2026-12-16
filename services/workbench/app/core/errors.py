"""失败的统一表示。

领域代码抛 :class:`AppError`，路由层不写 try/except；HTTP 状态与稳定错误码由
领域决定，客户端据此做分支，不解析人类可读文本。
"""

from __future__ import annotations

from fastapi import Request
from fastapi.responses import JSONResponse


class AppError(Exception):
    """可预期的业务失败。``code`` 是对客户端稳定的标识，``message`` 给人看。"""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


class NotFound(AppError):
    def __init__(self, what: str = "资源", code: str | None = None) -> None:
        # 传了 code 时 what 视为完整文案（领域层既有写法）；不传则沿用「{what}不存在」的旧行为
        super().__init__(404, code or "not_found", what if code else f"{what}不存在")


class Unauthorized(AppError):
    def __init__(self, message: str = "未登录或会话已过期") -> None:
        super().__init__(401, "unauthorized", message)


class Forbidden(AppError):
    def __init__(self, message: str = "无权访问") -> None:
        super().__init__(403, "forbidden", message)


class BadRequest(AppError):
    def __init__(self, message: str, code: str = "bad_request") -> None:
        super().__init__(400, code, message)


class Conflict(AppError):
    def __init__(self, message: str, code: str = "conflict") -> None:
        super().__init__(409, code, message)


class TooManyAttempts(AppError):
    def __init__(self, message: str = "尝试次数过多，请稍后再试") -> None:
        super().__init__(429, "too_many_attempts", message)


async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        {"error": {"code": exc.code, "message": exc.message}},
        status_code=exc.status,
    )


__all__ = [
    "AppError",
    "BadRequest",
    "Conflict",
    "Forbidden",
    "NotFound",
    "TooManyAttempts",
    "Unauthorized",
    "app_error_handler",
]
