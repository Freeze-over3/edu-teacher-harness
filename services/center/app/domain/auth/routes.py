"""认证路由：登录、退出、当前身份。"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from app.api.deps import Principal, current_principal, get_db, get_settings
from app.core.config import Settings
from app.core.db import Database
from app.core.errors import TooManyAttempts
from app.domain import recording, teacher_profiles
from app.domain.auth import service

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginIn(BaseModel):
    account: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)
    client: str = Field(default="web", max_length=32)


class _LoginRateLimiter:
    """按来源 IP 的登录限流：账号维度限流只能防单账号爆破，防不住锁死他人账号。"""

    def __init__(self, limit: int = 30, window: float = 60.0) -> None:
        self.limit = limit
        self.window = window
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] > self.window:
                q.popleft()
            if len(q) >= self.limit:
                return False
            q.append(now)
            return True

    def reset(self) -> None:
        """清空计数。仅供测试隔离使用，生产路径不调用。"""
        with self._lock:
            self._hits.clear()


_login_limiter = _LoginRateLimiter()


@router.post("/login")
def login(
    payload: LoginIn,
    response: Response,
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    ip = request.client.host if request.client else "unknown"
    if not _login_limiter.allow(ip):
        raise TooManyAttempts("登录尝试过于频繁，请稍后再试")
    result = service.login(
        db,
        settings,
        account=payload.account,
        password=payload.password,
        client=payload.client,
    )
    response.set_cookie(
        key=settings.cookie_name,
        value=result.token,
        max_age=settings.session_hours * 3600,
        httponly=True,
        samesite="strict",
        secure=settings.cookie_secure,
        path="/",
    )
    try:
        recording.ensure_binding(db, settings, result.teacher["id"], result.teacher["account"])
    except Exception:  # 录音卡不可用不应阻断教师登录
        pass
    teacher = {**result.teacher, "profile": teacher_profiles.get_profile(db, result.teacher["id"])}
    return {
        "token": result.token,
        "expires_at": result.expires_at,
        "teacher": teacher,
        "school": result.school,
    }


@router.post("/logout")
def logout(
    response: Response,
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    service.logout(db, principal)
    response.delete_cookie(settings.cookie_name, path="/")
    return {"ok": True}


@router.get("/me")
def me(principal: Principal = Depends(current_principal), db: Database = Depends(get_db)) -> dict:
    data = service.snapshot(principal)
    data["teacher"]["profile"] = teacher_profiles.get_profile(db, principal.teacher_id)
    return data


@router.get("/profile")
def profile(principal: Principal = Depends(current_principal), db: Database = Depends(get_db)) -> dict:
    return teacher_profiles.get_profile(db, principal.teacher_id)
