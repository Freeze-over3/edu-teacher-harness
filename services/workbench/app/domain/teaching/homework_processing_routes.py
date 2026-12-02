"""作业异步批改、续传和教师复核文档。"""
import base64

from fastapi import APIRouter, Depends, Request, Response

from app.api.deps import get_db, get_settings
from app.core.config import Settings
from app.core.db import Database
from app.domain.teaching import homework_import, homework_reports, homework_uploads, homework_school, homework_set
from app.domain.teaching.routes import _review_scope, _homework_roles, _homework_profile

router = APIRouter(prefix="/homework")


@router.get("/profile")
def homework_profile(db: Database=Depends(get_db), settings: Settings=Depends(get_settings)):
    return _homework_profile(db, settings)


@router.get("/school-report")
def school_report(request:Request,db:Database=Depends(get_db),settings:Settings=Depends(get_settings)):
    return homework_school.call(request,db,settings)


@router.post("/school-report/sync")
def sync_school_report(request:Request,db:Database=Depends(get_db),settings:Settings=Depends(get_settings)):
    return homework_school.sync(request,db,settings,homework_set.desk_scope(_homework_roles(db,settings)))


@router.post("/school-report/lead")
def grant_homework_report(request:Request,payload:dict,db:Database=Depends(get_db),settings:Settings=Depends(get_settings)):
    return homework_school.call(request,db,settings,"/lead",payload)


@router.post("/uploads")
def start_upload(payload: dict, db: Database = Depends(get_db), settings: Settings = Depends(get_settings)):
    return homework_uploads.start(db, settings, payload)


@router.put("/uploads/{uid}/chunks/{part}")
def chunk(uid: str, part: int, payload: dict, db: Database = Depends(get_db), settings: Settings = Depends(get_settings)):
    return homework_uploads.put(db, settings, uid, part, payload.get("content_base64"))


@router.post("/uploads/{uid}/import-table")
def import_upload(uid: str, db: Database = Depends(get_db), settings: Settings = Depends(get_settings)):
    name, content = homework_uploads.read_upload(db, settings, uid)
    return homework_import.parse_table(name, base64.b64encode(content).decode("ascii"))


@router.get("/sets/{set_id}/grade-job")
def grade_status(set_id: str, request: Request, db: Database = Depends(get_db), settings: Settings = Depends(get_settings)):
    _review_scope(db, settings, set_id)
    return request.app.state.homework_jobs.status(set_id)


@router.post("/sets/{set_id}/grade-job")
def grade_async(set_id: str, request: Request, db: Database = Depends(get_db), settings: Settings = Depends(get_settings)):
    _review_scope(db, settings, set_id)
    return request.app.state.homework_jobs.start(set_id)


@router.get("/sets/{set_id}/students/{student_id}/history")
def student_history(set_id: str, student_id: str, db: Database = Depends(get_db), settings: Settings = Depends(get_settings)):
    _review_scope(db, settings, set_id)
    return homework_reports.student_report(db, set_id, student_id)


@router.get("/sets/{set_id}/class-patterns")
def class_patterns(set_id: str, db: Database = Depends(get_db), settings: Settings = Depends(get_settings)):
    _review_scope(db, settings, set_id)
    return homework_reports.class_patterns(db,set_id)


@router.get("/sets/{set_id}/submissions/{sid}/grade-document")
def grade_document(set_id: str, sid: str, db: Database = Depends(get_db), settings: Settings = Depends(get_settings)):
    _review_scope(db, settings, set_id)
    data = homework_reports.grade_document(db, set_id, sid)
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": "attachment; filename=homework-grade.docx"})
