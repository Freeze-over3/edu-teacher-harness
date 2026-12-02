"""知识库路由：教师检索，管理员入库与重建索引。

检索是教师端最热的接口，因此它只读、幂等，并且不返回整篇正文（只返回块与出处）；
正文只在管理员接口里出现。
"""

from __future__ import annotations

from datetime import date, timedelta
from urllib.parse import unquote

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from app.api.deps import Principal, current_principal, get_db, get_settings, require_admin
from app.core.config import Settings
from app.core.db import Database
from app.domain import audit
from app.domain.knowledge import grants as grant_service
from app.domain import ingest_vision, kb_engine, vision_jobs
from app.domain import personal_ingest
from app.domain.knowledge import access_requests, indexer, service

router = APIRouter(prefix="/api/kb", tags=["knowledge"])


class DocumentIn(BaseModel):
    corpus: str = Field(default="school", max_length=16)
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1)
    source: str = Field(default="", max_length=200)
    permission: str = Field(default="", max_length=16)
    license: str = Field(default="", max_length=16)
    access_level: str = Field(default="", max_length=16)
    status: str = Field(default="active", max_length=16)
    content_type: str = Field(default="material", max_length=32)
    scene: str = Field(default="", max_length=32)
    owner_teacher_id: str = Field(default="", max_length=64)
    review_status: str = Field(default="approved", max_length=16)
    effective_from: str = Field(default="", max_length=10)
    effective_to: str = Field(default="", max_length=10)
    expires_at: str = Field(default="", max_length=10)


class DocumentPatch(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    body: str | None = None
    corpus: str | None = Field(default=None, max_length=16)
    source: str | None = Field(default=None, max_length=200)
    permission: str | None = Field(default=None, max_length=16)


class RetrieveIn(BaseModel):
    query: str = Field(min_length=1, max_length=200)
    corpora: list[str] = Field(default_factory=list)
    limit: int = Field(default=0, ge=0, le=30)
    purpose: str = Field(default="", max_length=16)
    module: str = Field(default="", max_length=32)
    scope: str = Field(default="", max_length=16)


def _embedder(request: Request):
    return request.app.state.embedder


@router.post("/retrieve")
def retrieve(
    payload: RetrieveIn,
    request: Request,
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    if payload.scope == "personal":
        items = personal_ingest.search(
            db, request.app.state.embedder,
            teacher_id=principal.teacher_id, query=payload.query, limit=payload.limit or 8,
        )
        audit.record(
            db, school_id=principal.school_id, teacher_id=principal.teacher_id,
            action="kb.personal.retrieve", subject="",
            detail={"query_chars": len(payload.query), "hits": len(items)},
        )
        return {"items": items, "embedder": request.app.state.embedder.name, "hits": len(items), "scope": "personal"}
    backend = request.app.state.knowledge_backend
    result = backend.retrieve(
        db=db,
        principal=principal,
        query=payload.query,
        corpora=payload.corpora or None,
        limit=payload.limit or None,
        purpose=payload.purpose,
        module=payload.module,
    )
    if backend.name != "builtin":
        # 内置后端在检索内部写审计；外部后端在这里补一条，保持"检索必留痕"。
        audit.record(
            db,
            school_id=principal.school_id,
            teacher_id=principal.teacher_id,
            action="kb.retrieve",
            subject="",
            detail={
                "backend": backend.name,
                "query_chars": len(payload.query),
                "hits": len(result.get("items", [])),
                "chunk_ids": [item["chunk_id"] for item in result.get("items", [])],
            },
        )
    return result


@router.post("/personal/ingest")
async def personal_ingest_file(
    request: Request,
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    data = await request.body()
    filename = unquote(request.headers.get("x-filename", ""))
    result = personal_ingest.ingest(
        db, request.app.state.embedder,
        school_id=principal.school_id, teacher_id=principal.teacher_id,
        filename=filename, data=data, settings=settings,
    )
    audit.record(
        db, school_id=principal.school_id, teacher_id=principal.teacher_id,
        action="kb.personal.ingest", subject=str(result.get("document_id", "")),
        detail={"filename": filename, "chunks": result.get("chunks", 0), "deduped": result.get("deduped", False)},
    )
    return result


@router.get("/personal/documents/{document_id}")
def personal_document(
    document_id: str,
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
) -> dict:
    row = db.query_one(
        "SELECT id, filename, title, file_hash, chunk_count, status, created_at, updated_at FROM personal_documents WHERE id = ? AND teacher_id = ? AND deleted_at IS NULL",
        (document_id, principal.teacher_id),
    )
    if row is None:
        raise AppError(404, "document_not_found", "个人库资料不存在")
    return {
        "document_id": str(row["id"]), "filename": str(row["filename"]), "title": str(row["title"]),
        "file_hash": str(row["file_hash"]), "chunks": int(row["chunk_count"]),
        "status": str(row["status"]), "created_at": str(row["created_at"]), "updated_at": str(row["updated_at"]),
    }


@router.delete("/personal/documents/{document_id}")
def personal_delete(
    document_id: str,
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
) -> dict:
    if not personal_ingest.delete(db, teacher_id=principal.teacher_id, document_id=document_id):
        raise AppError(404, "document_not_found", "个人库资料不存在")
    audit.record(db, school_id=principal.school_id, teacher_id=principal.teacher_id, action="kb.personal.delete", subject=document_id)
    return {"document_id": document_id, "deleted": True}


@router.get("/stats")
def stats(
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
) -> dict:
    return service.stats(db)


@router.get("/documents")
def list_documents(
    corpus: str | None = Query(default=None, max_length=16),
    limit: int = Query(default=100, ge=1, le=500),
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
) -> dict:
    """教师也能看到"学校库里有哪些资料"（只有标题与出处，没有正文）。"""
    return {"items": service.list_documents(db, corpus=corpus, limit=limit, principal=principal)}


@router.get("/documents/{doc_id}")
def get_document(
    doc_id: str,
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
) -> dict:
    return service.get_document(db, doc_id, with_body=True)


@router.post("/documents")
def create_document(
    payload: DocumentIn,
    request: Request,
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    expires_at = payload.expires_at
    if payload.status == "staging" and not expires_at:
        # 暂存默认带保留期，到期由 DailyPurge 清理；正式资料不自动过期。
        expires_at = (date.today() + timedelta(days=settings.staging_ttl_days)).isoformat()
    document = service.create_document(
        db,
        _embedder(request),
        principal,
        corpus=payload.corpus,
        title=payload.title,
        body=payload.body,
        source=payload.source,
        permission=payload.permission,
        license=payload.license,
        access_level=payload.access_level,
        status=payload.status,
        content_type=payload.content_type,
        scene=payload.scene,
        owner_teacher_id=payload.owner_teacher_id,
        review_status=payload.review_status,
        effective_from=payload.effective_from,
        effective_to=payload.effective_to,
        expires_at=expires_at,
    )
    indexer.enqueue(db, settings, document_id=document["id"], op="upsert")
    if kb_engine.enabled(settings):
        kb_engine.enqueue(db, document_id=document["id"])
    return document


@router.patch("/documents/{doc_id}")
def update_document(
    doc_id: str,
    payload: DocumentPatch,
    request: Request,
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    document = service.update_document(
        db,
        _embedder(request),
        principal,
        doc_id,
        title=payload.title,
        body=payload.body,
        corpus=payload.corpus,
        source=payload.source,
        permission=payload.permission,
    )
    indexer.enqueue(db, settings, document_id=doc_id, op="upsert")
    return document


@router.delete("/documents/{doc_id}")
def delete_document(
    doc_id: str,
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    result = service.delete_document(db, principal, doc_id)
    indexer.enqueue(db, settings, document_id=doc_id, op="delete")
    return result


@router.post("/reindex")
def reindex(
    request: Request,
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    result = service.reindex_all(db, _embedder(request))
    if indexer.enabled(settings):
        result = {**result, "enqueued": indexer.enqueue_all(db, settings)}
    return result


@router.get("/index-status")
def index_status(
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
) -> dict:
    return indexer.status(db)


class GrantIn(BaseModel):
    document_id: str = Field(min_length=1, max_length=64)
    teacher_id: str = Field(min_length=1, max_length=64)
    ttl_hours: int = Field(default=0, ge=0, le=24 * 365)


@router.get("/grants")
def list_grants(
    teacher_id: str = Query(default="", max_length=64),
    limit: int = Query(default=100, ge=1, le=500),
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
) -> dict:
    return {"items": grant_service.list_grants(db, teacher_id=teacher_id, limit=limit)}


@router.post("/grants")
def create_grant(
    payload: GrantIn,
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
) -> dict:
    grant = grant_service.create_grant(
        db,
        document_id=payload.document_id,
        teacher_id=payload.teacher_id,
        granted_by=principal.teacher_id,
        ttl_hours=payload.ttl_hours,
    )
    audit.record(
        db,
        school_id=principal.school_id,
        teacher_id=principal.teacher_id,
        action="kb.grant_created",
        subject=grant["id"],
        detail={"document_id": payload.document_id, "teacher_id": payload.teacher_id, "ttl_hours": payload.ttl_hours},
    )
    return grant


@router.delete("/grants/{grant_id}")
def delete_grant(
    grant_id: str,
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
) -> dict:
    result = grant_service.delete_grant(db, grant_id)
    audit.record(
        db,
        school_id=principal.school_id,
        teacher_id=principal.teacher_id,
        action="kb.grant_revoked",
        subject=grant_id,
    )
    return result


# ---------------------------------------------------------------------------
# 教材坐标系：只预置编码/单元/课题/页码/课标对应，不含教材正文
# ---------------------------------------------------------------------------


class TextbookPointIn(BaseModel):
    code: str = Field(min_length=3, max_length=64)
    subject: str = Field(min_length=1, max_length=32)
    grade: str = Field(min_length=1, max_length=32)
    unit: str = Field(default="", max_length=120)
    lesson: str = Field(default="", max_length=120)
    knowledge_point: str = Field(min_length=1, max_length=200)
    standard_ref: str = Field(default="", max_length=200)
    note: str = Field(default="", max_length=200)


@router.get("/textbook/points")
def list_textbook_points(
    subject: str = Query(default="", max_length=32),
    grade: str = Query(default="", max_length=32),
    unit: str = Query(default="", max_length=120),
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
) -> dict:
    sql = "SELECT code, subject, grade, unit, lesson, knowledge_point, standard_ref, note FROM textbook_points WHERE 1 = 1"
    params: list[object] = []
    for name, value in (("subject", subject), ("grade", grade), ("unit", unit)):
        if value:
            sql += f" AND {name} = ?"
            params.append(value)
    sql += " ORDER BY code"
    return {"items": [dict(row) for row in db.query(sql, params)]}


@router.post("/textbook/points")
def upsert_textbook_point(
    payload: TextbookPointIn,
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
) -> dict:
    import uuid

    from app.core.clock import now_iso

    existing = db.query_one("SELECT id FROM textbook_points WHERE code = ?", (payload.code,))
    values = (
        payload.subject,
        payload.grade,
        payload.unit,
        payload.lesson,
        payload.knowledge_point,
        payload.standard_ref,
        payload.note,
    )
    if existing:
        db.execute(
            """UPDATE textbook_points SET subject = ?, grade = ?, unit = ?, lesson = ?,
                   knowledge_point = ?, standard_ref = ?, note = ? WHERE id = ?""",
            (*values, str(existing["id"])),
        )
    else:
        db.execute(
            """INSERT INTO textbook_points (id, code, subject, grade, unit, lesson, knowledge_point, standard_ref, note, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (uuid.uuid4().hex, payload.code, *values, now_iso()),
        )
    audit.record(
        db,
        school_id=principal.school_id,
        teacher_id=principal.teacher_id,
        action="kb.textbook_point_saved",
        subject=payload.code,
        detail={"subject": payload.subject, "grade": payload.grade},
    )
    return next(
        dict(row)
        for row in db.query(
            "SELECT code, subject, grade, unit, lesson, knowledge_point, standard_ref, note FROM textbook_points WHERE code = ?",
            (payload.code,),
        )
    )

# ---------------------------------------------------------------------------
# 临时授权申请：模型发起，教师一键批准
# ---------------------------------------------------------------------------


class AccessRequestIn(BaseModel):
    document_ids: list[str] = Field(min_length=1, max_length=20)
    reason: str = Field(min_length=4, max_length=300)
    ttl_hours: int = Field(default=8, ge=1, le=24)


class RejectIn(BaseModel):
    note: str = Field(min_length=1, max_length=200)


@router.post("/access-requests")
def create_access_request(
    payload: AccessRequestIn,
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
) -> dict:
    return access_requests.request_access(
        db, principal, document_ids=payload.document_ids, reason=payload.reason, ttl_hours=payload.ttl_hours
    )


@router.get("/access-requests/mine")
def my_access_requests(
    status: str = Query(default="", max_length=16),
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
) -> dict:
    return access_requests.list_mine(db, principal, status=status)


@router.post("/access-requests/{request_id}/approve")
def approve_access_request(
    request_id: str,
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
) -> dict:
    return access_requests.approve(db, principal, request_id)


@router.post("/access-requests/{request_id}/reject")
def reject_access_request(
    request_id: str,
    payload: RejectIn,
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
) -> dict:
    return access_requests.reject(db, principal, request_id, note=payload.note)

@router.get("/zones/class/summary")
def class_summary(
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
) -> dict:
    """班级学情摘要：只返回聚合计数，不含标题与正文。"""
    rows = db.query(
        """SELECT scene, content_type, COUNT(*) AS documents, MAX(updated_at) AS latest
             FROM kb_documents
            WHERE zone = 'class' AND deleted_at IS NULL AND status = 'active'
            GROUP BY scene, content_type ORDER BY documents DESC"""
    )
    items = [
        {"scene": str(row["scene"]), "content_type": str(row["content_type"]), "documents": int(row["documents"]), "latest": str(row["latest"])}
        for row in rows
    ]
    return {"total": sum(item["documents"] for item in items), "items": items, "note": "仅聚合计数，不含标题与正文"}


@router.post("/uploads")
def upload_document(
    payload: DocumentIn,
    request: Request,
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """原始材料上传：一律先落暂存区，带默认保留期，确认后才转正式。"""
    expires_at = payload.expires_at or (date.today() + timedelta(days=settings.staging_ttl_days)).isoformat()
    document = service.create_document(
        db,
        _embedder(request),
        principal,
        corpus=payload.corpus,
        title=payload.title,
        body=payload.body,
        source=payload.source,
        permission=payload.permission,
        license=payload.license,
        access_level=payload.access_level,
        status="staging",
        content_type=payload.content_type,
        scene=payload.scene,
        owner_teacher_id=payload.owner_teacher_id,
        review_status="pending",
        effective_from=payload.effective_from,
        effective_to=payload.effective_to,
        expires_at=expires_at,
    )
    indexer.enqueue(db, settings, document_id=document["id"], op="upsert")
    if kb_engine.enabled(settings):
        kb_engine.enqueue(db, document_id=document["id"])
    return document


class VisionIngestIn(BaseModel):
    filename: str = Field(min_length=3, max_length=200)
    file_base64: str = Field(min_length=16, max_length=40_000_000)
    zone: str = Field(default="public", max_length=16)
    license: str = Field(default="open", max_length=16)
    approved: bool = False
    save: bool = False
    title: str = Field(default="", max_length=200)


@router.post("/ingest/vision")
def vision_ingest(
    payload: VisionIngestIn,
    request: Request,
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """图片/扫描件入库前预处理；敏感区必须显式批准。"""
    import base64

    try:
        data = base64.b64decode(payload.file_base64, validate=True)
    except Exception as exc:
        raise BadRequest("文件不是合法 base64", code="bad_base64") from exc
    result = ingest_vision.prepare(
        settings,
        data=data,
        filename=payload.filename,
        zone=payload.zone,
        license_scope=payload.license,
        approved=payload.approved,
    )
    if payload.save and result["status"] == "skipped":
        job = vision_jobs.create(
            db, settings, principal,
            data=data, filename=payload.filename, zone=payload.zone,
            license_scope=payload.license, title=payload.title or payload.filename,
        )
        return {"status": "pending_approval", "job_id": job["id"], "images": result["images"], "note": result["note"]}
    if payload.save and result["status"] in ("processed", "empty"):
        expires_at = (date.today() + timedelta(days=settings.staging_ttl_days)).isoformat()
        document = service.create_document(
            db,
            _embedder(request),
            principal,
            corpus=payload.zone,
            title=(payload.title or payload.filename)[:200],
            body=result["text"] or "（图片未识别出文字，仅登记原文件）",
            source="文件导入：" + payload.filename,
            license=payload.license,
            status="staging",
            content_type="material",
            review_status="pending",
            expires_at=expires_at,
        )
        result["document_id"] = document["id"]
        if kb_engine.enabled(settings):
            kb_engine.enqueue(db, document_id=document["id"])
    return result


@router.get("/vision-jobs")
def vision_job_list(
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
) -> dict:
    return vision_jobs.pending(db)


@router.post("/vision-jobs/{job_id}/approve")
def vision_job_approve(
    job_id: str,
    request: Request,
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return vision_jobs.approve(db, settings, principal, job_id, embedder=_embedder(request))


@router.post("/vision-jobs/{job_id}/reject")
def vision_job_reject(
    job_id: str,
    payload: RejectIn,
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
) -> dict:
    return vision_jobs.reject(db, principal, job_id, note=payload.note)


@router.post("/documents/{doc_id}/promote")
def promote_document(
    doc_id: str,
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    document = service.promote_document(db, principal, doc_id)
    if kb_engine.enabled(settings):
        kb_engine.enqueue(db, document_id=doc_id)
    return document


@router.get("/documents/{doc_id}/read")
def read_document(
    doc_id: str,
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
) -> dict:
    return service.read_document(db, principal, doc_id)
