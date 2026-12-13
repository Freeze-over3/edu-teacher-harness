"""教师任职缓存与权限断言。"""

from __future__ import annotations

from app.core.clock import now_iso
from app.core.db import Database
from app.core.errors import Forbidden, NotFound

HEAD_ROLES = {"head_teacher"}
SUBJECT_ROLES = {"subject_teacher", "head_teacher"}


def sync(db: Database, profile: dict) -> None:
    """把中心 profile 下发的 assignments 写入本机缓存；无 assignments 时保留旧缓存。"""
    assignments = profile.get("assignments")
    if not isinstance(assignments, list) or not assignments:
        return
    account = str(profile.get("account") or "")
    if not account:
        return
    db.execute("DELETE FROM teacher_assignment_cache WHERE account = ?", (account,))
    stamp = now_iso()
    for item in assignments:
        if not isinstance(item, dict):
            continue
        db.execute(
            """INSERT OR REPLACE INTO teacher_assignment_cache
                   (account, class_name, subject, role, valid_from, valid_to, synced_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                account,
                str(item.get("class_name") or ""),
                str(item.get("subject") or ""),
                str(item.get("role") or "subject_teacher"),
                str(item.get("valid_from") or ""),
                str(item.get("valid_to") or ""),
                stamp,
            ),
        )


def _rows(db: Database, account: str) -> list[dict]:
    return [dict(row) for row in db.query("SELECT * FROM teacher_assignment_cache WHERE account = ?", (account,))]


def _class_name(db: Database, class_id: str) -> str:
    row = db.query_one("SELECT name FROM org_classes WHERE id = ? AND deleted_at IS NULL", (class_id,))
    if row is None:
        raise NotFound("班级")
    return str(row["name"])


def assignments(db: Database, profile: dict, class_id: str = "") -> list[dict]:
    account = str(profile.get("account") or "")
    rows = _rows(db, account) if account else []
    if rows:
        if not class_id:
            return rows
        name = _class_name(db, class_id)
        today = now_iso()[:10]
        return [
            row for row in rows
            if row["class_name"] == name
            and (not row["valid_from"] or row["valid_from"] <= today)
            and (not row["valid_to"] or row["valid_to"] >= today)
        ]
    # 兼容旧账号：没有任职缓存时沿用 profile 的 classes/roles，避免升级后锁死。
    classes = profile.get("classes") or []
    if class_id and _class_name(db, class_id) not in classes:
        return []
    is_head = "class_teacher" in (profile.get("roles") or [])
    subjects = profile.get("subjects") or ["数学"]
    names = classes if not class_id else [_class_name(db, class_id)]
    rows = []
    for name in names:
        if is_head:
            rows.append({"class_name": name, "subject": "", "role": "head_teacher"})
        for subject in subjects:
            rows.append({"class_name": name, "subject": subject, "role": "subject_teacher"})
    return rows


def can(db: Database, profile: dict, class_id: str, *, subject: str = "", head_only: bool = False) -> bool:
    rows = assignments(db, profile, class_id)
    if head_only:
        return any(row["role"] in HEAD_ROLES for row in rows)
    if not subject:
        return bool(rows)
    # 班主任（head_teacher）在本班也有该学科的权限：任职缓存与兼容路径给同一结论。
    return any(
        row["role"] in SUBJECT_ROLES and (not row["subject"] or row["subject"] == subject)
        for row in rows
    )


def require(db: Database, profile: dict, class_id: str, *, subject: str = "", head_only: bool = False) -> None:
    if not can(db, profile, class_id, subject=subject, head_only=head_only):
        raise Forbidden("当前账号没有该班级/学科的权限")


__all__ = ["assignments", "can", "require", "sync"]
