"""教师任职关系：教务同步/名单导入后的权威副本，登录时下发。"""

from __future__ import annotations

import uuid
from datetime import date

from app.core.db import Database
from app.core.errors import BadRequest, NotFound

ROLES = ("subject_teacher", "head_teacher", "grade_leader")
STATUSES = ("active", "inactive", "stale")


def _today() -> str:
    return date.today().isoformat()


def _active(row: dict, today: str) -> bool:
    if str(row.get("status") or "") != "active":
        return False
    start = str(row.get("valid_from") or "")
    end = str(row.get("valid_to") or "")
    return (not start or start <= today) and (not end or end >= today)


def list_for_account(db: Database, school_id: str, account: str, *, active_only: bool = True) -> list[dict]:
    rows = [
        dict(row)
        for row in db.query(
            "SELECT * FROM teacher_assignments WHERE school_id = ? AND account = ? ORDER BY class_name, subject, role",
            (school_id, account),
        )
    ]
    today = _today()
    if active_only:
        rows = [row for row in rows if _active(row, today)]
    return [
        {
            "class_name": str(row["class_name"]),
            "subject": str(row["subject"]),
            "role": str(row["role"]),
            "valid_from": str(row["valid_from"]),
            "valid_to": str(row["valid_to"]),
            "source": str(row["source"]),
        }
        for row in rows
    ]


def replace_account(db: Database, school_id: str, account: str, rows: list[dict], *, source: str = "academic") -> dict:
    """整批替换某账号的有效关系；旧关系保留为 inactive，便于追溯。"""
    stamp = date.today().isoformat()
    db.execute(
        "UPDATE teacher_assignments SET status = 'inactive', updated_at = ? WHERE school_id = ? AND account = ? AND status = 'active'",
        (stamp, school_id, account),
    )
    saved = 0
    for item in rows:
        role = str(item.get("role") or "subject_teacher")
        class_name = str(item.get("class_name") or "").strip()
        subject = str(item.get("subject") or "").strip()
        if role not in ROLES:
            raise BadRequest("未知职责：" + role, code="bad_assignment_role")
        if not class_name:
            raise BadRequest("任职关系缺少班级", code="missing_assignment_class")
        if role == "subject_teacher" and not subject:
            raise BadRequest("任课关系缺少学科", code="missing_assignment_subject")
        start = str(item.get("valid_from") or _today())
        end = str(item.get("valid_to") or "")
        if end and end < start:
            raise BadRequest("失效日期不能早于生效日期", code="bad_assignment_dates")
        db.execute(
            """INSERT INTO teacher_assignments
                   (id, school_id, account, class_name, subject, role, valid_from, valid_to, status, source, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?, ?)""",
            (uuid.uuid4().hex, school_id, account, class_name, subject, role, start, end, source, stamp, stamp),
        )
        saved += 1
    return {"account": account, "saved": saved}


def seed(db: Database, school_id: str) -> None:
    rows = {
        "teacher01": [
            {"class_name": "七年级（2）班", "subject": "数学", "role": "subject_teacher"},
            {"class_name": "七年级（2）班", "subject": "", "role": "head_teacher"},
            {"class_name": "五年级（1）班", "subject": "语文", "role": "subject_teacher"},
        ],
        "teacher02": [
            {"class_name": "五年级（1）班", "subject": "数学", "role": "subject_teacher"},
        ],
    }
    exists = db.scalar("SELECT COUNT(*) FROM teacher_assignments WHERE school_id = ?", (school_id,))
    if int(exists or 0):
        return
    for account, assignments in rows.items():
        if db.query_one("SELECT id FROM teachers WHERE school_id = ? AND account = ?", (school_id, account)):
            replace_account(db, school_id, account, assignments, source="seed")


def requirement(rows: list[dict], class_name: str, subject: str = "", *, head_only: bool = False) -> bool:
    for row in rows:
        if row["class_name"] != class_name:
            continue
        if head_only and row["role"] != "head_teacher":
            continue
        if subject and row["subject"] and row["subject"] != subject:
            continue
        return True
    return False


__all__ = ["ROLES", "STATUSES", "list_for_account", "replace_account", "requirement", "seed"]
