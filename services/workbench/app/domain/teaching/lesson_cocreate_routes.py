"""备课共创 HTTP 接口：看板状态、逐节循环、体检与文档生成。"""

from __future__ import annotations

import base64
import os
import subprocess
from dataclasses import replace
from pathlib import Path

from fastapi import APIRouter, Body, Depends
from fastapi.responses import FileResponse, Response

from app.api.deps import get_db, get_settings
from app.core.config import Settings
from app.core.db import Database
from app.core.errors import BadRequest, NotFound
from app.domain.lesson_prep import preview_pdf
from app.domain import state as app_state
from app.domain.teaching import lesson_cocreate

router = APIRouter(prefix="/api", tags=["lesson-cocreate"])


def _expected(payload: dict) -> int | None:
    value = payload.get("expected_revision")
    return int(value) if value is not None else None


def _payload_section(payload: dict) -> int | None:
    value = payload.get("section_id")
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


@router.get("/lesson-cocreate")
def list_lesson_cocreate(db: Database = Depends(get_db)) -> dict:
    return {"items": lesson_cocreate.list_lessons(db)}


@router.post("/lesson-cocreate")
def create_lesson_cocreate(payload: dict = Body(default_factory=dict), db: Database = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict:
    return lesson_cocreate.create_lesson(db, payload or {}, settings)


@router.get("/lesson-cocreate/stats")
def lesson_stats(db: Database = Depends(get_db)) -> dict:
    return lesson_cocreate.lesson_stats(db)


@router.get("/lesson-cocreate/monthly")
def monthly_review(db: Database = Depends(get_db)) -> dict:
    return lesson_cocreate.monthly_review(db)


@router.get("/lesson-cocreate/style")
def lesson_style(db: Database = Depends(get_db)) -> dict:
    items = []
    for row in lesson_cocreate.list_lessons(db, 50):
        if row.get("status") != "archived":
            continue
        state = lesson_cocreate.load_lesson(db, row["id"])
        items.append({"id": row["id"], "topic": row["topic"], "archive": state.get("archive")})
    return {"items": items}


@router.get("/lesson-cocreate/templates/{template_id}/structure")
def template_structure(template_id: str, db: Database = Depends(get_db)) -> dict:
    return lesson_cocreate.template_structure(db, template_id)


@router.patch("/lesson-cocreate/templates/{template_id}")
def update_template_mapping(template_id: str, payload: dict = Body(default_factory=dict), db: Database = Depends(get_db)) -> dict:
    return lesson_cocreate.update_template_mapping(db, template_id, payload.get("mapping") or {})


@router.get("/lesson-cocreate/archived-options")
def archived_options(db: Database = Depends(get_db)) -> dict:
    return {"items": lesson_cocreate.archived_options(db)}


@router.get("/lesson-cocreate/options")
def lesson_options(subject: str = "语文", grade: str = "") -> dict:
    stage = lesson_cocreate._lesson_stage({}, grade)
    return {
        "lesson_types": lesson_cocreate.lesson_types_for_subject(subject),
        "course_types": list(lesson_cocreate._course_type_options(stage)),
        "stage": stage,
        "lesson_skill": lesson_cocreate._lesson_skill_name(stage=stage),
    }


@router.get("/lesson-cocreate/settings")
def get_settings_profile(db: Database = Depends(get_db)) -> dict:
    return lesson_cocreate.get_lesson_settings(db)


@router.patch("/lesson-cocreate/settings")
def save_settings_profile(payload: dict = Body(default_factory=dict), db: Database = Depends(get_db)) -> dict:
    return lesson_cocreate.save_lesson_settings(db, payload or {})


@router.get("/lesson-cocreate/templates")
def list_templates(db: Database = Depends(get_db)) -> dict:
    return {"items": lesson_cocreate.list_templates(db)}


@router.post("/lesson-cocreate/templates")
def upload_template(payload: dict = Body(default_factory=dict), db: Database = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict:
    try:
        data = base64.b64decode(str(payload.get("content_base64") or ""), validate=True)
    except (ValueError, TypeError):
        raise BadRequest("模板内容不是合法 base64", code="bad_template") from None
    return lesson_cocreate.save_template(db, settings.documents_dir, str(payload.get("filename") or "template.docx"), data)


@router.get("/lesson-cocreate/{lesson_id}")
def get_lesson_cocreate(lesson_id: str, db: Database = Depends(get_db)) -> dict:
    return lesson_cocreate.load_lesson(db, lesson_id)


@router.patch("/lesson-cocreate/{lesson_id}/presets")
def patch_preset(lesson_id: str, payload: dict = Body(default_factory=dict), db: Database = Depends(get_db)) -> dict:
    return lesson_cocreate.update_preset(db, lesson_id, str(payload.get("key") or ""), str(payload.get("value") or ""), _expected(payload))


@router.post("/lesson-cocreate/{lesson_id}/answers")
def answer_question(lesson_id: str, payload: dict = Body(default_factory=dict), db: Database = Depends(get_db)) -> dict:
    return lesson_cocreate.answer_question(db, lesson_id, str(payload.get("question_id") or ""), str(payload.get("answer") or ""), _expected(payload), _payload_section(payload))


@router.post("/lesson-cocreate/{lesson_id}/sections/{section_id}/draft")
def draft_section(lesson_id: str, section_id: int, payload: dict = Body(default_factory=dict), db: Database = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict:
    # 模型网关要用「会话里的 token」，不是环境变量里的空值：与作业等模块取法一致
    session = app_state.session(db, settings)
    if session.get("token"):
        settings = replace(settings, token=session["token"])
    return lesson_cocreate.generate_draft(db, lesson_id, section_id, _expected(payload), settings, bool(payload.get("use_ai")))


@router.patch("/lesson-cocreate/{lesson_id}/sections/{section_id}/draft")
def edit_draft(lesson_id: str, section_id: int, payload: dict = Body(default_factory=dict), db: Database = Depends(get_db)) -> dict:
    return lesson_cocreate.edit_draft(db, lesson_id, section_id, payload.get("blocks") or [], _expected(payload))


@router.post("/lesson-cocreate/{lesson_id}/sections/{section_id}/draft/polish")
def polish_draft_block(lesson_id: str, section_id: int, payload: dict = Body(default_factory=dict), db: Database = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict:
    # 模型网关要用「会话里的 token」，不是环境变量里的空值：与作业等模块取法一致
    session = app_state.session(db, settings)
    if session.get("token"):
        settings = replace(settings, token=session["token"])
    result = lesson_cocreate.save_and_polish_block(db, lesson_id, section_id, str(payload.get("block_id") or ""), str(payload.get("text") or ""), _expected(payload), settings)
    return {**result["lesson"], "polish": result["polish"]}


@router.post("/lesson-cocreate/{lesson_id}/sections/{section_id}/feedback")
def feedback_section(lesson_id: str, section_id: int, payload: dict = Body(default_factory=dict), db: Database = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict:
    # 模型网关要用「会话里的 token」，不是环境变量里的空值：与作业等模块取法一致
    session = app_state.session(db, settings)
    if session.get("token"):
        settings = replace(settings, token=session["token"])
    result = lesson_cocreate.analyze_feedback(db, lesson_id, section_id, str(payload.get("text") or ""), str(payload.get("action") or "revise"), _expected(payload), settings, bool(payload.get("use_ai")))
    return {**result["lesson"], "analysis": result["analysis"]}


@router.post("/lesson-cocreate/{lesson_id}/sections/{section_id}/confirm")
def confirm_section(lesson_id: str, section_id: int, payload: dict = Body(default_factory=dict), db: Database = Depends(get_db)) -> dict:
    return lesson_cocreate.confirm_section(db, lesson_id, section_id, str(payload.get("rationale") or ""), _expected(payload))


@router.post("/lesson-cocreate/{lesson_id}/sections/{section_id}/skip")
def skip_section(lesson_id: str, section_id: int, payload: dict = Body(default_factory=dict), db: Database = Depends(get_db)) -> dict:
    return lesson_cocreate.skip_section(db, lesson_id, section_id, str(payload.get("reason") or ""), _expected(payload))


@router.patch("/lesson-cocreate/{lesson_id}/sections/{sid}/edit")
def edit_section(lesson_id: str, sid: int, payload: dict = Body(default_factory=dict), db: Database = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict:
    return lesson_cocreate.edit_section(db, lesson_id, sid, str(payload.get("name") or ""), str(payload.get("purpose") or ""), _expected(payload), settings)


@router.delete("/lesson-cocreate/{lesson_id}/sections/{sid}")
def delete_section(lesson_id: str, sid: int, db: Database = Depends(get_db)) -> dict:
    return lesson_cocreate.delete_section(db, lesson_id, sid)


@router.patch("/lesson-cocreate/{lesson_id}/sections/order")
def reorder_sections(lesson_id: str, payload: dict = Body(default_factory=dict), db: Database = Depends(get_db)) -> dict:
    return lesson_cocreate.reorder_sections(db, lesson_id, payload.get("order") or [], _expected(payload))


@router.post("/lesson-cocreate/{lesson_id}/chat-actions")
def chat_action(lesson_id: str, payload: dict = Body(default_factory=dict), db: Database = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict:
    return lesson_cocreate.chat_action(db, lesson_id, str(payload.get("message_id") or ""), str(payload.get("action") or ""), str(payload.get("text") or ""), _expected(payload), settings)


@router.post("/lesson-cocreate/{lesson_id}/custom-sections")
def add_custom_section(lesson_id: str, payload: dict = Body(default_factory=dict), db: Database = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict:
    return lesson_cocreate.add_custom_section(db, lesson_id, str(payload.get("name") or ""), str(payload.get("purpose") or ""), _expected(payload), settings)


@router.patch("/lesson-cocreate/{lesson_id}/archive-scope")
def update_archive_scope(lesson_id: str, payload: dict = Body(default_factory=dict), db: Database = Depends(get_db)) -> dict:
    return lesson_cocreate.update_archive_scope(db, lesson_id, payload.get("elements") or [], _expected(payload))


@router.post("/lesson-cocreate/{lesson_id}/advance")
def advance_section(lesson_id: str, payload: dict = Body(default_factory=dict), db: Database = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict:
    raw_section = payload.get("section_id")
    section_id = int(raw_section) if str(raw_section or "").isdigit() else None
    return lesson_cocreate.advance_section(db, lesson_id, _expected(payload), section_id, settings)


@router.post("/lesson-cocreate/{lesson_id}/reflection/polish")
def polish_reflection(lesson_id: str, payload: dict = Body(default_factory=dict), db: Database = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict:
    return lesson_cocreate.polish_reflection(db, lesson_id, str(payload.get("text") or ""), settings)


@router.post("/lesson-cocreate/{lesson_id}/reflection")
def write_reflection(lesson_id: str, payload: dict = Body(default_factory=dict), db: Database = Depends(get_db)) -> dict:
    return lesson_cocreate.set_reflection(db, lesson_id, str(payload.get("text") or ""), _expected(payload))


@router.post("/lesson-cocreate/{lesson_id}/check")
def check_lesson(lesson_id: str, db: Database = Depends(get_db)) -> dict:
    state = lesson_cocreate.load_lesson(db, lesson_id)
    state["checks"] = lesson_cocreate.check_lesson(state)
    return state


@router.post("/lesson-cocreate/{lesson_id}/generate")
def generate_lesson(lesson_id: str, payload: dict = Body(default_factory=dict), db: Database = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict:
    # 模型网关要用「会话里的 token」，不是环境变量里的空值：与作业等模块取法一致
    session = app_state.session(db, settings)
    if session.get("token"):
        settings = replace(settings, token=session["token"])
    # 模型网关要用「会话里的 token」，不是环境变量里的空值：与作业等模块取法一致
    override = bool(payload.get("override"))
    current = lesson_cocreate.load_lesson(db, lesson_id)
    file_type = str((current.get("meta") or {}).get("file_type") or "教案")
    if file_type in ("幻灯片", "课件"):
        # 课件：后台静默出 .pptx，不起模型会话
        state, path = lesson_cocreate.generate_courseware(db, settings, settings.documents_dir, lesson_id)
    else:
        state, path = lesson_cocreate.generate_docx(db, settings.documents_dir, lesson_id, override, str(payload.get("override_reason") or ""), settings=settings)
    state["download_url"] = "/edu/api/lesson-cocreate/" + lesson_id + "/file"
    return state


@router.get("/lesson-cocreate/{lesson_id}/file")
def download_lesson_file(lesson_id: str, db: Database = Depends(get_db), settings: Settings = Depends(get_settings)) -> FileResponse:
    state = lesson_cocreate.load_lesson(db, lesson_id)
    output = state.get("output") or {}
    path = Path(str(output.get("path") or ""))
    if not path.is_absolute():
        path = Path(settings.documents_dir) / path
    if not path.exists() or not path.is_file():
        raise NotFound("还没有生成的教案文件", code="file_not_found")
    suffix = path.suffix.lower()
    if suffix == ".html":
        mime = "text/html; charset=utf-8"
    elif suffix == ".pptx":
        mime = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
    else:
        mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    return FileResponse(path, media_type=mime, filename=path.name)


@router.get("/lesson-cocreate/{lesson_id}/preview")
def preview_lesson_file(lesson_id: str, db: Database = Depends(get_db), settings: Settings = Depends(get_settings)) -> Response:
    """将已生成的教案转成 PDF 供侧边栏式预览，不暴露下载动作。"""
    state = lesson_cocreate.load_lesson(db, lesson_id)
    output = state.get("output") or {}
    path = Path(str(output.get("path") or ""))
    if not path.is_absolute():
        path = Path(settings.documents_dir) / path
    if not path.exists() or not path.is_file():
        raise NotFound("还没有生成的教案文件", code="file_not_found")
    if path.suffix.lower() not in (".docx", ".pptx"):
        raise BadRequest("当前文件类型不支持预览", code="unsupported_preview")
    stat = path.stat()
    key = "lesson:" + str(lesson_id) + ":" + str(stat.st_mtime_ns) + ":" + str(stat.st_size)
    try:
        payload = preview_pdf.render_pdf(settings, filename=path.name, body=path.read_bytes(), cache_key=key)
    except Exception as exc:
        raise BadRequest("预览生成失败：" + str(exc), code="preview_failed") from exc
    return Response(content=payload, media_type="application/pdf", headers={"Cache-Control": "private, max-age=3600"})


def _open_target(payload: dict) -> Path:
    path = str((payload or {}).get("path") or "").strip()
    if not path:
        raise BadRequest("缺少文件路径", code="path_required")
    target = Path(path)
    if not target.is_file():
        raise NotFound("文件不存在：" + target.name, code="file_missing")
    return target.resolve()


@router.post("/files/open-default")
def open_file_with_default_app(payload: dict = Body(...)) -> dict:
    """用系统默认应用（WPS/Word）打开本机文件，换机后不再依赖插件通道。"""
    target = _open_target(payload)
    try:
        if hasattr(os, "startfile"):
            os.startfile(str(target))  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", str(target)])
    except OSError as exc:
        raise BadRequest("无法打开文件：" + str(exc), code="open_failed") from exc
    return {"ok": True, "path": str(target)}


@router.post("/files/reveal")
def reveal_file_in_folder(payload: dict = Body(...)) -> dict:
    """在资源管理器里定位该文件。"""
    target = _open_target(payload)
    try:
        if os.name == "nt":
            subprocess.Popen(["explorer.exe", "/select," + str(target)])
        else:
            subprocess.Popen(["xdg-open", str(target.parent)])
    except OSError as exc:
        raise BadRequest("无法定位文件：" + str(exc), code="reveal_failed") from exc
    return {"ok": True, "path": str(target)}


@router.post("/lesson-cocreate/{lesson_id}/archive")
def archive_lesson(lesson_id: str, payload: dict = Body(default_factory=dict), db: Database = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict:
    return lesson_cocreate.archive_lesson(db, lesson_id, _expected(payload), str(payload.get("scope") or "all"), settings)


@router.delete("/lesson-cocreate/{lesson_id}")
def delete_lesson_cocreate(lesson_id: str, db: Database = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict:
    return lesson_cocreate.delete_lesson(db, lesson_id, Path(settings.documents_dir))
