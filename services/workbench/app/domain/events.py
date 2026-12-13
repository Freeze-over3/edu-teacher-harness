"""事件缓存：中心队列 + 本机通知。

v1 不常驻推送（ADR-0013 D10）：打开工作台时拉一次，读过的打回执。
界面文案统一写"下次打开可见"，不承诺实时。
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from urllib.parse import quote

from app.core.clock import now_iso
from app.core.db import Database
from app.core.errors import NotFound
from app.domain import audit
from app.domain.center import Center


def sync(db: Database, center: Center, token: str) -> dict:
    result = center.get("/api/events", token, params={"limit": 100})
    if not result.ok or result.data is None:
        return {"ok": False, "error": result.error, "added": 0}
    added = 0
    for item in result.data.get("items", []):
        if not isinstance(item, dict) or not item.get("id"):
            continue
        changed = db.execute(
            """INSERT OR IGNORE INTO events (id, kind, title, body, payload, created_at, source, synced)
               VALUES (?, ?, ?, ?, ?, ?, 'center', 0)""",
            (
                str(item["id"]),
                str(item.get("kind", "notice")),
                str(item.get("title", "")),
                str(item.get("body", "")),
                json.dumps(item.get("payload") or {}, ensure_ascii=False),
                str(item.get("created_at") or now_iso()),
            ),
        )
        added += changed
    return {"ok": True, "error": "", "added": added}


def list_items(db: Database, *, limit: int = 100, unread_only: bool = False) -> list[dict]:
    sql = "SELECT id, kind, title, body, payload, created_at, source, read_at FROM events"
    if unread_only:
        sql += " WHERE read_at IS NULL"
    rows = db.query(sql)
    # created_at 是 ISO 字符串，混时区时按字符串排会错序：按真实时间戳排。
    rows.sort(key=lambda row: _sort_key(row["created_at"]), reverse=True)
    rows = rows[: max(1, min(limit, 500))]
    return [_view(row) for row in rows]


def _sort_key(value: str) -> tuple[float, str]:
    """把 ISO 时间串折成可比较的时间戳；解析不了就按原字符串排，保持稳定。"""
    text = str(value or "")
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return (0.0, text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return (parsed.timestamp(), text)


def unread_count(db: Database) -> int:
    return int(db.scalar("SELECT COUNT(*) FROM events WHERE read_at IS NULL") or 0)


def ack(db: Database, center: Center, token: str, event_id: str) -> dict:
    row = db.query_one("SELECT id FROM events WHERE id = ?", (event_id,))
    if row is None:
        raise NotFound("事件")
    db.execute("UPDATE events SET read_at = ? WHERE id = ? AND read_at IS NULL", (now_iso(), event_id))
    result = center.post(f"/api/events/{quote(str(event_id), safe='')}/ack", token)
    synced = 1 if result.ok else 0
    db.execute("UPDATE events SET synced = ? WHERE id = ?", (synced, event_id))
    audit.record(db, action="event.read", subject=event_id, detail={"center_synced": bool(synced)})
    return {"id": event_id, "read": True, "center_synced": bool(synced), "error": "" if result.ok else result.error}


def _view(row: dict) -> dict:
    try:
        payload = json.loads(str(row["payload"] or "{}"))
    except ValueError:
        payload = {}
    return {
        "id": str(row["id"]),
        "kind": str(row["kind"]),
        "title": str(row["title"]),
        "body": str(row["body"]),
        "payload": payload if isinstance(payload, dict) else {},
        "created_at": str(row["created_at"]),
        "source": str(row["source"]),
        "read": row["read_at"] is not None,
        "read_at": row["read_at"],
    }


__all__ = ["ack", "list_items", "sync", "unread_count"]
