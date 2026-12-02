"""班级动态事件：作业、家长沟通、观察等写入时自动生成，不要求任课重复推送。"""

from __future__ import annotations

import uuid

from app.core.db import Database
from app.core.errors import NotFound
from app.core.clock import now_iso


def record(
    db: Database,
    *,
    class_id: str,
    student_id: str = "",
    actor_account: str = "",
    actor_role: str = "",
    source_subject: str = "",
    event_type: str,
    source_type: str,
    source_id: str,
    title: str,
    summary: str = "",
    priority: str = "normal",
) -> dict:
    event_id = uuid.uuid4().hex
    stamp = now_iso()
    db.execute(
        """INSERT INTO class_activity_events
               (id, class_id, student_id, actor_account, actor_role, source_subject,
                event_type, source_type, source_id, title, summary, priority, occurred_at, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            event_id, class_id, student_id, actor_account, actor_role, source_subject,
            event_type, source_type, source_id, str(title)[:200], str(summary)[:500],
            "highlight" if priority == "highlight" else "normal", stamp, stamp,
        ),
    )
    return {"id": event_id}


def list_for_class(db: Database, class_id: str, *, limit: int = 100) -> list[dict]:
    rows = db.query(
        "SELECT * FROM class_activity_events WHERE class_id = ? ORDER BY occurred_at DESC, created_at DESC LIMIT ?",
        (class_id, max(1, min(int(limit), 200))),
    )
    return [dict(row) for row in rows]


def mark_read(db: Database, event_id: str) -> dict:
    row = db.query_one("SELECT id FROM class_activity_events WHERE id = ?", (event_id,))
    if row is None:
        raise NotFound("班级动态")
    db.execute("UPDATE class_activity_events SET head_read_at = ? WHERE id = ?", (now_iso(), event_id))
    return {"id": event_id, "read": True}


__all__ = ["list_for_class", "mark_read", "record"]
