"""作业异步批改、续传和教师复核文档。"""
import base64
import json

from fastapi import APIRouter, Depends, Request, Response

from app.api.deps import get_db, get_settings
from app.core.config import Settings
from app.core.db import Database
from app.core.errors import AppError, BadRequest
from app.domain import state
from app.domain.teaching.homework_generation import generate_questions
from app.domain.teaching.homework_estimates import estimate_minutes
from app.domain.teaching import homework_import, homework_reports, homework_uploads, homework_school, homework_set
from app.domain.teaching import homework_submission_detail as submission_detail
from app.domain.teaching.routes import _review_scope, _homework_roles, _homework_profile

router = APIRouter(prefix="/homework")

@router.get("/sets/{set_id}/roster")
def submission_roster(set_id: str, tab: str = "submitted", q: str = "", status: str = "", page: int = 1, page_size: int = 20,
                      unresolved: bool = False, db=Depends(get_db), settings=Depends(get_settings)):
    _review_scope(db, settings, set_id)
    return submission_detail.roster(db, set_id, tab, q, status, page, page_size, unresolved)


@router.get("/sets/{set_id}/submissions/{sid}/detail")
def submission_questions(set_id: str, sid: str, db=Depends(get_db), settings=Depends(get_settings)):
    _review_scope(db, settings, set_id)
    return submission_detail.detail(db, set_id, sid)


@router.get("/sets/{set_id}/submissions/{sid}/questions/{no}/images/{rid}")
def question_image(set_id: str, sid: str, no: int, rid: str, locate: bool=False, db=Depends(get_db), settings=Depends(get_settings)):
    _review_scope(db, settings, set_id)
    data, cropped = submission_detail.image(db, set_id, sid, no, rid, locate)
    return Response(data, media_type="image/png", headers={"Cache-Control":"no-store", "X-Homework-Image":"crop" if cropped else "page"})


@router.patch("/sets/{set_id}/submissions/{sid}/questions/{no}")
def edit_student_answer(set_id: str, sid: str, no: int, payload: dict, db=Depends(get_db), settings=Depends(get_settings)):
    _review_scope(db, settings, set_id)
    return submission_detail.edit(db, set_id, sid, no, payload)


@router.post("/sets/{set_id}/submissions/{sid}/return")
def return_student_answer(set_id: str, sid: str, payload: dict, db=Depends(get_db), settings=Depends(get_settings)):
    _review_scope(db, settings, set_id)
    return submission_detail.return_submission(db, set_id, sid, payload)


@router.post("/sets/{set_id}/roster/{student_id}/remind")
def remind_student(set_id: str, student_id: str, db=Depends(get_db), settings=Depends(get_settings)):
    _review_scope(db, settings, set_id)
    return submission_detail.follow_up(db, set_id, student_id, "remind", {})


@router.post("/sets/{set_id}/roster/{student_id}/extend")
def extend_student_deadline(set_id: str, student_id: str, payload: dict, db=Depends(get_db), settings=Depends(get_settings)):
    _review_scope(db, settings, set_id)
    return submission_detail.follow_up(db, set_id, student_id, "extend", payload)


@router.get("/profile")
def homework_profile(db: Database=Depends(get_db), settings: Settings=Depends(get_settings), cached: bool = False):
    if not cached and not settings.center_url:
        return _homework_profile(db, settings)
    identity = state.identity(db, settings)
    owner = [settings.center_url, identity["school_code"] or identity["school_name"], identity["account"], identity["id"]]
    key = "homework_publish_profile"
    if cached:
        if not state.session(db, settings)["valid"]:
            raise AppError(401, "unauthorized", "请先登录教师工作台。")
        snapshot = json.loads(state.get_meta(db, key) or "{}")
        if not all(owner[:3]) or snapshot.get("owner") != owner:
            return {"classes": [], "subjects": [], "assignments": []}
        rows = [row for row in snapshot["assignments"] if homework_set.desk_scope([row])]
        scope = homework_set.desk_scope(rows)
        return {"assignments": rows, "classes": sorted({name for name, _ in scope}),
                "subjects": sorted({subject for _, subject in scope if subject})}

    profile = _homework_profile(db, settings)
    if all(owner[:3]) and profile.get("account") == identity["account"]:
        rows = [{k: row.get(k, "") for k in ("class_name", "subject", "role", "valid_from", "valid_to")}
                for row in profile["assignments"]]
        snapshot = json.dumps({"owner": owner, "assignments": rows}, ensure_ascii=False)
        if state.get_meta(db, key) != snapshot:
            state.set_meta(db, key, snapshot)
    return profile


def _teacher_model_context(payload, db, settings):
    if not settings.center_url:
        raise AppError(503, "model_unavailable", "请先连接学校模型服务。")
    session = state.session(db, settings)
    if not session["valid"]:
        raise AppError(401, "unauthorized", "请先登录教师工作台。")
    class_id, subject = payload.get("class_id"), payload.get("subject")
    if not isinstance(class_id, str) or not isinstance(subject, str) or not subject.strip():
        raise BadRequest("请先选择班级和学科。")
    klass = db.query_one("SELECT name,grade FROM org_classes WHERE id=? AND deleted_at IS NULL", (class_id,))
    scope = homework_set.desk_scope(_homework_roles(db, settings))
    if not klass or ((klass["name"], "") not in scope and (klass["name"], subject) not in scope):
        raise AppError(403, "forbidden", "请选择当前任教的班级和学科。")
    return session["token"], klass["grade"] or klass["name"]


@router.post("/estimate-minutes")
def estimate_homework_minutes(payload: dict, db: Database = Depends(get_db), settings: Settings = Depends(get_settings)):
    token, grade = _teacher_model_context(payload, db, settings)
    return estimate_minutes(settings, token, grade, payload)


@router.post("/generate-questions")
def preview_generated_questions(payload: dict, db: Database = Depends(get_db), settings: Settings = Depends(get_settings),
                                request: Request = None):
    from .homework_generation import teacher_content, generation_request, check_generation_active
    teacher_content(payload)
    marker = generation_request.set(request)
    try:
        check_generation_active()
        token, grade = _teacher_model_context(payload, db, settings)
        result = generate_questions(settings, token, grade, payload)
        check_generation_active()
    finally:
        generation_request.reset(marker)
    illustrated = [q for q in result["questions"] if "figure" in q]
    if illustrated:
        from app.domain.teaching import homework_bank, homework_diagrams, homework_figures
        owner = homework_bank.identity(db, settings)
        pictures = [homework_diagrams.render(q.pop("figure")) for q in illustrated]
        for q, png in zip(illustrated, pictures):
            q["figure_id"] = homework_figures.put(db, owner, png)
    return result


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
