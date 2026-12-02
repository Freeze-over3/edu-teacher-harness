"""家长消息：教师确认后记录并交给渠道；当前渠道为 manual（只记录不发送）。"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
import uuid

from app.core.clock import now_iso
from app.core.config import Settings
from app.core.db import Database
from app.core.errors import BadRequest, NotFound
from app.domain import audit
from app.domain.teaching import class_edu, parent_channel

MAX_BODY = 2000


def send_message(db: Database, settings: Settings, student_id: str, *, title: str, body: str, sender_account: str = "", sender_subject: str = "") -> dict:
    student = class_edu.get_student(db, student_id)
    clean_body = (body or "").strip()
    if len(clean_body) < 8:
        raise BadRequest("消息内容太短，请写清事实与需要家长配合的事项", code="message_too_short")
    if len(clean_body) > MAX_BODY:
        raise BadRequest(f"消息不超过 {MAX_BODY} 字", code="message_too_long")
    mapping = db.query_one(
        "SELECT parent_userid FROM student_parent_map WHERE student_id = ? AND parent_userid != '' LIMIT 1",
        (student_id,),
    )
    channel = parent_channel.get_channel(settings)
    channel_name = channel.name
    message_id = uuid.uuid4().hex
    if mapping and settings.center_url and settings.token:
        request = urllib.request.Request(
            settings.center_url.rstrip("/") + "/api/channels/wecom/send-parent",
            data=json.dumps({"parent_userid": [str(mapping["parent_userid"])], "content": clean_body}, ensure_ascii=False).encode("utf-8"),
            method="POST",
            headers={"Content-Type": "application/json", "Authorization": "Bearer " + settings.token},
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                json.loads(response.read() or b"{}")
            receipt = {"status": "sent", "external_ref": "", "note": "已通过学校通知发送给家长"}
        except (urllib.error.URLError, TimeoutError) as exc:
            receipt = {"status": "failed", "external_ref": "", "note": f"家长通道不可达：{type(exc).__name__}"}
        channel_name = "wecom_parent"
    else:
        receipt = channel.send(message={
        "id": message_id,
        "student_id": student_id,
        "student_name": str(student.get("name") or ""),
        "title": (title or "").strip()[:120],
        "body": clean_body,
        })
    stamp = now_iso()
    db.execute(
        """INSERT INTO parent_messages
               (id, student_id, title, body, channel, status, external_ref, note, created_at, sent_at, sender_account, sender_subject)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            message_id,
            student_id,
            (title or "").strip()[:120],
            clean_body,
            channel_name,
            str(receipt.get("status") or "recorded")[:16],
            str(receipt.get("external_ref") or "")[:200],
            str(receipt.get("note") or "")[:300],
            stamp,
            stamp,
            sender_account[:64],
            sender_subject[:40],
        ),
    )
    audit.record(
        db,
        action="class_edu.parent_message_recorded",
        subject=message_id,
        detail={"student_id": student_id, "channel": channel_name, "status": str(receipt.get("status") or "")},
    )
    return get_message(db, message_id)


def get_message(db: Database, message_id: str) -> dict:
    row = db.query_one("SELECT * FROM parent_messages WHERE id = ?", (message_id,))
    if row is None:
        raise NotFound("家长消息")
    return _view(dict(row))


def list_messages(db: Database, student_id: str) -> dict:
    class_edu.get_student(db, student_id)
    rows = db.query("SELECT * FROM parent_messages WHERE student_id = ? ORDER BY created_at DESC LIMIT 20", (student_id,))
    return {"items": [_view(dict(row)) for row in rows]}


def _view(row: dict) -> dict:
    return {
        "id": str(row["id"]),
        "student_id": str(row["student_id"]),
        "title": str(row["title"]),
        "body": str(row["body"]),
        "channel": str(row["channel"]),
        "status": str(row["status"]),
        "note": str(row["note"]),
        "created_at": str(row["created_at"]),
        "sent_at": str(row["sent_at"]),
        "sender_account": str(row.get("sender_account") or ""),
        "sender_subject": str(row.get("sender_subject") or ""),
    }


__all__ = ["get_message", "list_messages", "send_message"]
