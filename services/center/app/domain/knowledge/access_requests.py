"""临时授权申请：模型只能发起，教师一键批准，服务端签发短期 grant。

约束：
- 只允许受控/班级资料（公共与校本本来就能读，不需要临时授权）；
- 单个申请最多 20 篇、有效期最长 24 小时、理由必填；
- 申请本身不产生任何读取权限，批准时按申请单逐篇写 kb_grants；
- 班级资料与教材授权可由申请者本人一键批准；受控库（zone=controlled）资料
  是校内敏感内容，必须由学校管理员审批，否则"申请→自批"会架空受控库的门禁；
- 授权主体始终是申请者本人，批准人（可能是管理员）只记录在 decided_by / granted_by。
"""

from __future__ import annotations

import json
import uuid
from datetime import timedelta

from app.api.deps import Principal
from app.core.clock import now, now_iso, to_iso
from app.core.db import Database
from app.core.errors import AppError, BadRequest, Conflict, NotFound
from app.domain import audit
from app.domain.knowledge import grants

MAX_DOCS = 20
MAX_TTL = 24
STATUSES = ("pending", "approved", "rejected", "cancelled")


def _load(db: Database, request_id: str) -> dict:
    row = db.query_one("SELECT * FROM kb_access_requests WHERE id = ?", (request_id,))
    if row is None:
        raise NotFound("授权申请")
    return dict(row)


def request_access(
    db: Database,
    principal: Principal,
    *,
    document_ids: list[str],
    reason: str,
    ttl_hours: int = 8,
) -> dict:
    clean_reason = (reason or "").strip()
    if len(clean_reason) < 4:
        raise BadRequest("请说明申请用途（至少 4 个字）", code="missing_reason")
    ids = list(dict.fromkeys(str(item).strip() for item in document_ids if str(item).strip()))
    if not ids:
        raise BadRequest("请指出需要哪几篇资料", code="missing_documents")
    if len(ids) > MAX_DOCS:
        raise BadRequest(f"单次最多申请 {MAX_DOCS} 篇", code="too_many_documents")
    ttl = max(1, min(int(ttl_hours or 8), MAX_TTL))
    rows = db.query(
        f"SELECT id, zone, corpus, access_level, license FROM kb_documents WHERE id IN ({', '.join('?' for _ in ids)}) AND deleted_at IS NULL",
        ids,
    )
    found = {str(row["id"]): row for row in rows}
    missing = [doc_id for doc_id in ids if doc_id not in found]
    if missing:
        raise NotFound("资料")
    for row in found.values():
        zone_name = str(row["zone"] or row["corpus"])
        if zone_name in ("controlled", "class"):
            continue
        if str(row["license"]) == "textbook":
            continue
        raise BadRequest("公开与校本资料无需授权", code="not_restricted")
    request_id = uuid.uuid4().hex
    db.execute(
        """INSERT INTO kb_access_requests
               (id, teacher_id, school_id, zone, document_ids, reason, status, ttl_hours, created_at)
           VALUES (?, ?, ?, ?, ?, ?, 'pending', ?, ?)""",
        (
            request_id,
            principal.teacher_id,
            principal.school_id,
            str(next(iter(found.values()))["zone"] or ""),
            json.dumps(ids),
            clean_reason,
            ttl,
            now_iso(),
        ),
    )
    audit.record(
        db,
        school_id=principal.school_id,
        teacher_id=principal.teacher_id,
        action="kb.access_requested",
        subject=request_id,
        detail={"documents": ids, "ttl_hours": ttl, "reason": clean_reason[:120]},
    )
    return _view(_load(db, request_id))


def list_mine(db: Database, principal: Principal, *, status: str = "") -> dict:
    sql = "SELECT * FROM kb_access_requests WHERE teacher_id = ?"
    params: list[object] = [principal.teacher_id]
    if status in STATUSES:
        sql += " AND status = ?"
        params.append(status)
    sql += " ORDER BY created_at DESC LIMIT 50"
    return {"items": [_view(dict(row)) for row in db.query(sql, params)]}


def approve(db: Database, principal: Principal, request_id: str) -> dict:
    row = _load(db, request_id)
    if row["status"] != "pending":
        raise Conflict("申请已处理", code="already_decided")
    is_owner = str(row["teacher_id"]) == principal.teacher_id
    # 申请者本人可批准自己的班级资料/教材授权；管理员可批准任何人，包括受控库。
    if not is_owner and not principal.is_admin:
        raise NotFound("授权申请")
    ids = [str(item) for item in json.loads(row["document_ids"])]
    # 受控库（zone=controlled）资料必须管理员审批；班级资料（zone=class）可本人批准。
    # 注意 corpus 是权限映射后的存储值，class 与 controlled 都存成 controlled，须按 zone 区分。
    requires_admin = False
    for doc_id in ids:
        doc_row = db.query_one("SELECT zone, corpus FROM kb_documents WHERE id = ?", (doc_id,))
        if doc_row is not None and str(doc_row["zone"] or doc_row["corpus"]) == "controlled":
            requires_admin = True
            break
    if requires_admin and not principal.is_admin:
        raise AppError(403, "admin_approval_required", "受控库资料需由学校管理员审批")
    requester_id = str(row["teacher_id"])
    expires_at = to_iso(now() + timedelta(hours=int(row["ttl_hours"])))
    granted = []
    for doc_id in ids:
        doc_row = db.query_one("SELECT corpus, license FROM kb_documents WHERE id = ?", (doc_id,))
        if doc_row is not None and str(doc_row["license"]) == "textbook":
            granted.append(doc_id)
            continue
        try:
            grants.create_grant(
                db,
                document_id=doc_id,
                teacher_id=requester_id,
                granted_by=principal.teacher_id if principal.is_admin else f"self:{principal.teacher_id}",
                ttl_hours=int(row["ttl_hours"]),
            )
            granted.append(doc_id)
        except Conflict:
            granted.append(doc_id)
    db.execute(
        "UPDATE kb_access_requests SET status = 'approved', decided_at = ?, decided_by = ?, expires_at = ? WHERE id = ?",
        (now_iso(), principal.teacher_id, expires_at, request_id),
    )
    audit.record(
        db,
        school_id=principal.school_id,
        teacher_id=principal.teacher_id,
        action="kb.access_approved",
        subject=request_id,
        detail={"documents": granted, "expires_at": expires_at, "requester_id": requester_id},
    )
    return _view(_load(db, request_id))


def reject(db: Database, principal: Principal, request_id: str, *, note: str = "") -> dict:
    row = _load(db, request_id)
    if str(row["teacher_id"]) != principal.teacher_id:
        raise NotFound("授权申请")
    if row["status"] != "pending":
        raise Conflict("申请已处理", code="already_decided")
    clean_note = (note or "").strip()
    if not clean_note:
        raise BadRequest("驳回请写一句原因", code="missing_note")
    db.execute(
        "UPDATE kb_access_requests SET status = 'rejected', decided_at = ?, decided_by = ?, decision_note = ? WHERE id = ?",
        (now_iso(), principal.teacher_id, clean_note, request_id),
    )
    audit.record(
        db,
        school_id=principal.school_id,
        teacher_id=principal.teacher_id,
        action="kb.access_rejected",
        subject=request_id,
        detail={"note": clean_note[:120]},
    )
    return _view(_load(db, request_id))


def _view(row: dict) -> dict:
    return {
        "id": str(row["id"]),
        "zone": str(row["zone"]),
        "document_ids": json.loads(row["document_ids"]),
        "reason": str(row["reason"]),
        "status": str(row["status"]),
        "ttl_hours": int(row["ttl_hours"]),
        "created_at": str(row["created_at"]),
        "decided_at": str(row["decided_at"] or ""),
        "expires_at": str(row["expires_at"] or ""),
        "decision_note": str(row["decision_note"] or ""),
    }


__all__ = ["approve", "list_mine", "reject", "request_access"]
