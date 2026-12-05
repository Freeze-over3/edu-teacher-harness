"""备课共创 HTTP 接口：看板状态、逐节循环、体检与文档生成。"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Body, Depends
from fastapi.responses import FileResponse

from app.api.deps import get_db, get_settings
from app.core.config import Settings
from app.core.db import Database
from app.core.errors import BadRequest, NotFound
from app.domain.teaching import lesson_cocreate

router = APIRouter(prefix="/api", tags=["lesson-cocreate"])


def _expected(payload: dict) -> int | None:
    value = payload.get("expected_revision")
    return int(value) if value is not None else None


@router.get("/lesson-cocreate")
def list_lesson_cocreate(db: Database = Depends(get_db)) -> dict:
    return {"items": lesson_cocreate.list_lessons(db)}


@router.post("/lesson-cocreate")
def create_lesson_cocreate(payload: dict = Body(default_factory=dict), db: Database = Depends(get_db)) -> dict:
    return lesson_cocreate.create_lesson(db, payload or {})


@router.get("/lesson-cocreate/{lesson_id}")
def get_lesson_cocreate(lesson_id: str, db: Database = Depends(get_db)) -> dict:
    return lesson_cocreate.load_lesson(db, lesson_id)


@router.patch("/lesson-cocreate/{lesson_id}/presets")
def patch_preset(lesson_id: str, payload: dict = Body(default_factory=dict), db: Database = Depends(get_db)) -> dict:
    return lesson_cocreate.update_preset(db, lesson_id, str(payload.get("key") or ""), str(payload.get("value") or ""), _expected(payload))


@router.post("/lesson-cocreate/{lesson_id}/answers")
def answer_question(lesson_id: str, payload: dict = Body(default_factory=dict), db: Database = Depends(get_db)) -> dict:
    return lesson_cocreate.answer_question(db, lesson_id, str(payload.get("question_id") or ""), str(payload.get("answer") or ""), _expected(payload))


@router.post("/lesson-cocreate/{lesson_id}/sections/{section_id}/draft")
def draft_section(lesson_id: str, section_id: int, payload: dict = Body(default_factory=dict), db: Database = Depends(get_db)) -> dict:
    return lesson_cocreate.generate_draft(db, lesson_id, section_id, _expected(payload))


@router.post("/lesson-cocreate/{lesson_id}/sections/{section_id}/feedback")
def feedback_section(lesson_id: str, section_id: int, payload: dict = Body(default_factory=dict), db: Database = Depends(get_db)) -> dict:
    result = lesson_cocreate.analyze_feedback(db, lesson_id, section_id, str(payload.get("text") or ""), str(payload.get("action") or "revise"), _expected(payload))
    return {**result["lesson"], "analysis": result["analysis"]}


@router.post("/lesson-cocreate/{lesson_id}/sections/{section_id}/confirm")
def confirm_section(lesson_id: str, section_id: int, payload: dict = Body(default_factory=dict), db: Database = Depends(get_db)) -> dict:
    return lesson_cocreate.confirm_section(db, lesson_id, section_id, str(payload.get("rationale") or ""), _expected(payload))


@router.post("/lesson-cocreate/{lesson_id}/sections/{section_id}/skip")
def skip_section(lesson_id: str, section_id: int, payload: dict = Body(default_factory=dict), db: Database = Depends(get_db)) -> dict:
    return lesson_cocreate.skip_section(db, lesson_id, section_id, str(payload.get("reason") or ""), _expected(payload))


@router.post("/lesson-cocreate/{lesson_id}/advance")
def advance_section(lesson_id: str, payload: dict = Body(default_factory=dict), db: Database = Depends(get_db)) -> dict:
    return lesson_cocreate.advance_section(db, lesson_id, _expected(payload))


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
    override = bool(payload.get("override"))
    state, path = lesson_cocreate.generate_docx(db, settings.documents_dir, lesson_id, override, str(payload.get("override_reason") or ""))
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
    return FileResponse(path, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document", filename=path.name)


@router.post("/lesson-cocreate/{lesson_id}/archive")
def archive_lesson(lesson_id: str, payload: dict = Body(default_factory=dict), db: Database = Depends(get_db)) -> dict:
    return lesson_cocreate.archive_lesson(db, lesson_id, _expected(payload))
