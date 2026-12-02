"""事件队列：作业提交、成绩导入、家长留言。

中心只负责排队与回执，不主动推送（ADR-0013 D10）：教师打开工作台时拉取，
"下次打开可见"是产品承诺的一部分，界面上也这么写，不假装实时。

事件正文可能含学生信息，因此不出现在审计里——审计只记 kind 与条数。
"""

from __future__ import annotations

import json
import uuid

from app.core.clock import after_hours, now_iso
from app.core.db import Database
from app.core.errors import BadRequest, NotFound

KINDS = ("homework_submission", "grade_import", "parent_message", "notice")


def push(
    db: Database,
    *,
    kind: str,
    title: str,
    body: str = "",
    payload: dict | None = None,
    ttl_hours: int = 72,
) -> dict:
    if kind not in KINDS:
        raise BadRequest(f"事件类型只能是 {', '.join(KINDS)}", code="bad_kind")
    clean_title = (title or "").strip()
    if not clean_title:
        raise BadRequest("事件标题不能为空", code="missing_title")
    event_id = uuid.uuid4().hex
    db.execute(
        """INSERT INTO events (id, kind, title, body, payload, created_at, expires_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (
            event_id,
            kind,
            clean_title,
            (body or "").strip()[:4000],
            json.dumps(payload or {}, ensure_ascii=False, sort_keys=True),
            now_iso(),
            after_hours(max(1, min(ttl_hours, 24 * 30))),
        ),
    )
    return get(db, event_id)


def get(db: Database, event_id: str) -> dict:
    row = db.query_one("SELECT * FROM events WHERE id = ?", (event_id,))
    if row is None:
        raise NotFound("事件")
    return _view(row)


def pending(db: Database, teacher_id: str, *, limit: int = 50) -> list[dict]:
    rows = db.query(
        """SELECT e.* FROM events e
            LEFT JOIN event_receipts r ON r.event_id = e.id AND r.teacher_id = ?
            WHERE r.event_id IS NULL AND (e.expires_at IS NULL OR e.expires_at > ?)
            ORDER BY e.created_at DESC LIMIT ?""",
        (teacher_id, now_iso(), max(1, min(limit, 200))),
    )
    return [_view(row) for row in rows]


def ack(db: Database, teacher_id: str, event_id: str) -> dict:
    get(db, event_id)
    db.execute(
        """INSERT INTO event_receipts (event_id, teacher_id, acked_at)
           VALUES (?, ?, ?)
           ON CONFLICT (event_id, teacher_id) DO NOTHING""",
        (event_id, teacher_id, now_iso()),
    )
    return {"event_id": event_id, "acked": True}


def list_all(db: Database, *, limit: int = 100) -> list[dict]:
    rows = db.query("SELECT * FROM events ORDER BY created_at DESC LIMIT ?", (max(1, min(limit, 500)),))
    return [_view(row) for row in rows]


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
        "expires_at": row["expires_at"],
    }


__all__ = ["KINDS", "ack", "get", "list_all", "pending", "push"]
