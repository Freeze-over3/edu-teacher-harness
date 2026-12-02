"""教师投稿与审核：教师只读公共库，但可以提交资料；管理员批准后入库。

设计取舍：

- 投稿单独一张表，**不进检索**，避免未审内容被别的教师搜到；
- 驳回必须写原因；通过时可选覆盖权限档（默认按语料）；
- 通过动作由审核人（管理员）执行，写审计并进入 DeepTutor 索引队列；
- 投稿数量与正文长度沿用入库上限，防止把投稿表当网盘。
"""

from __future__ import annotations

import uuid

from app.api.deps import Principal
from app.core.clock import now_iso
from app.core.config import Settings
from app.core.db import Database
from app.core.errors import BadRequest, Conflict, Forbidden, NotFound
from app.domain import audit
from app.domain.knowledge import indexer, service

CORPORA = ("public", "school")
STATUSES = ("pending", "approved", "rejected")


def submit(
    db: Database,
    principal: Principal,
    *,
    corpus: str,
    title: str,
    body: str,
    source: str = "",
) -> dict:
    if corpus not in CORPORA:
        raise BadRequest("只能投稿到公共库或校本库", code="bad_corpus")
    clean_title = (title or "").strip()
    clean_body = (body or "").strip()
    if not clean_title:
        raise BadRequest("缺少标题", code="missing_title")
    if not clean_body:
        raise BadRequest("内容为空", code="empty_body")
    if len(clean_body) > service.MAX_BODY_CHARS:
        raise BadRequest("内容过大", code="too_large")

    submission_id = uuid.uuid4().hex
    stamp = now_iso()
    db.execute(
        """INSERT INTO kb_submissions
               (id, teacher_id, corpus, title, body, source, status, created_at)
           VALUES (?, ?, ?, ?, ?, ?, 'pending', ?)""",
        (submission_id, principal.teacher_id, corpus, clean_title, clean_body, (source or "").strip(), stamp),
    )
    audit.record(
        db,
        school_id=principal.school_id,
        teacher_id=principal.teacher_id,
        action="kb.submission_created",
        subject=submission_id,
        detail={"corpus": corpus, "chars": len(clean_body)},
    )
    return get(db, submission_id)


def get(db: Database, submission_id: str) -> dict:
    row = db.query_one(
        """SELECT s.*, t.name AS teacher_name, t.account AS teacher_account
             FROM kb_submissions s JOIN teachers t ON t.id = s.teacher_id
            WHERE s.id = ?""",
        (submission_id,),
    )
    if row is None:
        raise NotFound("投稿")
    return _view(row)


def list_mine(db: Database, principal: Principal) -> list[dict]:
    rows = db.query(
        """SELECT s.*, t.name AS teacher_name, t.account AS teacher_account
             FROM kb_submissions s JOIN teachers t ON t.id = s.teacher_id
            WHERE s.teacher_id = ? ORDER BY s.created_at DESC LIMIT 100""",
        (principal.teacher_id,),
    )
    return [_view(row) for row in rows]


def list_pending(db: Database, status: str = "pending") -> list[dict]:
    if status and status not in STATUSES:
        raise BadRequest("状态只能是 pending/approved/rejected", code="bad_status")
    sql = """SELECT s.*, t.name AS teacher_name, t.account AS teacher_account
               FROM kb_submissions s JOIN teachers t ON t.id = s.teacher_id"""
    params: list[object] = []
    if status:
        sql += " WHERE s.status = ?"
        params.append(status)
    sql += " ORDER BY s.created_at DESC LIMIT 200"
    return [_view(row) for row in db.query(sql, params)]


def approve(
    db: Database,
    settings: Settings,
    reviewer: Principal,
    submission_id: str,
    *,
    note: str = "",
    permission: str = "",
) -> dict:
    row = _require_pending(db, submission_id)
    document = service.create_document(
        db,
        _embedder_for(db, settings),
        reviewer,
        corpus=str(row["corpus"]),
        title=str(row["title"]),
        body=str(row["body"]),
        source=str(row["source"]) or f"教师投稿：{row['teacher_account']}",
        permission=permission,
    )
    indexer.enqueue(db, settings, document_id=document["id"], op="upsert")
    db.execute(
        "UPDATE kb_submissions SET status = 'approved', reviewer_id = ?, review_note = ?, document_id = ?, reviewed_at = ? WHERE id = ?",
        (reviewer.teacher_id, (note or "")[:500], document["id"], now_iso(), submission_id),
    )
    audit.record(
        db,
        school_id=reviewer.school_id,
        teacher_id=reviewer.teacher_id,
        action="kb.submission_approved",
        subject=submission_id,
        detail={"document_id": document["id"], "corpus": row["corpus"]},
    )
    return get(db, submission_id)


def reject(db: Database, reviewer: Principal, submission_id: str, *, note: str) -> dict:
    row = _require_pending(db, submission_id)
    reason = (note or "").strip()
    if not reason:
        raise BadRequest("驳回必须写明原因", code="missing_reason")
    db.execute(
        "UPDATE kb_submissions SET status = 'rejected', reviewer_id = ?, review_note = ?, reviewed_at = ? WHERE id = ?",
        (reviewer.teacher_id, reason[:500], now_iso(), submission_id),
    )
    audit.record(
        db,
        school_id=reviewer.school_id,
        teacher_id=reviewer.teacher_id,
        action="kb.submission_rejected",
        subject=submission_id,
        detail={"reason": reason[:200]},
    )
    return get(db, submission_id)


def _require_pending(db: Database, submission_id: str) -> dict:
    row = db.query_one(
        "SELECT s.*, t.account AS teacher_account FROM kb_submissions s JOIN teachers t ON t.id = s.teacher_id WHERE s.id = ?",
        (submission_id,),
    )
    if row is None:
        raise NotFound("投稿")
    if str(row["status"]) != "pending":
        raise Conflict("这条投稿已经处理过了", code="already_reviewed")
    return row


def _embedder_for(db: Database, settings: Settings):
    """审核入库要重新分块与向量化；这里用中心构造的同一个 embedder。"""
    from app.domain.knowledge.embedding import build_embedder

    return build_embedder(url=settings.embedding_url, dim=settings.embedding_dim, timeout=settings.embedding_timeout)


def _view(row: dict) -> dict:
    return {
        "id": str(row["id"]),
        "teacher_id": str(row["teacher_id"]),
        "teacher_name": str(row["teacher_name"]),
        "teacher_account": str(row["teacher_account"]),
        "corpus": str(row["corpus"]),
        "title": str(row["title"]),
        "body": str(row["body"]),
        "source": str(row["source"]),
        "status": str(row["status"]),
        "review_note": str(row["review_note"]),
        "document_id": row["document_id"],
        "created_at": str(row["created_at"]),
        "reviewed_at": row["reviewed_at"],
    }


__all__ = [
    "STATUSES",
    "approve",
    "get",
    "list_mine",
    "list_pending",
    "reject",
    "submit",
]
