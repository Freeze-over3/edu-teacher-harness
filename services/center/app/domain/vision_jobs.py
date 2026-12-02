"""图片视觉处理审批：敏感图片先申请，教师批准后才调用多模态模型。"""

from __future__ import annotations

import uuid
from pathlib import Path

from app.api.deps import Principal
from app.core.clock import now_iso
from app.core.config import Settings
from app.core.db import Database
from app.core.errors import BadRequest, Conflict, NotFound
from app.domain import ingest_vision, kb_engine
from app.domain.knowledge import service as knowledge_service


def create(db: Database, settings: Settings, principal: Principal, *, data: bytes, filename: str, zone: str, license_scope: str, title: str) -> dict:
    job_id = uuid.uuid4().hex
    suffix = Path(filename).suffix.lower() or ".bin"
    target = Path(settings.data_dir) / "vision-inbox" / f"{job_id}{suffix}"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    db.execute(
        """INSERT INTO kb_vision_jobs
               (id, title, filename, stored_path, zone, license, requested_by, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (job_id, (title or filename)[:200], filename, str(target), zone, license_scope, principal.teacher_id, now_iso()),
    )
    return get(db, job_id)


def get(db: Database, job_id: str) -> dict:
    row = db.query_one("SELECT * FROM kb_vision_jobs WHERE id = ?", (job_id,))
    if row is None:
        raise NotFound("图片处理申请")
    return _view(dict(row))


def pending(db: Database) -> dict:
    rows = db.query("SELECT * FROM kb_vision_jobs WHERE status = 'pending' ORDER BY created_at DESC LIMIT 50")
    return {"items": [_view(dict(row)) for row in rows]}


def approve(db: Database, settings: Settings, principal: Principal, job_id: str, *, embedder) -> dict:
    row = db.query_one("SELECT * FROM kb_vision_jobs WHERE id = ?", (job_id,))
    if row is None:
        raise NotFound("图片处理申请")
    if row["status"] != "pending":
        raise Conflict("申请已处理", code="already_decided")
    data = Path(row["stored_path"]).read_bytes()
    result = ingest_vision.prepare(
        settings,
        data=data,
        filename=row["filename"],
        zone=row["zone"],
        license_scope=row["license"],
        approved=True,
    )
    if result["status"] not in ("processed", "empty"):
        raise BadRequest(result["note"] or "图片处理失败", code="vision_failed")
    document = knowledge_service.create_document(
        db,
        embedder,
        principal,
        corpus=row["zone"],
        title=row["title"],
        body=result["text"] or "（图片未识别出文字，仅登记原文件）",
        source="文件导入：" + row["filename"],
        license=row["license"],
        status="staging",
        content_type="material",
        review_status="pending",
    )
    if kb_engine.enabled(settings):
        kb_engine.enqueue(db, document_id=document["id"])
    db.execute(
        "UPDATE kb_vision_jobs SET status = 'processed', decided_by = ?, decided_at = ?, document_id = ? WHERE id = ?",
        (principal.teacher_id, now_iso(), document["id"], job_id),
    )
    Path(row["stored_path"]).unlink(missing_ok=True)
    return get(db, job_id)


def reject(db: Database, principal: Principal, job_id: str, *, note: str = "") -> dict:
    row = db.query_one("SELECT * FROM kb_vision_jobs WHERE id = ?", (job_id,))
    if row is None:
        raise NotFound("图片处理申请")
    if row["status"] != "pending":
        raise Conflict("申请已处理", code="already_decided")
    db.execute(
        "UPDATE kb_vision_jobs SET status = 'rejected', decided_by = ?, decided_at = ?, error = ? WHERE id = ?",
        (principal.teacher_id, now_iso(), (note or "")[:200], job_id),
    )
    Path(row["stored_path"]).unlink(missing_ok=True)
    return get(db, job_id)


def _view(row: dict) -> dict:
    return {
        "id": str(row["id"]),
        "title": str(row["title"]),
        "filename": str(row["filename"]),
        "zone": str(row["zone"]),
        "license": str(row["license"]),
        "status": str(row["status"]),
        "decided_by": str(row["decided_by"]),
        "created_at": str(row["created_at"]),
        "document_id": str(row["document_id"]),
    }


__all__ = ["approve", "create", "get", "pending", "reject"]
