"""本机身份、会话缓存、设置与同步。

这些接口是"壳"的部分：教师端页面用它们显示"我是谁、连没连上中心、配置是什么时候的"。
任何一次同步失败都不抛 5xx——同步失败是正常状态（断网、NAS 维护），
界面显示"离线"比弹错误更有用。
"""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app import __version__
from app.api.deps import get_db, get_settings
from app.core.config import Settings
from app.core.errors import AppError
from app.core.clock import now_iso
from app.core.db import Database
from app.domain import audit, events, state
from app.domain.center import Center

router = APIRouter(prefix="/api", tags=["session"])

CENTER_DOCS = "center_docs"


class SessionIn(BaseModel):
    token: str = Field(default="", max_length=200)
    expires_at: str = Field(default="", max_length=40)
    teacher: dict = Field(default_factory=dict)
    school: dict = Field(default_factory=dict)


class LoginIn(BaseModel):
    account: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=1, max_length=200)


class SubmitIn(BaseModel):
    corpus: str = Field(default="school", max_length=16)
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1)
    source: str = Field(default="", max_length=200)


class WorkspaceIn(BaseModel):
    workspace_dir: str = Field(default="", max_length=512)


def center_of(request: Request) -> Center:
    return request.app.state.center


@router.get("/whoami")
def whoami(
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    identity = state.identity(db, settings)
    return {
        "teacher": {"id": identity["id"], "account": identity["account"], "name": identity["name"]},
        "school": {"name": identity["school_name"], "code": identity["school_code"]},
        "source": identity["source"],
    }


@router.get("/auth/me")
def auth_me(
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return whoami(db, settings)


@router.post("/auth/login")
def auth_login(
    payload: LoginIn,
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """运行时重新登录：不重启 DSH，直接把新令牌写入本机会话。"""
    result = center_of(request).login(payload.account, payload.password)
    if not result.ok or not result.data:
        raise AppError(502 if result.data is None else 401, "login_failed", result.error or "登录失败")
    token = str(result.data.get("token", "") or "")
    if not token:
        raise AppError(401, "login_failed", "登录响应缺少令牌")
    state.store_session(
        db,
        settings,
        {
            "token": token,
            "expires_at": str(result.data.get("expires_at", "")),
            "teacher": result.data.get("teacher") or {},
            "school": result.data.get("school") or {},
        },
    )
    return {"ok": True, **whoami(db, settings)}


@router.post("/auth/logout")
def auth_logout(
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    state.clear_session(db, settings)
    return {"ok": True}


@router.get("/session")
def read_session(
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    current = state.session(db, settings)
    return {
        "token_present": current["token_present"],
        "valid": current["valid"],
        "expires_at": current["expires_at"],
        "source": current["source"],
    }


@router.put("/session")
def write_session(
    payload: SessionIn,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    try:
        current = state.store_session(db, settings, payload.model_dump())
    except ValueError:
        return {"ok": False, "error": "缺少令牌"}
    return {"ok": True, "valid": current["valid"], "expires_at": current["expires_at"]}


@router.post("/kb/submit")
def submit_knowledge(
    payload: SubmitIn,
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """教师投稿：本机服务持令牌转给中心，教师端不直接接触中心接口。"""
    token = state.session(db, settings)["token"]
    result = center_of(request).post("/api/kb/submissions", token, json=payload.model_dump())
    if not result.ok or result.data is None:
        raise AppError(502, "center_unavailable", result.error or "校内中心不可用")
    return result.data


@router.get("/kb/submissions/mine")
def my_kb_submissions(
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    token = state.session(db, settings)["token"]
    result = center_of(request).get("/api/kb/submissions/mine", token)
    if not result.ok:
        raise AppError(502, "center_unavailable", result.error or "校内中心不可用")
    return result.data or {"items": []}


@router.get("/settings")
def read_settings(db: Database = Depends(get_db)) -> dict:
    return {"workspace_dir": state.workspace_dir(db)}


@router.put("/settings/workspace")
def write_workspace(payload: WorkspaceIn, db: Database = Depends(get_db)) -> dict:
    value = payload.workspace_dir.strip()
    state.store_workspace_dir(db, value)
    audit.record(db, action="settings.workspace_changed", subject=value)
    return {"workspace_dir": value}


@router.get("/capabilities")
def read_capabilities(db: Database = Depends(get_db)) -> dict:
    cached = state.center_config(db)
    config = cached["config"] or {}
    items = config.get("capabilities") if isinstance(config, dict) else []
    return {
        "items": items if isinstance(items, list) else [],
        "fetched_at": cached["fetched_at"],
        "source": "center-cache" if cached["config"] else "empty",
    }


@router.get("/bootstrap")
def bootstrap(
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
    center: Center = Depends(center_of),
) -> dict:
    identity = state.identity(db, settings)
    current = state.session(db, settings)
    cached = state.center_config(db)
    return {
        "app": settings.app_name,
        "version": __version__,
        "teacher": {"id": identity["id"], "account": identity["account"], "name": identity["name"]},
        "school": {"name": identity["school_name"], "code": identity["school_code"]},
        "session": {
            "valid": current["valid"],
            "expires_at": current["expires_at"],
            "source": current["source"],
        },
        "center": {
            "url": settings.center_url,
            "configured": center.enabled(),
            "reachable": request.app.state.center_reachable,
            "checked_at": request.app.state.center_checked_at,
        },
        "config": cached["config"],
        "config_fetched_at": cached["fetched_at"],
        "capabilities": (cached["config"] or {}).get("capabilities", []) if cached["config"] else [],
        "events_unread": events.unread_count(db),
        "audit_pending": audit.pending_count(db),
        "workspace_root": str(settings.workspace_root),
        "offline": not request.app.state.center_reachable,
    }


@router.post("/center/sync")
def sync_center(
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
    center: Center = Depends(center_of),
) -> dict:
    """拉配置、拉事件、补报审计。每一步独立成功或失败，各自汇报。"""
    current = state.session(db, settings)
    token = current["token"]
    report: dict = {"ok": False, "config": False, "events": 0, "audit": 0, "error": ""}

    config_result = center.get("/api/config", token)
    if config_result.ok and config_result.data is not None:
        state.store_center_config(db, config_result.data)
        store_center_docs(db, center, token)
        report["config"] = True
    else:
        report["error"] = config_result.error

    event_report = events.sync(db, center, token)
    report["events"] = int(event_report.get("added", 0))
    if not event_report.get("ok") and not report["error"]:
        report["error"] = str(event_report.get("error", ""))

    flush_report = audit.flush(db, center, token)
    report["audit"] = int(flush_report.get("sent", 0))
    if flush_report.get("error") and not report["error"]:
        report["error"] = str(flush_report["error"])

    reachable = bool(config_result.ok or event_report.get("ok"))
    request.app.state.center_reachable = reachable
    request.app.state.center_checked_at = now_iso()
    report["ok"] = reachable
    return report


def store_center_docs(db: Database, center: Center, token: str) -> int:
    result = center.get("/api/kb/documents", token, params={"limit": 200})
    if not result.ok or result.data is None:
        return 0
    items = result.data.get("items", [])
    if not isinstance(items, list):
        return 0
    state.set_meta(db, CENTER_DOCS, json.dumps(items, ensure_ascii=False))
    return len(items)


def center_docs(db: Database) -> list[dict]:
    raw = state.get_meta(db, CENTER_DOCS)
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except ValueError:
        return []
    return parsed if isinstance(parsed, list) else []


__all__ = ["CENTER_DOCS", "center_docs", "router", "store_center_docs"]
