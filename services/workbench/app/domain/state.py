"""本机状态：身份、令牌缓存、中心配置缓存、工作区位置。

缓存的意义只有一个：断网时还能用本机数据。因此所有缓存都带 ``updated_at``，
界面可以显示"配置来自 X 分钟前"，而不是假装是最新的。

令牌缓存按 ADR-0013 D7：有效期 12 小时；过期后只能查本地数据，必须回中心重新登录。
"""

from __future__ import annotations

import json

from app.core.clock import now_iso, parse_iso, is_past
from app.core.config import Settings
from app.core.db import Database

IDENTITY = "identity"
SESSION = "session"
RUNTIME_LOGOUT = "runtime_logout"
CENTER_CONFIG = "center_config"
WORKSPACE = "workspace_dir"


def get_meta(db: Database, key: str) -> str:
    row = db.query_one("SELECT value FROM local_meta WHERE key = ?", (key,))
    return str(row["value"]) if row else ""


def set_meta(db: Database, key: str, value: str) -> None:
    db.execute(
        """INSERT INTO local_meta (key, value, updated_at) VALUES (?, ?, ?)
           ON CONFLICT (key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at""",
        (key, value, now_iso()),
    )


def delete_meta(db: Database, key: str) -> None:
    db.execute("DELETE FROM local_meta WHERE key = ?", (key,))


def _display_school(name: str, code: str = "") -> str:
    """演示环境沿用学校中心的历史测试校名时，展示正式校名。"""
    if code == "test-school" or name == "Test-Middle-School":
        return "上海市明思实验学校"
    return name


def identity(db: Database, settings: Settings) -> dict:
    """运行时会话的身份优先；首次启动才回落到环境变量。"""
    if get_meta(db, RUNTIME_LOGOUT) == "1":
        return {"id": "", "account": "", "name": "", "school_name": "", "school_code": "", "source": "none"}
    raw = get_meta(db, IDENTITY)
    cached: dict = {}
    if raw:
        try:
            cached = json.loads(raw)
        except ValueError:
            cached = {}
    if cached and get_meta(db, SESSION):
        return {
            "id": str(cached.get("id", "")),
            "account": str(cached.get("account", "")),
            "name": str(cached.get("name", "")),
            "school_name": _display_school(str(cached.get("school_name", "")), str(cached.get("school_code", ""))),
            "school_code": str(cached.get("school_code", "")),
            "source": "runtime",
        }
    from_env = {
        "id": settings.teacher_id,
        "account": settings.teacher_account,
        "name": settings.teacher_name,
        "school_name": _display_school(settings.school_name, settings.school_code),
        "school_code": settings.school_code,
    }
    if from_env["name"] or from_env["account"]:
        set_meta(db, IDENTITY, json.dumps(from_env, ensure_ascii=False))
        return {**from_env, "source": "env"}
    if not cached:
        return {"id": "", "account": "", "name": "", "school_name": "", "school_code": "", "source": "none"}
    return {
        "id": str(cached.get("id", "")),
        "account": str(cached.get("account", "")),
        "name": str(cached.get("name", "")),
        "school_name": _display_school(str(cached.get("school_name", "")), str(cached.get("school_code", ""))),
        "school_code": str(cached.get("school_code", "")),
        "source": "cache",
    }


def store_identity(db: Database, teacher: dict, school: dict) -> None:
    set_meta(
        db,
        IDENTITY,
        json.dumps(
            {
                "id": str(teacher.get("id", "")),
                "account": str(teacher.get("account", "")),
                "name": str(teacher.get("name", "")),
                "school_name": str(school.get("name", "")),
                "school_code": str(school.get("code", "")),
            },
            ensure_ascii=False,
        ),
    )


def session(db: Database, settings: Settings) -> dict:
    """当前令牌：运行时会话优先，其次启动令牌，最后缓存；过期即视为无效。"""
    if get_meta(db, RUNTIME_LOGOUT) == "1":
        return {"token": "", "token_present": False, "expires_at": "", "valid": False, "source": "none"}
    raw = get_meta(db, SESSION)
    cached: dict = {}
    if raw:
        try:
            cached = json.loads(raw)
        except ValueError:
            cached = {}
    cached_token = str(cached.get("token", ""))
    token = cached_token or settings.token
    expires_at = str(cached.get("expires_at", "")) if cached_token else ""
    valid = bool(token) and (not expires_at or not is_past(expires_at))
    return {
        "token": token,
        "token_present": bool(token),
        "expires_at": expires_at,
        "valid": valid,
        "source": "runtime" if cached_token else ("env" if settings.token else "none"),
    }


def clear_session(db: Database, settings: Settings) -> dict:
    """退出后不再回落到启动令牌，必须重新登录。"""
    delete_meta(db, SESSION)
    delete_meta(db, IDENTITY)
    set_meta(db, RUNTIME_LOGOUT, "1")
    return session(db, settings)


def store_session(db: Database, settings: Settings, payload: dict) -> dict:
    token = str(payload.get("token", "") or settings.token)
    if not token:
        raise ValueError("缺少令牌")
    set_meta(
        db,
        SESSION,
        json.dumps({"token": token, "expires_at": str(payload.get("expires_at", ""))}, ensure_ascii=False),
    )
    teacher = payload.get("teacher") or {}
    school = payload.get("school") or {}
    if teacher:
        store_identity(db, teacher, school)
    delete_meta(db, RUNTIME_LOGOUT)
    return session(db, settings)


def center_config(db: Database) -> dict:
    raw = get_meta(db, CENTER_CONFIG)
    if not raw:
        return {"config": None, "fetched_at": ""}
    try:
        parsed = json.loads(raw)
    except ValueError:
        return {"config": None, "fetched_at": ""}
    if not isinstance(parsed, dict):
        return {"config": None, "fetched_at": ""}
    return {"config": parsed.get("config"), "fetched_at": str(parsed.get("fetched_at", ""))}


def store_center_config(db: Database, config: dict) -> None:
    set_meta(db, CENTER_CONFIG, json.dumps({"config": config, "fetched_at": now_iso()}, ensure_ascii=False))


def workspace_dir(db: Database) -> str:
    return get_meta(db, WORKSPACE)


def store_workspace_dir(db: Database, value: str) -> None:
    if value:
        set_meta(db, WORKSPACE, value)
    else:
        delete_meta(db, WORKSPACE)


def cached_at(db: Database, key: str) -> str:
    row = db.query_one("SELECT updated_at FROM local_meta WHERE key = ?", (key,))
    return str(row["updated_at"]) if row else ""


__all__ = [
    "CENTER_CONFIG",
    "IDENTITY",
    "RUNTIME_LOGOUT",
    "SESSION",
    "WORKSPACE",
    "cached_at",
    "center_config",
    "clear_session",
    "delete_meta",
    "get_meta",
    "identity",
    "session",
    "set_meta",
    "store_center_config",
    "store_identity",
    "store_session",
    "store_workspace_dir",
    "workspace_dir",
]
