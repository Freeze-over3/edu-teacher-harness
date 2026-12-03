"""课程包的 HTTP 适配层。

下载路径与云端时代保持一致（``/files/{file_id}`` 直接返回文件），
前端与工具的调用方式不用改；变化只是背后读的是本机文件目录。
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import threading
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, Field

from app.api.deps import get_db, get_settings
from app.core.config import Settings
from app.core.db import Database
from app.core.errors import BadRequest, Conflict
from app.domain.lesson_prep import files, preview, preview_pdf, service, spec

_PREWARMED: set[str] = set()


def _warm_preview(settings: Settings, filename: str, body: bytes) -> None:
    key = hashlib.sha256(body).hexdigest()
    if key in _PREWARMED:
        return
    _PREWARMED.add(key)

    def run() -> None:
        try:
            preview_pdf.render_pdf(settings, filename=filename, body=body)
        except Exception:
            pass

    threading.Thread(target=run, name="lesson-preview-warm", daemon=True).start()


router = APIRouter(prefix="/api/lesson-plans", tags=["lesson-prep"])


class PackageIn(BaseModel):
    document: dict
    title: str | None = Field(default=None, max_length=200)
    idempotency_key: str = Field(default="", max_length=128)


class VersionIn(BaseModel):
    document: dict
    note: str = Field(default="", max_length=500)
    idempotency_key: str = Field(default="", max_length=128)


class ConfirmIn(BaseModel):
    checks: dict
    note: str = Field(default="", max_length=500)


class FileIn(BaseModel):
    path: str = Field(default="", max_length=1000)
    filename: str = Field(default="", max_length=200)
    content_base64: str = Field(default="")


class NotesIn(BaseModel):
    text: str = Field(default="", max_length=4000)


@router.get("/spec")
def read_spec() -> dict:
    return spec.spec_payload()


@router.post("")
def save_package(
    payload: PackageIn,
    db: Database = Depends(get_db),
) -> dict:
    """新建课程包；同一标题在两分钟内的重复提交合并为版本，避免生成两次出现两个空包。"""
    title = (payload.title or "").strip()
    if title:
        recent = db.query_one(
            """SELECT id FROM lesson_plans
                WHERE title = ? AND datetime(created_at) >= datetime('now', '-2 minutes')
                ORDER BY created_at DESC LIMIT 1""",
            (title,),
        )
        if recent is not None:
            plan_id = str(recent["id"])
            files = db.scalar("SELECT COUNT(*) FROM lesson_files WHERE plan_id = ?", (plan_id,))
            if not files:
                return service.add_version(db, plan_id=plan_id, payload=payload.document, note="重复提交合并")
    return service.save(db, payload=payload.document, title=payload.title, idempotency_key=payload.idempotency_key)


@router.get("")
def list_packages(
    limit: int = Query(default=50, ge=1, le=200),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    items = service.list_plans(db, limit=limit)
    for item in items:
        item["files"] = files.available_count(db, settings.files_dir, settings.workspace_root, plan_id=item["id"])
    return {"items": items}


@router.get("/{plan_id}")
def get_package(
    plan_id: str,
    version: int | None = Query(default=None, ge=1),
    db: Database = Depends(get_db),
) -> dict:
    return service.get_plan(db, plan_id, version=version)


@router.post("/{plan_id}/versions")
def add_version(
    plan_id: str,
    payload: VersionIn,
    db: Database = Depends(get_db),
) -> dict:
    return service.add_version(db, plan_id=plan_id, payload=payload.document, note=payload.note, idempotency_key=payload.idempotency_key)


@router.post("/{plan_id}/confirm")
def confirm_package(
    plan_id: str,
    payload: ConfirmIn,
    db: Database = Depends(get_db),
) -> dict:
    return service.confirm(db, plan_id, checks=payload.checks, note=payload.note)


@router.get("/{plan_id}/readiness")
def read_readiness(plan_id: str, db: Database = Depends(get_db)) -> dict:
    """回检：成品是否齐全、结构缺什么、警示项几条。确认前页面据此决定按钮状态。"""
    return service.readiness(db, plan_id)


@router.get("/{plan_id}/files")
def list_files(
    plan_id: str,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    items = files.list_files(db, plan_id)
    for item in items[:2]:
        try:
            record, body = files.read_file(db, settings.files_dir, plan_id=plan_id, file_id=item["id"])
            _warm_preview(settings, record["filename"], body)
        except Exception:
            pass
    return {"items": items}


@router.post("/{plan_id}/files")
def attach_file(
    plan_id: str,
    payload: FileIn,
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    if payload.path:
        result = files.attach_path(
            db,
            settings.files_dir,
            settings.workspace_root,
            plan_id=plan_id,
            path=payload.path,
            documents_root=settings.documents_dir,
        )
    else:
        if not payload.filename or not payload.content_base64:
            raise BadRequest("需要 path，或 filename 与 content_base64", code="missing_file")
        try:
            content = base64.b64decode(payload.content_base64, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise BadRequest("文件内容不是合法的 base64", code="bad_base64") from exc
        result = files.attach_bytes(
            db,
            settings.files_dir,
            plan_id=plan_id,
            filename=payload.filename,
            content=content,
        )
    try:
        record, body = files.read_file(db, settings.files_dir, plan_id=plan_id, file_id=result["id"])
        _warm_preview(settings, record["filename"], body)
    except Exception:
        pass
    return result


@router.patch("/{plan_id}/files/{file_id}/confirm")
def confirm_file(
    plan_id: str,
    file_id: str,
    db: Database = Depends(get_db),
) -> dict:
    return files.confirm_file(db, plan_id=plan_id, file_id=file_id)


@router.get("/{plan_id}/files/{file_id}", response_class=Response)
def download_file(
    plan_id: str,
    file_id: str,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    record, body = files.read_file(db, settings.files_dir, plan_id=plan_id, file_id=file_id)
    if not record.get("confirmed_at"):
        raise Conflict("文件确认后才能下载", code="file_not_confirmed")
    name = record["filename"]
    suffix = name[name.rfind(".") :] if "." in name else ""
    fallback = "lesson-file" + suffix
    return Response(
        content=body,
        media_type=record["media_type"],
        headers={
            "Content-Disposition": f"attachment; filename=\"{fallback}\"; filename*=UTF-8''{quote(name)}",
            "Cache-Control": "private, max-age=86400",
        },
    )


@router.delete("/{plan_id}/files/{file_id}")
def delete_file(
    plan_id: str,
    file_id: str,
    db: Database = Depends(get_db),
) -> dict:
    return files.delete_file(db, plan_id=plan_id, file_id=file_id)


@router.get("/{plan_id}/files/{file_id}/preview")
def preview_file(
    plan_id: str,
    file_id: str,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    record, body = files.read_file(db, settings.files_dir, plan_id=plan_id, file_id=file_id)
    return preview.extract(record["filename"], body)


@router.post("/{plan_id}/files/{file_id}/editable")
def editable_file(
    plan_id: str,
    file_id: str,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return files.editable_copy(
        db, settings.files_dir, settings.workspace_root, plan_id=plan_id, file_id=file_id
    )


@router.get("/{plan_id}/files/{file_id}/edit")
def read_file_edit(
    plan_id: str,
    file_id: str,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return files.edit_payload(db, settings.files_dir, plan_id=plan_id, file_id=file_id)


@router.put("/{plan_id}/files/{file_id}/edit")
def write_file_edit(
    plan_id: str,
    file_id: str,
    payload: dict,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return files.save_edits(
        db,
        settings.files_dir,
        settings.workspace_root,
        plan_id=plan_id,
        file_id=file_id,
        edits=payload,
    )


@router.post("/{plan_id}/files/{file_id}/slides")
def add_file_slide(
    plan_id: str,
    file_id: str,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return files.add_slide(
        db, settings.files_dir, settings.workspace_root, plan_id=plan_id, file_id=file_id
    )


@router.delete("/{plan_id}/files/{file_id}/slides/{number}")
def delete_file_slide(
    plan_id: str,
    file_id: str,
    number: int,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return files.delete_slide(
        db,
        settings.files_dir,
        settings.workspace_root,
        plan_id=plan_id,
        file_id=file_id,
        number=number,
    )


@router.put("/{plan_id}/files/{file_id}/slides/{number}/notes")
def write_file_notes(
    plan_id: str,
    file_id: str,
    number: int,
    payload: NotesIn,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return files.save_notes(
        db,
        settings.files_dir,
        settings.workspace_root,
        plan_id=plan_id,
        file_id=file_id,
        number=number,
        text=payload.text,
    )


@router.post("/{plan_id}/files/{file_id}/reveal")
def reveal_file(
    plan_id: str,
    file_id: str,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return files.reveal_file(
        db, settings.files_dir, settings.workspace_root, plan_id=plan_id, file_id=file_id
    )


@router.get("/{plan_id}/files/{file_id}/path")
def read_file_path(
    plan_id: str,
    file_id: str,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return files.file_path(
        db, settings.files_dir, settings.workspace_root, plan_id=plan_id, file_id=file_id
    )


@router.post("/{plan_id}/files/{file_id}/open")
def open_file(
    plan_id: str,
    file_id: str,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return files.open_file(
        db, settings.files_dir, settings.workspace_root, plan_id=plan_id, file_id=file_id
    )


@router.get("/{plan_id}/files/{file_id}/pages")
def preview_pages(
    plan_id: str,
    file_id: str,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    record, body = files.read_file(db, settings.files_dir, plan_id=plan_id, file_id=file_id)
    return {"count": preview_pdf.page_count(settings, filename=record["filename"], body=body)}


@router.get("/{plan_id}/files/{file_id}/pages/{page_no}")
def preview_page_image(
    plan_id: str,
    file_id: str,
    page_no: int,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    record, body = files.read_file(db, settings.files_dir, plan_id=plan_id, file_id=file_id)
    payload = preview_pdf.render_page(settings, filename=record["filename"], body=body, page_no=page_no)
    return Response(content=payload, media_type="image/png", headers={"Cache-Control": "private, max-age=86400"})
