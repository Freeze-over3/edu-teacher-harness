"""能力包：把工具集与提示词模板做成学校可开关的单元。

这与 ADR-0002"云端不做插件注册表"并不冲突：代码仍然是产品固定的领域模块，
能力包只决定"这个学校开放哪些工具、用哪份提示词"。加载的是数据，不是第三方代码。
"""

from __future__ import annotations

import json

from app.api.deps import Principal
from app.core.clock import now_iso
from app.core.db import Database
from app.core.errors import Conflict, NotFound


def list_effective(db: Database, principal: Principal) -> list[dict]:
    rows = db.query(
        """SELECT p.key, p.name, p.description, p.tools, p.prompt, p.required,
                  (p.required OR COALESCE(s.enabled, p.enabled)) AS enabled
             FROM capability_packs p
             LEFT JOIN school_capabilities s
               ON s.key = p.key AND s.school_id = ?
            ORDER BY p.key""",
        (principal.school_id,),
    )
    items = []
    for row in rows:
        tools = _loads(row["tools"])
        items.append(
            {
                "key": str(row["key"]),
                "name": str(row["name"]),
                "description": str(row["description"]),
                "tools": tools,
                "prompt": str(row["prompt"]) if row["enabled"] else "",
                "enabled": bool(row["enabled"]),
                "required": bool(row["required"]),
            }
        )
    return items


def enabled_tools(db: Database, school_id: str) -> set[str]:
    rows = db.query(
        """SELECT p.tools FROM capability_packs p
             LEFT JOIN school_capabilities s ON s.key = p.key AND s.school_id = ?
            WHERE p.required = 1 OR COALESCE(s.enabled, p.enabled) = 1""",
        (school_id,),
    )
    tools: set[str] = set()
    for row in rows:
        tools.update(_loads(row["tools"]))
    return tools


def set_enabled(db: Database, principal: Principal, key: str, enabled: bool) -> dict:
    row = db.query_one("SELECT key, name, required FROM capability_packs WHERE key = ?", (key,))
    if row is None:
        raise NotFound("能力包")
    if not enabled and row["required"]:
        raise Conflict(f"「{row['name']}」是基础能力，不能关闭", code="capability_required")
    db.execute(
        """INSERT INTO school_capabilities (school_id, key, enabled, updated_at)
           VALUES (?, ?, ?, ?)
           ON CONFLICT (school_id, key) DO UPDATE SET enabled = excluded.enabled, updated_at = excluded.updated_at""",
        (principal.school_id, key, 1 if enabled else 0, now_iso()),
    )
    return {"key": key, "enabled": bool(enabled)}


def prompt_of(db: Database, principal: Principal, key: str) -> str:
    rows = list_effective(db, principal)
    for item in rows:
        if item["key"] == key and item["enabled"]:
            return item["prompt"]
    return ""


def _loads(value: str) -> list[str]:
    try:
        parsed = json.loads(value or "[]")
    except ValueError:
        return []
    return [str(item) for item in parsed] if isinstance(parsed, list) else []


__all__ = ["enabled_tools", "list_effective", "prompt_of", "set_enabled"]
