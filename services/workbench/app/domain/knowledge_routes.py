"""个人知识库、合并检索与确认中心的 HTTP 适配层。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.api.deps import get_db, get_settings
from app.core.config import Settings
from app.core.db import Database
from app.core.errors import AppError, BadRequest
import json

import base64
import binascii
from pathlib import Path as FilePath

from app.domain import confirm, documents, knowledge, meetings, state
from app.domain.teaching import document_import, homework as homework_service
from app.domain.center import Center
from app.domain.state_routes import center_docs

router = APIRouter(prefix="/api", tags=["knowledge"])

# 图片只允许来自本机资料目录：越界路径一律 400，不做"先读再说"。
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp")


class DocIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1)


class ImportFileIn(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    data: str = Field(min_length=1, max_length=30_000_000)
    target: str = Field(default="own", max_length=16)


class ConfirmationIn(BaseModel):
    kind: str = Field(default="generic", max_length=60)
    title: str = Field(min_length=1, max_length=200)
    risk: str = Field(default="medium", max_length=10)
    summary: str = Field(default="", max_length=1000)
    payload: dict = Field(default_factory=dict)


class DecisionIn(BaseModel):
    note: str = Field(default="", max_length=500)
    acknowledge_risk: bool = False


class BatchIn(BaseModel):
    ids: list[str] = Field(default_factory=list, max_length=100)
    note: str = Field(default="", max_length=500)


@router.get("/knowledge")
def list_knowledge(db: Database = Depends(get_db)) -> dict:
    return {"own": knowledge.list_docs(db), "shared": center_docs(db)}


@router.post("/knowledge/import-file")
def import_knowledge_file(
    payload: ImportFileIn,
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    try:
        raw = base64.b64decode(payload.data or "", validate=False)
    except (ValueError, binascii.Error) as exc:
        raise BadRequest("文件内容不是有效的 base64", code="bad_base64") from exc
    name = FilePath(payload.filename or "未命名资料").name or "未命名资料"
    local_error: BadRequest | None = None

    if payload.target == "own":
        store_dir = knowledge.personal_dir(settings.workspace_root, settings.documents_dir)
        target_path = store_dir / name
        target_path.write_bytes(raw)
        token = state.session(db, settings)["token"]
        indexed = request.app.state.center.post_file(
            "/api/kb/personal/ingest", token, filename=name, data=raw, timeout=120,
        )
        if indexed.ok and isinstance(indexed.data, dict) and not indexed.data.get("deduped"):
            document_id = str(indexed.data.get("document_id") or "")
            file_hash = str(indexed.data.get("file_hash") or "")
            if document_id and file_hash:
                db.execute(
                    """INSERT INTO personal_index_map (document_id, file_hash, local_path, indexed_at)
                       VALUES (?, ?, ?, datetime('now'))
                       ON CONFLICT(document_id) DO UPDATE SET file_hash = excluded.file_hash, local_path = excluded.local_path, indexed_at = datetime('now')""",
                    (document_id, file_hash, str(target_path)),
                )
            return {
                "filename": name,
                "title": str(indexed.data.get("title") or FilePath(name).stem or name),
                "body": str(indexed.data.get("text") or ""),
                "chars": len(str(indexed.data.get("text") or "")),
                "saved_path": str(target_path),
                "index_document_id": document_id,
                "index_file_hash": file_hash,
                "index_chunks": int(indexed.data.get("chunks") or 0),
                "index_deduped": False,
            }
        # 中心不可用、旧中心不识别 personal、或同文件已索引时，回退本机解析取正文。
        try:
            result = document_import.import_file(payload.filename, payload.data)
        except BadRequest as exc:
            local_error = exc
            result = {
                "filename": name,
                "title": FilePath(name).stem[:200] or name,
                "body": "",
                "chars": 0,
            }
        result["saved_path"] = str(target_path)
        if indexed.ok and isinstance(indexed.data, dict):
            document_id = str(indexed.data.get("document_id") or "")
            file_hash = str(indexed.data.get("file_hash") or "")
            if document_id and file_hash:
                db.execute(
                    """INSERT INTO personal_index_map (document_id, file_hash, local_path, indexed_at)
                       VALUES (?, ?, ?, datetime('now'))
                       ON CONFLICT(document_id) DO UPDATE SET file_hash = excluded.file_hash, local_path = excluded.local_path, indexed_at = datetime('now')""",
                    (document_id, file_hash, str(target_path)),
                )
            result["index_document_id"] = document_id
            result["index_file_hash"] = file_hash
            result["index_chunks"] = int(indexed.data.get("chunks") or 0)
            result["index_deduped"] = bool(indexed.data.get("deduped"))
        elif local_error is not None:
            raise local_error
        else:
            result["index_error"] = indexed.error or "中心索引不可用"
        return result

    return document_import.import_file(payload.filename, payload.data)

@router.post("/knowledge")
def create_knowledge(
    payload: DocIn,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    store_dir = knowledge.personal_dir(settings.workspace_root, settings.documents_dir)
    return knowledge.create_doc(db, title=payload.title, body=payload.body, store_dir=store_dir)


@router.get("/knowledge/path")
def knowledge_path(settings: Settings = Depends(get_settings)) -> dict:
    return {"path": str(knowledge.personal_dir(settings.workspace_root, settings.documents_dir))}


@router.get("/knowledge/files")
def knowledge_files(settings: Settings = Depends(get_settings)) -> dict:
    return {"items": knowledge.list_personal_files(settings.workspace_root, documents_dir=settings.documents_dir)}


@router.get("/knowledge/files/content")
def knowledge_file_content(path: str = Query(min_length=1, max_length=1000), settings: Settings = Depends(get_settings)) -> FileResponse:
    root = knowledge.personal_dir(settings.workspace_root, settings.documents_dir).resolve()
    try:
        target = documents.resolve_under(root, path)
    except ValueError as exc:
        raise BadRequest("文件不在个人库内", code="outside_personal_dir") from exc
    if not target.is_file():
        raise BadRequest("文件不存在", code="file_missing")
    return FileResponse(target)


@router.get("/textbook/points")
def textbook_points(
    subject: str = Query(default="", max_length=32),
    grade: str = Query(default="", max_length=32),
    unit: str = Query(default="", max_length=120),
    request: Request = None,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    token = state.session(db, settings)["token"]
    result = request.app.state.center.get(
        "/api/kb/textbook/points",
        token,
        params={"subject": subject, "grade": grade, "unit": unit},
    )
    if not result.ok or result.data is None:
        raise AppError(502, "center_unavailable", result.error or "校内中心不可用")
    return result.data


@router.get("/knowledge/search")
def search_knowledge(
    q: str = Query(min_length=1, max_length=200),
    limit: int = Query(default=8, ge=1, le=30),
    purpose: str = Query(default="browse", max_length=16),
    module: str = Query(default="", max_length=32),
    corpus: str = Query(default="", max_length=16),
    request: Request = None,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    center: Center = request.app.state.center
    token = state.session(db, settings)["token"]
    return knowledge.search(db, center, token, q, limit=limit, purpose=purpose, module=module, corpus=corpus)


@router.get("/knowledge/{doc_id}")
def read_knowledge(doc_id: str, db: Database = Depends(get_db)) -> dict:
    return knowledge.get_doc(db, doc_id)


@router.delete("/knowledge/{doc_id}")
def delete_knowledge(doc_id: str, db: Database = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict:
    store_dir = knowledge.personal_dir(settings.workspace_root, settings.documents_dir)
    return knowledge.delete_doc(db, doc_id, store_dir=store_dir)


@router.get("/confirmations")
def list_confirmations(
    status: str = Query(default="pending", max_length=20),
    limit: int = Query(default=100, ge=1, le=500),
    db: Database = Depends(get_db),
) -> dict:
    return {"items": confirm.list_items(db, status=status, limit=limit)}


@router.post("/confirmations")
def create_confirmation(payload: ConfirmationIn, db: Database = Depends(get_db)) -> dict:
    return confirm.create(
        db,
        kind=payload.kind,
        title=payload.title,
        risk=payload.risk,
        summary=payload.summary,
        payload=payload.payload,
    )


@router.post("/confirmations/batch-confirm")
def batch_confirm(payload: BatchIn, db: Database = Depends(get_db)) -> dict:
    return confirm.batch_decide(db, payload.ids, note=payload.note)


@router.post("/confirmations/{confirmation_id}/confirm")
def approve(
    confirmation_id: str,
    payload: DecisionIn,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return confirm.decide(
        db,
        confirmation_id,
        approved=True,
        note=payload.note,
        acknowledge_risk=payload.acknowledge_risk,
        undo_window_seconds=settings.undo_window_seconds,
    )


@router.post("/confirmations/{confirmation_id}/reject")
def reject(confirmation_id: str, payload: DecisionIn, db: Database = Depends(get_db)) -> dict:
    return confirm.decide(db, confirmation_id, approved=False, note=payload.note)


@router.post("/confirmations/{confirmation_id}/undo")
def undo(confirmation_id: str, db: Database = Depends(get_db)) -> dict:
    return confirm.undo(db, confirmation_id)

# ---------------------------------------------------------------------------
# 临时授权：模型只能申请，教师一键批准（批准动作由教师在页面上完成）
# ---------------------------------------------------------------------------


class AccessRequestBody(BaseModel):
    document_ids: list[str] = Field(min_length=1, max_length=20)
    reason: str = Field(min_length=4, max_length=300)
    ttl_hours: int = Field(default=8, ge=1, le=24)


class AccessRejectBody(BaseModel):
    note: str = Field(min_length=1, max_length=200)


@router.post("/kb/access-requests")
def create_access_request(
    payload: AccessRequestBody,
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    token = state.session(db, settings)["token"]
    result = request.app.state.center.post("/api/kb/access-requests", token, json=payload.model_dump())
    if not result.ok or result.data is None:
        raise AppError(502, "center_unavailable", result.error or "校内中心不可用")
    return result.data


@router.get("/kb/access-requests/mine")
def my_access_requests(
    status: str = Query(default="", max_length=16),
    request: Request = None,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    token = state.session(db, settings)["token"]
    result = request.app.state.center.get(
        "/api/kb/access-requests/mine", token, params={"status": status}
    )
    if not result.ok or result.data is None:
        raise AppError(502, "center_unavailable", result.error or "校内中心不可用")
    return result.data


@router.post("/kb/access-requests/{request_id}/approve")
def approve_access_request(
    request_id: str,
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    token = state.session(db, settings)["token"]
    result = request.app.state.center.post(f"/api/kb/access-requests/{request_id}/approve", token, json={})
    if not result.ok or result.data is None:
        raise AppError(502, "center_unavailable", result.error or "校内中心不可用")
    return result.data


@router.post("/kb/access-requests/{request_id}/reject")
def reject_access_request(
    request_id: str,
    payload: AccessRejectBody,
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    token = state.session(db, settings)["token"]
    result = request.app.state.center.post(f"/api/kb/access-requests/{request_id}/reject", token, json=payload.model_dump())
    if not result.ok or result.data is None:
        raise AppError(502, "center_unavailable", result.error or "校内中心不可用")
    return result.data


# ---------------------------------------------------------------------------
# 模块写回与班级学情摘要
# ---------------------------------------------------------------------------


class PublishBody(BaseModel):
    source: str = Field(pattern="^(homework|meeting)$")
    id: str = Field(min_length=1, max_length=64)


@router.get("/kb/zones/class/summary")
def class_summary(
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    token = state.session(db, settings)["token"]
    result = request.app.state.center.get("/api/kb/zones/class/summary", token)
    if not result.ok or result.data is None:
        raise AppError(502, "center_unavailable", result.error or "校内中心不可用")
    return result.data


@router.post("/kb/publish")
def publish_to_school(
    payload: PublishBody,
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    if payload.source == "homework":
        assignment = homework_service.get_assignment(db, payload.id)
        review = assignment.get("review") or {}
        title = "作业讲评共享：" + str(assignment.get("title", "")).strip()
        body = "\n".join(
            [
                "作业：" + str(assignment.get("title", "")),
                "样本：" + str(review.get("sample_label", "")),
                "",
                "共性错因与讲法：",
                json.dumps(review.get("steps", []), ensure_ascii=False, indent=2),
                "",
                "变式练习：",
                json.dumps(review.get("practice", []), ensure_ascii=False, indent=2),
            ]
        )
    else:
        meeting = meetings.get_meeting(db, payload.id)
        title = "会议纪要共享：" + str(meeting.get("title", "")).strip()
        actions = meeting.get("actions") or []
        body = "\n".join(
            [
                "会议时间：" + str(meeting.get("held_at", "")),
                "摘要：" + str(meeting.get("summary", "")),
                "",
                "纪要：",
                str(meeting.get("minutes", "")),
                "",
                "待办：",
                *["- " + str(item.get("text", "")) + "（" + str(item.get("owner", "")) + "）" for item in actions],
            ]
        )
    token = state.session(db, settings)["token"]
    result = request.app.state.center.post(
        "/api/kb/submissions",
        token,
        json={"corpus": "school", "title": title[:200], "body": body, "source": "教师共享"},
    )
    if not result.ok or result.data is None:
        raise AppError(502, "center_unavailable", result.error or "校内中心不可用")
    return result.data


class CasePublishBody(BaseModel):
    card_id: str = Field(min_length=1, max_length=64)
    case_text: str = Field(min_length=20, max_length=20000)
    checks: dict = Field(default_factory=dict)


@router.post("/kb/publish-case")
def publish_case(
    payload: CasePublishBody,
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """审定案例：教师确认去标识与事实准确后，才提交校本库审核。"""
    required = ("deidentified", "accurate", "boundary")
    if not all(bool(payload.checks.get(key)) for key in required):
        raise AppError(400, "case_not_confirmed", "请先确认已去标识、事实准确、写明适用边界")
    card = db.query_one("SELECT * FROM class_edu_cards WHERE id = ?", (payload.card_id,))
    if card is None:
        raise AppError(404, "card_missing", "跟进卡不存在")
    title = "审定案例：" + str(card["observe"])[:80]
    body = "\n".join(
        [
            "（审定案例：已去标识，仅作相似情境参考）",
            "",
            payload.case_text.strip(),
            "",
            "适用边界：见上文教师说明；不适用于涉及欺凌、持续冲突或需要专业介入的情形。",
        ]
    )
    token = state.session(db, settings)["token"]
    result = request.app.state.center.post(
        "/api/kb/submissions",
        token,
        json={"corpus": "school", "title": title[:200], "body": body, "source": "教师审定案例"},
    )
    if not result.ok or result.data is None:
        raise AppError(502, "center_unavailable", result.error or "校内中心不可用")
    return result.data


@router.post("/kb/publish-meetings")
def publish_meetings(
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """把本机历史会议纪要批量提交校本库审核（跳过空纪要）。"""
    token = state.session(db, settings)["token"]
    submitted = skipped = failed = 0
    for item in meetings.list_meetings(db, limit=100):
        # 列表只带摘要字段（没有纪要正文），要提交纪得回读完整记录。
        meeting = meetings.get_meeting(db, item["id"])
        minutes = str(meeting.get("minutes") or "").strip()
        if not minutes:
            skipped += 1
            continue
        title = "会议纪要共享：" + str(meeting.get("title", "")).strip()
        body = "\n".join(
            [
                "会议时间：" + str(meeting.get("held_at", "")),
                "摘要：" + str(meeting.get("summary", "")),
                "",
                "纪要：",
                minutes,
            ]
        )
        result = request.app.state.center.post(
            "/api/kb/submissions",
            token,
            json={"corpus": "school", "title": title[:200], "body": body, "source": "历史会议共享"},
        )
        if result.ok:
            submitted += 1
        else:
            failed += 1
    return {"submitted": submitted, "skipped": skipped, "failed": failed}


class VisionBody(BaseModel):
    path: str = Field(min_length=1, max_length=1000)
    prompt: str = Field(default="", max_length=500)


def _resolve_image(settings: Settings, raw: str) -> FilePath:
    """图片只允许来自本机受管目录（教师工作区 / 资料目录 / 本机文件目录）：
    目录穿越、空路径、非图片扩展名一律 400。模型读不到这三个目录之外的任何文件。"""
    text = str(raw or "").strip()
    if not text:
        raise AppError(400, "image_path_missing", "缺少图片路径")
    for root in (settings.workspace_root, settings.documents_dir, settings.files_dir):
        if not root:
            continue
        try:
            path = documents.resolve_under(root, text)
        except ValueError:
            continue
        if path.suffix.lower() not in IMAGE_SUFFIXES:
            raise AppError(400, "unsupported_image", "只支持 png、jpg、jpeg、webp 图片")
        return path
    raise AppError(400, "outside_documents", "图片必须位于教师工作区、资料目录或本机文件目录内")


@router.post("/kb/vision")
def read_image(
    payload: VisionBody,
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """把本机图片交给校内 OCR，返回文字；图片不发往公网。"""
    path = _resolve_image(settings, payload.path)
    if not path.is_file():
        raise AppError(400, "image_missing", "找不到这张图片")
    data = path.read_bytes()
    if len(data) > 8 * 1024 * 1024:
        raise AppError(400, "image_too_large", "图片超过 8MB，请先压缩")
    token = state.session(db, settings)["token"]
    result = request.app.state.center.post(
        "/api/vision/ocr",
        token,
        json={"image_base64": base64.b64encode(data).decode("ascii"), "prompt": payload.prompt},
        timeout=90,
    )
    if not result.ok or result.data is None:
        raise AppError(502, "vision_unavailable", result.error or "图像理解服务不可用")
    return result.data


@router.get("/kb/vision-jobs")
def vision_jobs(
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    token = state.session(db, settings)["token"]
    result = request.app.state.center.get("/api/kb/vision-jobs", token)
    if not result.ok or result.data is None:
        raise AppError(502, "center_unavailable", result.error or "校内中心不可用")
    return result.data


@router.post("/kb/vision-jobs/{job_id}/approve")
def vision_job_approve(
    job_id: str,
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    token = state.session(db, settings)["token"]
    result = request.app.state.center.post(f"/api/kb/vision-jobs/{job_id}/approve", token, json={})
    if not result.ok or result.data is None:
        raise AppError(502, "center_unavailable", result.error or "校内中心不可用")
    return result.data


@router.post("/kb/vision-jobs/{job_id}/reject")
def vision_job_reject(
    job_id: str,
    payload: AccessRejectBody,
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    token = state.session(db, settings)["token"]
    result = request.app.state.center.post(f"/api/kb/vision-jobs/{job_id}/reject", token, json=payload.model_dump())
    if not result.ok or result.data is None:
        raise AppError(502, "center_unavailable", result.error or "校内中心不可用")
    return result.data


@router.get("/kb/documents/{doc_id}/read")
def read_center_document(
    doc_id: str,
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    token = state.session(db, settings)["token"]
    result = request.app.state.center.get(f"/api/kb/documents/{doc_id}/read", token)
    if not result.ok or result.data is None:
        raise AppError(404, "document_unavailable", result.error or "资料不可读")
    return result.data
