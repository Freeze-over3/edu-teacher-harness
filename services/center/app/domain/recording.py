"""录音卡服务（lvdou-server）适配：账号绑定、录音列表、转写与摘要。

设计：

- 管理员用「录音账号 + 口令」给教师绑定；中心代登录后**只保存 JWT 与过期时间**，
  不保存口令；
- 教师端通过中心读自己的录音，中心用绑定令牌转发，教师端拿不到录音服务的令牌；
- 录音内容属于教师个人数据：原音不落中心，只透传列表/转写/摘要文本。
"""

from __future__ import annotations

import json
import uuid
from datetime import timedelta

import httpx
from app.api.deps import Principal
from app.core.clock import now, now_iso, to_iso
from app.core.config import Settings
from app.core.db import Database
from app.core.errors import AppError, BadRequest, NotFound
from app.domain import audit

TIMEOUT = 30.0


def _client_factory() -> httpx.Client:
    return httpx.Client(timeout=TIMEOUT, verify=False)


def _call(settings: Settings, method: str, path: str, token: str = "", json: dict | None = None) -> dict:
    base = settings.recording_base.rstrip("/")
    headers = {"authorization": f"Bearer {token}"} if token else {}
    try:
        with _client_factory() as client:
            response = client.request(method, f"{base}{path}", headers=headers, json=json)
            response.raise_for_status()
            payload = response.json()
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code in (401, 403):
            raise AppError(401, "recording_unauthorized", "录音服务登录已失效") from exc
        raise AppError(502, "recording_unreachable", f"录音服务不可用：{type(exc).__name__}") from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise AppError(502, "recording_unreachable", f"录音服务不可用：{type(exc).__name__}") from exc
    return payload if isinstance(payload, dict) else {}


def login(settings: Settings, account: str, password: str) -> dict:
    payload = _call(settings, "POST", "/v1/auth/login", json={"account": account, "password": password})
    token = str(payload.get("accessToken", ""))
    if not token:
        raise AppError(502, "recording_login_failed", "录音服务没有返回令牌")
    return payload


def bind(
    db: Database,
    settings: Settings,
    reviewer: Principal,
    *,
    teacher_id: str,
    account: str,
    password: str,
) -> dict:
    if not account.strip() or not password:
        raise BadRequest("录音账号与口令不能为空", code="missing_credentials")
    payload = login(settings, account.strip(), password)
    expires_at = to_iso(now() + timedelta(days=7))
    db.execute(
        """INSERT INTO recording_accounts (teacher_id, account, token, expires_at, updated_at)
           VALUES (?, ?, ?, ?, ?)
           ON CONFLICT (teacher_id) DO UPDATE SET
               account = excluded.account, token = excluded.token,
               expires_at = excluded.expires_at, updated_at = excluded.updated_at""",
        (teacher_id, account.strip(), str(payload["accessToken"]), expires_at, now_iso()),
    )
    audit.record(
        db,
        school_id=reviewer.school_id,
        teacher_id=reviewer.teacher_id,
        action="recording.bound",
        subject=teacher_id,
        detail={"account": account.strip()},
    )
    return {"teacher_id": teacher_id, "account": account.strip(), "expires_at": expires_at}


def binding(db: Database, teacher_id: str) -> dict | None:
    row = db.query_one("SELECT * FROM recording_accounts WHERE teacher_id = ?", (teacher_id,))
    return dict(row) if row else None


def unbind(db: Database, reviewer: Principal, teacher_id: str) -> dict:
    db.execute("DELETE FROM recording_accounts WHERE teacher_id = ?", (teacher_id,))
    audit.record(db, school_id=reviewer.school_id, teacher_id=reviewer.teacher_id, action="recording.unbound", subject=teacher_id)
    return {"teacher_id": teacher_id, "bound": False}


def _token(db: Database, teacher_id: str) -> str:
    row = binding(db, teacher_id)
    if row is None:
        raise NotFound("录音账号未绑定")
    return str(row["token"])


def ensure_binding(db: Database, settings: Settings, teacher_id: str, account: str, *, force: bool = False) -> None:
    """登录后按账号映射自动绑定/续期录音卡账号；force 时忽略本地过期时间强制重登。"""
    row = binding(db, teacher_id)
    expires = str(row.get("expires_at") or "") if row else ""
    if not force and row and expires and expires > to_iso(now() + timedelta(seconds=60)):
        return
    raw = (settings.recording_accounts or "").strip()
    if not raw:
        return
    try:
        mapping = json.loads(raw)
    except ValueError:
        return
    item = mapping.get(account) if isinstance(mapping, dict) else None
    if not isinstance(item, dict):
        return
    login_account = str(item.get("account") or "").strip()
    password = str(item.get("password") or "")
    if not login_account or not password:
        return
    payload = login(settings, login_account, password)
    db.execute(
        """INSERT INTO recording_accounts (teacher_id, account, token, expires_at, updated_at)
           VALUES (?, ?, ?, ?, ?)
           ON CONFLICT (teacher_id) DO UPDATE SET account = excluded.account, token = excluded.token,
               expires_at = excluded.expires_at, updated_at = excluded.updated_at""",
        (teacher_id, login_account, str(payload["accessToken"]), to_iso(now() + timedelta(days=7)), now_iso()),
    )


def _login_and_store(db: Database, settings: Settings, principal: Principal) -> str:
    account = str(principal.teacher.get("account") or "")
    ensure_binding(db, settings, principal.teacher_id, account, force=True)
    return _token(db, principal.teacher_id)


def _call_with_refresh(db: Database, settings: Settings, principal: Principal, path: str) -> dict:
    ensure_binding(db, settings, principal.teacher_id, str(principal.teacher.get("account") or ""))
    token = _token(db, principal.teacher_id)
    try:
        return _call(settings, "GET", path, token)
    except AppError as exc:
        if exc.code != "recording_unauthorized":
            raise
        token = _login_and_store(db, settings, principal)
        return _call(settings, "GET", path, token)


def recordings(db: Database, settings: Settings, principal: Principal, *, limit: int = 20) -> dict:
    payload = _call_with_refresh(db, settings, principal, f"/v1/records?limit={max(1, min(limit, 50))}")
    items = payload.get("items", [])
    return {"items": items if isinstance(items, list) else []}


def recording_detail(db: Database, settings: Settings, principal: Principal, record_id: str) -> dict:
    record = _call_with_refresh(db, settings, principal, f"/v1/records/{record_id}")
    transcript = _call_with_refresh(db, settings, principal, f"/v1/records/{record_id}/transcript")
    summary = _call_with_refresh(db, settings, principal, f"/v1/records/{record_id}/summary")
    return {"record": record, "transcript": transcript, "summary": summary}


__all__ = [
    "bind",
    "binding",
    "login",
    "recording_detail",
    "ensure_binding",
    "recordings",
    "unbind",
]
