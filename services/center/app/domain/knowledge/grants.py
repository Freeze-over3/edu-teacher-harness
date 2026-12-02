"""四库模型：通用库、校本库、受控库、教师自有库。

- `public`（通用库）：教材、课标、公开素材，全校可检索；
- `school`（校本库）：教研组共享资料，全校可检索；
- `controlled`（受控库）：试卷、内部评审材料，**默认不返回给教师**，
  需管理员按人授权（`kb_grants`，可带过期时间）；
- `private`（教师自有）：在教师本机，用关键词检索，不上中心。

检索结果的 `permission` 是跨库合成的输入：教师端拿到分类结果后按
"最严格档"合成（`most_restrictive`），再决定能不能进模型、能不能出云。
受控库命中一律按 `controlled` 处理——即使只引用了其中一句，答案也不能出校。
"""

from __future__ import annotations

import uuid

from app.core.clock import now_iso
from app.core.db import Database
from app.core.errors import BadRequest, Conflict, NotFound

CORPUS_PERMISSION = {"public": "public", "school": "school", "class": "controlled", "controlled": "controlled"}


def create_grant(
    db: Database,
    *,
    document_id: str,
    teacher_id: str,
    granted_by: str,
    ttl_hours: int = 0,
) -> dict:
    document = db.query_one("SELECT id, corpus FROM kb_documents WHERE id = ? AND deleted_at IS NULL", (document_id,))
    if document is None:
        raise NotFound("资料")
    if CORPUS_PERMISSION.get(str(document["corpus"])) != "controlled":
        raise BadRequest("只有受控库资料需要授权", code="not_controlled")
    teacher = db.query_one("SELECT id FROM teachers WHERE id = ?", (teacher_id,))
    if teacher is None:
        raise NotFound("教师")
    if db.query_one(
        "SELECT id FROM kb_grants WHERE document_id = ? AND teacher_id = ?", (document_id, teacher_id)
    ):
        raise Conflict("该教师已经能访问这份资料", code="grant_exists")
    grant_id = uuid.uuid4().hex
    expires_at = None
    if ttl_hours > 0:
        from app.core.clock import after_hours

        expires_at = after_hours(ttl_hours)
    db.execute(
        """INSERT INTO kb_grants (id, document_id, teacher_id, granted_by, created_at, expires_at)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (grant_id, document_id, teacher_id, granted_by, now_iso(), expires_at),
    )
    return {
        "id": grant_id,
        "document_id": document_id,
        "teacher_id": teacher_id,
        "granted_by": granted_by,
        "created_at": now_iso(),
        "expires_at": expires_at,
    }


def list_grants(db: Database, *, teacher_id: str = "", limit: int = 100) -> list[dict]:
    sql = """SELECT g.id, g.document_id, d.title, g.teacher_id, g.granted_by, g.created_at, g.expires_at
               FROM kb_grants g JOIN kb_documents d ON d.id = g.document_id"""
    params: list[object] = []
    if teacher_id:
        sql += " WHERE g.teacher_id = ?"
        params.append(teacher_id)
    sql += " ORDER BY g.created_at DESC LIMIT ?"
    params.append(max(1, min(limit, 500)))
    return [dict(row) for row in db.query(sql, params)]


def delete_grant(db: Database, grant_id: str) -> dict:
    row = db.query_one("SELECT id FROM kb_grants WHERE id = ?", (grant_id,))
    if row is None:
        raise NotFound("授权")
    db.execute("DELETE FROM kb_grants WHERE id = ?", (grant_id,))
    return {"id": grant_id, "deleted": True}


def granted_document_ids(db: Database, teacher_id: str) -> set[str]:
    rows = db.query(
        """SELECT document_id FROM kb_grants
            WHERE teacher_id = ? AND (expires_at IS NULL OR expires_at > ?)""",
        (teacher_id, now_iso()),
    )
    return {str(row["document_id"]) for row in rows}


__all__ = [
    "CORPUS_PERMISSION",
    "create_grant",
    "delete_grant",
    "granted_document_ids",
    "list_grants",
]
