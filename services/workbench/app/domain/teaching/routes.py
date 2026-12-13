"""教学业务（班级与课表、班级育人、作业讲评、待办）的 HTTP 适配层。

路径与 ``packages/client-education/lib/client.js`` 的调用逐一对应；
``/edu/api`` 由桥接层转发到本服务的 ``/api``，因此这里统一 ``prefix="/api"``。

所有写操作都落本地审计（``app.domain.audit.record``），不访问网络。
"""

from __future__ import annotations

import base64
import json
import secrets
import uuid
import urllib.error
import urllib.request
from dataclasses import replace
from pathlib import Path
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import get_db, get_settings
from app.core.config import Settings
from app.core.db import Database
from app.core.errors import AppError, BadRequest, NotFound
from app.core.clock import now_iso
from app.domain import center, state
from app.domain.lesson_prep import preview_pdf
from app.domain.teaching import activity, analysis_import, class_analysis, homework_file, permissions, six_dimension_report as six_report, homework_set, parent_communication, class_edu, homework, homework_grading, org, parent_mapping, parent_messages, six_dimension, survey_defs, workflow, writing
from app.domain.teaching import score_statistics
from app.domain.teaching import score_diagnosis_report as score_report

router = APIRouter(prefix="/api", tags=["teaching"])


# ---- 请求模型 ----


class ClassIn(BaseModel):
    name: str = Field(default="", max_length=64)
    grade: str = Field(default="", max_length=32)
    student_count: int = Field(default=0, ge=0, le=200)
    head_teacher: str = Field(default="", max_length=32)


class ClassPatch(BaseModel):
    name: str | None = Field(default=None, max_length=64)
    grade: str | None = Field(default=None, max_length=32)
    student_count: int | None = Field(default=None, ge=0, le=200)
    head_teacher: str | None = Field(default=None, max_length=32)


class SlotIn(BaseModel):
    weekday: int = Field(ge=1, le=5)
    period: int = Field(ge=1, le=12)
    subject: str = Field(default="", max_length=32)
    room: str = Field(default="", max_length=32)
    note: str = Field(default="", max_length=200)
    force: bool = False


class StudentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    class_id: str = Field(default="", max_length=64)
    name: str = Field(default="", max_length=40)
    student_no: str = Field(default="", max_length=32)
    seat_no: str = Field(default="", max_length=16)
    idempotency_key: str = Field(default="", max_length=128)


class StudentPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, max_length=40)
    student_no: str | None = Field(default=None, max_length=32)
    seat_no: str | None = Field(default=None, max_length=16)
    profile: dict | None = None


class NoteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: str = Field(default="observation", max_length=32)
    detail: str = Field(default="", max_length=1000)
    title: str = Field(default="", max_length=60)
    occurred_on: str = Field(default="", max_length=32)
    idempotency_key: str = Field(default="", max_length=128)


class CardIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    observe: str = Field(default="", max_length=500)
    evidence: str = Field(default="", max_length=500)
    next_step: str = Field(default="", max_length=500)
    due_on: str = Field(default="", max_length=32)
    idempotency_key: str = Field(default="", max_length=128)


class CardReviewIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state: str = Field(default="", max_length=16)
    note: str = Field(default="", max_length=500)
    next_due_on: str = Field(default="", max_length=32)


class AssignmentIn(BaseModel):
    title: str = Field(default="", max_length=120)
    subject: str = Field(default="", max_length=32)
    class_id: str = Field(default="", max_length=64)
    sample_total: int = Field(default=0, ge=0, le=200)
    sample_count: int = Field(default=0, ge=0, le=200)


class AssignmentPatch(BaseModel):
    title: str | None = Field(default=None, max_length=120)
    subject: str | None = Field(default=None, max_length=32)
    sample_total: int | None = Field(default=None, ge=0, le=200)
    sample_count: int | None = Field(default=None, ge=0, le=200)


class ItemIn(BaseModel):
    no: str = Field(default="", max_length=32)
    knowledge_point: str = Field(default="", max_length=64)
    error_type: str = Field(default="", max_length=32)
    count: int = Field(default=0, ge=0, le=200)
    note: str = Field(default="", max_length=200)


class ReviewConfirmIn(BaseModel):
    manual: list[str] = Field(default_factory=list)
    note: str = Field(default="", max_length=500)


class TodoIn(BaseModel):
    title: str = Field(default="", max_length=120)
    type: str = Field(default="school.task_assigned", max_length=64)
    due_at: str = Field(default="", max_length=40)
    note: str = Field(default="", max_length=500)
    recurrence: str = Field(default="", max_length=20)


class SnoozeIn(BaseModel):
    days: int = Field(default=1, ge=1, le=30)


def _number(source: dict, key: str, default: float, *, minimum: float | None = None,
            maximum: float | None = None) -> float:
    """数值字段：缺省才用默认值，0 是有效值，不是"没填"；不是数字一律 400。"""
    raw = source.get(key)
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        value = float(default)
    else:
        try:
            value = float(raw)
        except (TypeError, ValueError):
            raise BadRequest(key + " 必须是数字", code="bad_number") from None
    if minimum is not None:
        value = max(minimum, value)
    if maximum is not None:
        value = min(maximum, value)
    return value


# ---- 班级与课表 ----
def _center_profile(settings: Settings, report_http_error=False) -> dict:
    if not settings.center_url or not settings.token:
        return {}
    url = settings.center_url.rstrip("/") + "/api/auth/profile"
    headers = {"Authorization": "Bearer " + settings.token}
    # Windows 本机代理偶发空 502。优先复用校内连接，故障时切换线路，其他环境沿用原顺序。
    paths = ("pooled", "default", "pooled") if center.prefer_school_direct(url) else ("default", "default", "direct")
    for attempt, path in enumerate(paths):
        try:
            if path == "pooled":
                response = center.school_direct("GET", url, headers=headers, timeout=5)
                response.raise_for_status()
                data = response.json()
            else:
                handler = urllib.request.ProxyHandler({}) if path == "direct" else urllib.request.ProxyHandler()
                request = urllib.request.Request(url, headers=headers)
                with urllib.request.build_opener(handler).open(request, timeout=5) as response:
                    data = json.load(response)
            if not isinstance(data, dict) or not data:
                raise ValueError("empty profile")
            data["account"] = settings.teacher_account
            return data
        except (urllib.error.HTTPError, httpx.HTTPStatusError) as exc:
            status = exc.code if isinstance(exc, urllib.error.HTTPError) else exc.response.status_code
            if attempt + 1 < len(paths) and status in (500, 502, 503, 504):
                continue
            if report_http_error:
                if status in (401, 403):
                    raise AppError(status, "profile_denied", "当前会话无权读取教师画像") from None
                raise AppError(status, "profile_unavailable", f"读取任教信息失败，校内中心返回 {status}。") from None
            return {}
        except (urllib.error.URLError, TimeoutError, httpx.RequestError):
            continue
        except ValueError:
            if attempt + 1 == len(paths):
                raise AppError(502, "profile_unavailable", "校内中心未返回有效的任教信息。") from None
    return {}




def _has_identity(db: Database, profile: dict) -> bool:
    account = str(profile.get("account") or "")
    if profile.get("assignments") or profile.get("classes"):
        return True
    if account and db.scalar("SELECT COUNT(*) FROM teacher_assignment_cache WHERE account = ?", (account,)):
        return True
    return False


def _report_month_key(month: str) -> str:
    return "".join(ch for ch in str(month or "") if ch.isdigit() or ch in "-_")[:7] or now_iso()[:7]


def _report_file_path(settings: Settings, student_id: str, month: str) -> Path:
    safe_student = "".join(ch for ch in student_id if ch.isalnum() or ch in "-_")
    return Path(settings.documents_dir) / "homework" / "reports" / safe_student / (_report_month_key(month) + ".docx")


def _guard_class(db: Database, settings: Settings, class_id: str, *, subject: str = "", head_only: bool = False) -> dict:
    profile = _center_profile(settings)
    if _has_identity(db, profile):
        permissions.require(db, profile, class_id, subject=subject, head_only=head_only)
    return profile


@router.get("/org/classes")
def list_classes(db: Database = Depends(get_db)) -> dict:
    return {"items": org.list_classes(db)}


@router.post("/org/classes")
def create_class(payload: ClassIn, db: Database = Depends(get_db)) -> dict:
    return org.create_class(
        db,
        name=payload.name,
        grade=payload.grade,
        student_count=payload.student_count,
        head_teacher=payload.head_teacher,
    )


@router.patch("/org/classes/{class_id}")
def update_class(class_id: str, payload: ClassPatch, db: Database = Depends(get_db)) -> dict:
    return org.update_class(
        db,
        class_id,
        name=payload.name,
        grade=payload.grade,
        student_count=payload.student_count,
        head_teacher=payload.head_teacher,
    )


@router.delete("/org/classes/{class_id}")
def delete_class(class_id: str, db: Database = Depends(get_db)) -> dict:
    return org.delete_class(db, class_id)


@router.get("/org/classes/{class_id}/timetable")
def week_timetable(class_id: str, db: Database = Depends(get_db)) -> dict:
    return org.week_timetable(db, class_id)


@router.post("/org/classes/{class_id}/timetable")
def upsert_slot(class_id: str, payload: SlotIn, db: Database = Depends(get_db)) -> dict:
    return org.upsert_slot(
        db,
        class_id,
        weekday=payload.weekday,
        period=payload.period,
        subject=payload.subject,
        room=payload.room,
        note=payload.note,
        force=payload.force,
    )


@router.get("/org/my-week")
def my_week(
    days: int = Query(default=3, ge=1, le=10),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return {"days": org.my_week(db, days=days, timezone=settings.timezone)}


# ---- 班级育人 ----


@router.get("/class-edu/classes")
def edu_list_classes(db: Database = Depends(get_db)) -> dict:
    """班级育人页复用班级列表；本机只有一位教师，返回与 /org/classes 相同。"""
    return {"items": org.list_classes(db)}


@router.post("/class-edu/classes")
def edu_create_class(payload: ClassIn, db: Database = Depends(get_db)) -> dict:
    return org.create_class(
        db,
        name=payload.name,
        grade=payload.grade,
        student_count=payload.student_count,
        head_teacher=payload.head_teacher,
    )


@router.get("/class-edu/classes/{class_id}/students")
def list_class_students(class_id: str, db: Database = Depends(get_db)) -> dict:
    return {"items": class_edu.list_students(db, class_id=class_id)}


@router.post("/class-edu/classes/{class_id}/students")
def create_student_in_class(
    class_id: str,
    payload: StudentIn,
    db: Database = Depends(get_db),
) -> dict:
    return class_edu.create_student(
        db,
        class_id=class_id,
        name=payload.name,
        student_no=payload.student_no,
        seat_no=payload.seat_no,
        idempotency_key=payload.idempotency_key,
    )


@router.get("/class-edu/students")
def list_students(
    class_id: str = Query(default="", max_length=64),
    db: Database = Depends(get_db),
) -> dict:
    return {"items": class_edu.list_all_students(db, class_id=class_id)}


@router.post("/class-edu/students")
def create_student(payload: StudentIn, db: Database = Depends(get_db)) -> dict:
    return class_edu.create_student(
        db,
        class_id=payload.class_id,
        name=payload.name,
        student_no=payload.student_no,
        seat_no=payload.seat_no,
        idempotency_key=payload.idempotency_key,
    )


@router.get("/class-edu/students/{student_id}")
def get_student(student_id: str, db: Database = Depends(get_db)) -> dict:
    return class_edu.get_student(db, student_id)


@router.patch("/class-edu/students/{student_id}")
def update_student(student_id: str, payload: StudentPatch, db: Database = Depends(get_db)) -> dict:
    return class_edu.update_student(
        db,
        student_id,
        name=payload.name,
        student_no=payload.student_no,
        seat_no=payload.seat_no,
        profile=payload.profile,
    )


@router.delete("/class-edu/students/{student_id}")
def delete_student(student_id: str, db: Database = Depends(get_db)) -> dict:
    return class_edu.delete_student(db, student_id)


@router.get("/class-edu/students/{student_id}/notes")
def list_notes(student_id: str, settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    student = class_edu.get_student(db, student_id)
    _guard_class(db, settings, str(student["class_id"]))
    return {"items": class_edu.list_notes(db, student_id)}


@router.post("/class-edu/students/{student_id}/notes")
def add_note(student_id: str, payload: NoteIn, settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    student = class_edu.get_student(db, student_id)
    class_id = str(student["class_id"])
    profile = _guard_class(db, settings, class_id)
    note = class_edu.add_note(
        db,
        student_id,
        kind=payload.kind,
        detail=payload.detail,
        title=payload.title,
        occurred_on=payload.occurred_on,
        idempotency_key=payload.idempotency_key,
    )
    activity.record(
        db, class_id=class_id, student_id=student_id,
        actor_account=settings.teacher_account,
        actor_role="head_teacher" if profile and _has_identity(db, profile) and permissions.can(db, profile, class_id, head_only=True) else "subject_teacher",
        event_type="observation", source_type="class_edu_note", source_id=str(note.get("id") or ""),
        title="观察记录：" + str(note.get("title") or note.get("kind") or ""),
        summary=str(note.get("detail") or "")[:200],
    )
    return note


@router.delete("/class-edu/notes/{note_id}")
def delete_note(note_id: str, db: Database = Depends(get_db)) -> dict:
    return class_edu.delete_note(db, note_id)


@router.get("/class-edu/students/{student_id}/cards")
def list_student_cards(student_id: str, db: Database = Depends(get_db)) -> dict:
    return {"items": class_edu.list_cards(db, student_id=student_id)}


@router.post("/class-edu/students/{student_id}/cards")
def create_card(student_id: str, payload: CardIn, db: Database = Depends(get_db)) -> dict:
    return class_edu.create_card(
        db,
        student_id,
        observe=payload.observe,
        evidence=payload.evidence,
        next_step=payload.next_step,
        due_on=payload.due_on,
        idempotency_key=payload.idempotency_key,
    )


@router.get("/class-edu/cards")
def list_cards(
    student_id: str | None = Query(default=None),
    state: str = Query(default="", max_length=16),
    db: Database = Depends(get_db),
) -> dict:
    return {"items": class_edu.list_cards(db, student_id=student_id, state=state)}


@router.get("/class-edu/cards/{card_id}")
def get_card(card_id: str, db: Database = Depends(get_db)) -> dict:
    return class_edu.get_card(db, card_id)


@router.post("/class-edu/cards/{card_id}/review")
def review_card(card_id: str, payload: CardReviewIn, db: Database = Depends(get_db)) -> dict:
    return class_edu.review_card(
        db,
        card_id,
        state=payload.state,
        note=payload.note,
        next_due_on=payload.next_due_on,
    )


@router.get("/class-edu/overview")
def class_edu_overview(db: Database = Depends(get_db)) -> dict:
    return class_edu.overview(db)


# ---- 作业与讲评 ----


@router.get("/homework/assignments")
def list_assignments(
    status: str = Query(default="", max_length=16),
    limit: int = Query(default=50, ge=1, le=200),
    db: Database = Depends(get_db),
) -> dict:
    return {"items": homework.list_assignments(db, status=status, limit=limit)}


@router.post("/homework/assignments")
def create_assignment(payload: AssignmentIn, db: Database = Depends(get_db)) -> dict:
    return homework.create_assignment(
        db,
        title=payload.title,
        subject=payload.subject,
        class_id=payload.class_id,
        sample_total=payload.sample_total,
        sample_count=payload.sample_count,
    )


@router.get("/homework/assignments/{assignment_id}")
def get_assignment(assignment_id: str, db: Database = Depends(get_db)) -> dict:
    return homework.get_assignment(db, assignment_id)


@router.patch("/homework/assignments/{assignment_id}")
def update_assignment(
    assignment_id: str,
    payload: AssignmentPatch,
    db: Database = Depends(get_db),
) -> dict:
    return homework.update_assignment(
        db,
        assignment_id,
        title=payload.title,
        subject=payload.subject,
        sample_total=payload.sample_total,
        sample_count=payload.sample_count,
    )


@router.delete("/homework/assignments/{assignment_id}")
def delete_assignment(assignment_id: str, db: Database = Depends(get_db)) -> dict:
    return homework.delete_assignment(db, assignment_id)


@router.post("/homework/assignments/{assignment_id}/items")
@router.post("/homework/assignments/{assignment_id}/errors")
def add_item(assignment_id: str, payload: ItemIn, db: Database = Depends(get_db)) -> dict:
    """前端用 ``/items``；旧契约里的 ``/errors`` 保留为同义路径。"""
    return homework.upsert_item(
        db,
        assignment_id,
        no=payload.no,
        knowledge_point=payload.knowledge_point,
        error_type=payload.error_type,
        count=payload.count,
        note=payload.note,
    )


@router.delete("/homework/assignments/{assignment_id}/items/{item_id}")
def delete_item(assignment_id: str, item_id: str, db: Database = Depends(get_db)) -> dict:
    return homework.delete_item(db, assignment_id, item_id)


@router.post("/homework/assignments/{assignment_id}/review")
def generate_review(assignment_id: str, db: Database = Depends(get_db)) -> dict:
    """创建一条讲评草稿并返回；规则生成，不调模型。"""
    return homework.generate_review(db, assignment_id)


@router.post("/homework/assignments/{assignment_id}/review/confirm")
def confirm_review(
    assignment_id: str,
    payload: ReviewConfirmIn,
    db: Database = Depends(get_db),
) -> dict:
    return homework.confirm_review(
        db,
        assignment_id,
        manual=payload.manual,
        note=payload.note,
    )


# ---- 待办 ----


@router.get("/workflow/todos")
def list_todos(
    limit: int | None = Query(default=None, ge=1, le=100),
    include_backlog: bool = False,
    include_done: bool = False,
    include_deferred: bool = False,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    items = workflow.list_todos(
        db,
        limit=limit,
        include_backlog=include_backlog,
        include_done=include_done,
        include_deferred=include_deferred,
        timezone=settings.timezone,
    )
    return {"items": items}


@router.post("/workflow/todos")
def create_todo(payload: TodoIn, db: Database = Depends(get_db)) -> dict:
    return workflow.create_manual_todo(
        db,
        title=payload.title,
        type=payload.type,
        due_at=payload.due_at,
        note=payload.note,
        recurrence=payload.recurrence,
    )


@router.post("/workflow/todos/{todo_id}/complete")
def complete_todo(todo_id: str, db: Database = Depends(get_db)) -> dict:
    return workflow.complete_todo(db, todo_id)


@router.post("/workflow/todos/{todo_id}/reopen")
def reopen_todo(todo_id: str, db: Database = Depends(get_db)) -> dict:
    return workflow.reopen_todo(db, todo_id)


@router.post("/workflow/todos/{todo_id}/archive")
def archive_todo(todo_id: str, db: Database = Depends(get_db)) -> dict:
    return workflow.archive_todo(db, todo_id)


@router.post("/workflow/todos/{todo_id}/snooze")
def snooze_todo(todo_id: str, payload: SnoozeIn, db: Database = Depends(get_db)) -> dict:
    return workflow.snooze_todo(db, todo_id, days=payload.days)


__all__ = ["router"]


def _school_paper_scope(set_id: str, settings: Settings=Depends(get_settings), db:Database=Depends(get_db)):
    data = homework_set.get_set(db,set_id)
    if settings.center_url or data["test_mode"]:
        _visible_paper(db,settings,data)


def _school_homework_scope(set_id: str, settings: Settings=Depends(get_settings), db:Database=Depends(get_db)):
    data=homework_set.get_set(db,set_id)
    if settings.center_url or data["test_mode"]:
        _visible_paper(db,settings,data)
    if data["status"] == "cancelled":
        raise AppError(409,"publication_cancelled","本次发布已撤销，回收和统计已下架。")
    if data["document_kind"]=="exam" and data["delivery_state"] not in ("sent","partial","recorded"):
        raise AppError(409,"exam_not_sent","请先发送试卷")


def _test_owner(db, settings):
    who = state.identity(db,settings)
    if not who["account"] or not who["school_code"] or (settings.center_url and not state.session(db,settings)["valid"]):
        return ""
    return json.dumps([who["school_code"],who["account"]],ensure_ascii=False)


@router.post("/homework/sets/test-publish")
def test_publish_homework(payload: dict, settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    owner = _test_owner(db,settings)
    if not owner:
        raise AppError(401,"unauthorized","请先登录本校教师工作台")
    class_id, subject = payload.get("class_id"), payload.get("subject")
    if not isinstance(class_id,str) or not class_id or not isinstance(subject,str) or not subject.strip():
        raise BadRequest("请选择班级和学科")
    name = db.scalar("SELECT name FROM org_classes WHERE id=? AND deleted_at IS NULL",(class_id,))
    if settings.center_url:
        from .homework_processing_routes import homework_profile
        roles = homework_profile(db,settings,cached=True)["assignments"] or _homework_roles(db,settings)
    else:
        roles = permissions.assignments(db,state.identity(db,settings))
    scope = homework_set.desk_scope(roles)
    if not name or ((name,"") not in scope and (name,subject) not in scope):
        raise AppError(403,"forbidden","请选择当前教师任教的班级和学科")
    if payload.get("student_id") and not db.scalar("SELECT 1 FROM class_edu_students WHERE class_id=? AND id=? AND deleted_at IS NULL",
                                                  (class_id,payload["student_id"])):
        raise BadRequest("学生不在所选班级内")
    return homework_set.save_set(db,payload,test_owner=owner,settings=settings)


@router.post("/homework/reference-answers/prepare")
def prepare_homework_answers(payload: dict, db: Database = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict:
    subject, class_id = payload.get("subject"), payload.get("class_id")
    if not isinstance(subject, str) or not subject.strip() or not isinstance(class_id, str) or not class_id:
        raise BadRequest("请选择班级和学科")
    name = db.scalar("SELECT name FROM org_classes WHERE id=? AND deleted_at IS NULL", (class_id,))
    scope = homework_set.desk_scope(_history_roles(db, settings))
    if not name or ((name, "") not in scope and (name, subject) not in scope):
        raise AppError(403, "forbidden", "请选择当前教师任教的班级和学科")
    questions = homework_set.clean_questions(payload.get("questions"), manual_entry=True)
    completed = homework_set.prepare_reference_answers(db, settings, subject, questions)
    return {"questions": [{**source, "no": q["no"], "answer": q["answer"], "kind": q["kind"]}
                          for source, q in zip(payload["questions"], completed)]}


@router.patch("/homework/sets/{set_id}/reference-answers")
def edit_homework_answers(set_id: str, payload: dict, db: Database = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict:
    paper = homework_set.get_set(db, set_id)
    _visible_paper(db, settings, paper, allow_cached=True)
    if paper["document_kind"] not in ("homework","exam") or paper["delivery_state"] not in ("sent", "partial", "recorded"):
        raise AppError(409, "homework_not_sent", "请选择已发布作业")
    return homework_set.update_reference_answers(db, set_id, payload.get("answers"))


@router.post("/homework/sets/{set_id}/reference-answers/complete")
def complete_published_homework_answers(set_id: str, db: Database = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict:
    paper = homework_set.get_set(db, set_id)
    _visible_paper(db, settings, paper, allow_cached=True)
    return homework_set.complete_published_answers(db, settings, paper)


@router.post("/homework/sets")
def save_homework_set(payload: dict, settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    if payload.get("source_exam_id"):
        exam=homework_set.get_set(db,str(payload["source_exam_id"]))
        _visible_paper(db,settings,exam)
        return homework_set.homework_from_exam(db,exam["id"])
    class_id = str(payload.get("class_id") or "")
    if settings.center_url:
        name=db.scalar("SELECT name FROM org_classes WHERE id=? AND deleted_at IS NULL",(class_id,))
        scope=homework_set.desk_scope(_homework_roles(db,settings))
        if (name,"") not in scope and (name,str(payload.get("subject") or "")) not in scope:
            raise AppError(403,"forbidden","套题须属于当前任教班级和学科")
    elif class_id:
        _guard_class(db, settings, class_id, subject=str(payload.get("subject") or ""))
    return homework_set.save_set(db, payload)


@router.get("/homework/sets")
def list_homework_sets(
    class_id: str = Query(default="", max_length=64),
    limit: int = Query(default=20, ge=1, le=100),
    settings: Settings = Depends(get_settings),
    db: Database = Depends(get_db),
) -> dict:
    subject = ""
    owner = _test_owner(db,settings)
    if settings.center_url:
        allowed=homework_set.desk(db,_desk_roles(db,settings,owner),test_owner=owner)["items"]
        return {"items":[paper for paper in allowed if not class_id or paper["class_id"]==class_id][:limit]}
    if class_id:
        profile = _center_profile(settings)
        if _has_identity(db, profile):
            rows = permissions.assignments(db, profile, class_id)
            if not any(row["role"] == "head_teacher" for row in rows):
                subject = next((row["subject"] for row in rows if row["subject"]), "")
    return {"items": homework_set.list_sets(db, class_id=class_id, limit=limit, subject=subject,test_owner=owner)}


@router.get("/homework/sets/{set_id}")
def get_homework_set(set_id: str, db: Database = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict:
    data=homework_set.get_set(db,set_id)
    if settings.center_url or data["test_mode"]:
        _visible_paper(db,settings,data,allow_cached=True)
    return data


@router.get("/homework/default-title")
def default_homework_title(class_id: str, subject: str, document_kind: str = "homework",
                           settings: Settings = Depends(get_settings), db: Database = Depends(get_db)):
    _guard_class(db, settings, class_id, subject=subject)
    return homework_set.next_title(db, class_id, subject, document_kind, _test_owner(db, settings))


@router.get("/homework/desk")
def homework_desk(settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    from app.domain.teaching.homework_desk import history
    owner = _test_owner(db,settings)
    roles = _desk_roles(db,settings,owner)
    return {**homework_set.desk(db,roles,test_owner=owner),"exams":homework_set.desk(db,roles,"exam",test_owner=owner)["items"],
            **history(db,homework_set.desk_scope(roles))}


def _desk_roles(db, settings, owner):
    try:
        return _homework_roles(db,settings)
    except AppError as exc:
        if exc.status not in (502,503,504) or not owner or not db.scalar("SELECT 1 FROM homework_sets WHERE test_owner=? LIMIT 1",(owner,)):
            raise
        return []


def _homework_profile(db: Database, settings: Settings) -> dict:
    if settings.center_url:
        session=state.session(db,settings)
        if not session["valid"]:
            raise AppError(401,"unauthorized","请先登录教师工作台")
        identity = state.identity(db, settings)
        settings=replace(settings,token=session["token"],teacher_account=identity["account"] or settings.teacher_account)
    profile = teacher_profile(settings, db)
    rows = profile.get("assignments") or []
    if settings.center_url and not rows:
        from app.domain.center import Center
        result = Center(settings).get("/api/homework/report/assignments", settings.token)
        if result.ok:
            rows = result.data["assignments"]
        elif "assignments" not in profile:
            rows = permissions.assignments(db, {**profile, "account": ""})
    scope = homework_set.desk_scope(rows)
    return {**profile, "assignments": rows,
            "classes": sorted({name for name, _ in scope}),
            "subjects": sorted({subject for _, subject in scope if subject}) or profile.get("subjects", [])}


def _homework_roles(db: Database, settings: Settings) -> list[dict]:
    return _homework_profile(db, settings)["assignments"]


def _review_scope(db: Database, settings: Settings, set_id: str) -> None:
    data = homework_set.get_set(db, set_id)
    _visible_paper(db,settings,data)
    if data["status"] == "cancelled":
        raise AppError(409,"publication_cancelled","本次发布已撤销，回收和统计已下架。")
    if data["document_kind"]=="exam" and data["delivery_state"] not in ("sent","partial","recorded"):
        raise AppError(409,"exam_not_sent","请先发送试卷")


def _history_roles(db,settings):
    from .homework_processing_routes import homework_profile
    try:
        roles=homework_profile(db,settings)["assignments"] if settings.center_url else _homework_roles(db,settings)
    except AppError as exc:
        if exc.status in (401,403):
            state.delete_meta(db,"homework_publish_profile")
        if exc.status not in (502,503,504) or not settings.center_url:
            raise
        roles=homework_profile(db,settings,cached=True)["assignments"]
        if not roles:
            raise AppError(exc.status,"history_permission_unavailable",
                           "校内中心暂时不可达，当前账号尚无有效的任教缓存。连接学校网络后打开作业发布以同步。") from None
    if not roles and not settings.center_url:
        roles=permissions.assignments(db,state.identity(db,settings))
    return roles


@router.post("/homework/sets/{set_id}/cancel")
def cancel_homework_publication(set_id: str, payload: dict, db: Database=Depends(get_db), settings: Settings=Depends(get_settings)) -> dict:
    paper = homework_set.get_set(db,set_id)
    _visible_paper(db,settings,paper,allow_cached=True)
    return homework_set.cancel_set(db,set_id)


def _visible_paper(db: Database, settings: Settings, data: dict, *,allow_cached=False) -> None:
    if data.get("test_mode"):
        owner = _test_owner(db,settings)
        if not owner or not db.scalar("SELECT 1 FROM homework_sets WHERE id=? AND test_owner=?", (data["id"],owner)):
            raise AppError(403,"forbidden","仅创建教师可以查看本机测试发布")
        return
    name = db.scalar("SELECT name FROM org_classes WHERE id = ? AND deleted_at IS NULL", (data["class_id"],))
    scope = homework_set.desk_scope(_history_roles(db,settings) if allow_cached else _homework_roles(db,settings))
    if (name, "") not in scope and (name, data["subject"]) not in scope:
        raise AppError(403, "forbidden", "没有该班级作业的查看权限")


@router.post("/homework/import-table")
def homework_import_table(payload: dict) -> dict:
    from app.domain.teaching.homework_import import parse_table
    return parse_table(payload.get("name", ""), payload.get("content_base64", ""))


@router.post("/homework/read-photo")
def homework_read_photo(payload: dict, settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    from app.domain.teaching.homework_photo import recognize_photo
    session = state.session(db, settings)
    if not session["valid"]:
        raise AppError(401, "unauthorized", "请登录教师账号后识别")
    active = replace(settings, token=session["token"])
    return recognize_photo(active, payload.get("name", ""), payload.get("content_base64", ""))


@router.get("/homework/sets/{set_id}/review-insights")
def homework_review_insights(set_id: str, published_only: bool = False,
                            settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    from app.domain.teaching.homework_slides import review_insights
    _review_scope(db, settings, set_id)
    return review_insights(db, set_id, published_only=published_only)


@router.post("/homework/sets/{set_id}/review-slides")
def homework_review_slides(set_id: str, payload: dict, settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> Response:
    from app.domain.teaching.homework_slides import build_review_slides
    _review_scope(db, settings, set_id)
    content = build_review_slides(db, set_id, payload.get("question_nos"), published_only=payload.get("published_only") is True)
    return Response(content=content, media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                    headers={"Content-Disposition": "attachment; filename=homework-review.pptx"})


@router.post("/homework/sets/{set_id}/confirm", dependencies=[Depends(_school_paper_scope)])
def confirm_homework_set(set_id: str, db: Database = Depends(get_db)) -> dict:
    return homework_set.confirm_set(db, set_id)


@router.post("/homework/sets/{set_id}/publish", dependencies=[Depends(_school_paper_scope)])
def publish_homework_set(
    set_id: str,
    payload: dict,
    settings: Settings = Depends(get_settings),
    db: Database = Depends(get_db),
) -> dict:
    data = homework_set.get_set(db, set_id)
    if data["test_mode"]:
        raise AppError(409,"local_test_only","本机测试发布不能发送到学生或家长端")
    class_id = str(data.get("class_id") or "")
    if class_id:
        _guard_class(db, settings, class_id, subject=str(data.get("subject") or ""))
    result = homework_set.publish_request(db, settings, set_id, payload)
    activity.record(
        db, class_id=class_id, student_id=str(data.get("student_id") or ""),
        actor_account=settings.teacher_account, actor_role="subject_teacher",
        source_subject=str(data.get("subject") or ""), event_type="homework",
        source_type="homework_set", source_id=set_id,
        title="作业发布：" + str(data.get("scope") or data.get("subject") or ""),
        summary="模式：" + str(result.get("channel") or result.get("mode") or ""),
    )
    return result


@router.post("/homework/sets/{set_id}/submissions", dependencies=[Depends(_school_homework_scope)])
def save_homework_submission(set_id: str, payload: dict, db: Database = Depends(get_db)) -> dict:
    return homework_grading.save_submission(
        db, set_id, str(payload.get("student_id") or ""), payload.get("answers") or [],
    )


@router.get("/homework/sets/{set_id}/submissions", dependencies=[Depends(_school_homework_scope)])
def list_homework_submissions(set_id: str, db: Database = Depends(get_db)) -> dict:
    return homework_grading.list_submissions(db, set_id)


@router.post("/homework/sets/{set_id}/grade", dependencies=[Depends(_school_homework_scope)])
def grade_homework_set(
    set_id: str,
    request: Request,
    settings: Settings = Depends(get_settings),
    db: Database = Depends(get_db),
) -> dict:
    return homework_grading.grade_set(db, request.app.state.center, settings, set_id)


@router.post("/homework/sets/{set_id}/grades/confirm", dependencies=[Depends(_school_homework_scope)])
def confirm_homework_grades(set_id: str, payload: dict | None = None, db: Database = Depends(get_db)) -> dict:
    ids = (payload or {}).get("submission_ids")
    if ids is not None and (not isinstance(ids, list) or not ids or not all(isinstance(s, str) and s for s in ids)):
        raise BadRequest("请选择已复核的提交")
    versions = (payload or {}).get("versions")
    if versions is not None and (not ids or not isinstance(versions, dict) or set(versions) != set(ids)):
        raise BadRequest("复核版本与选中的作答不一致")
    return homework_grading.confirm_grades(db, set_id, set(ids) if ids else None, versions)


@router.get("/homework/sets/{set_id}/stats", dependencies=[Depends(_school_homework_scope)])
def homework_set_stats(set_id: str, db: Database = Depends(get_db)) -> dict:
    return homework_grading.stats(db, set_id)


@router.get("/homework/weak-points")
def homework_weak_points(
    class_id: str = Query(min_length=1, max_length=64),
    limit: int = Query(default=20, ge=1, le=100),
    db: Database = Depends(get_db),
) -> dict:
    return homework_grading.weak_points(db, class_id, limit=limit)


@router.patch("/homework/sets/{set_id}/submissions/{submission_id}/scores", dependencies=[Depends(_school_paper_scope)])
def adjust_homework_scores(set_id: str, submission_id: str, payload: dict, db: Database = Depends(get_db)) -> dict:
    return homework_grading.adjust_scores(db, set_id, submission_id, payload.get("scores") or [], payload.get("review_version"))


@router.get("/class-edu/students/{student_id}/analysis")
def student_analysis(student_id: str, db: Database = Depends(get_db)) -> dict:
    return class_analysis.analyze(db, student_id)


@router.get("/class-edu/students/{student_id}/parent-messages")
def list_parent_messages(student_id: str, settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    student = class_edu.get_student(db, student_id)
    class_id = str(student["class_id"])
    profile = _guard_class(db, settings, class_id)
    data = parent_messages.list_messages(db, student_id)
    if profile and _has_identity(db, profile) and not permissions.can(db, profile, class_id, head_only=True):
        items = [item for item in data.get("items", []) if item.get("sender_account") in ("", settings.teacher_account)]
        data = {**data, "items": items}
    return data


@router.post("/class-edu/students/{student_id}/parent-messages")
def send_parent_message(
    student_id: str,
    payload: dict,
    settings: Settings = Depends(get_settings),
    db: Database = Depends(get_db),
) -> dict:
    student = class_edu.get_student(db, student_id)
    class_id = str(student["class_id"])
    profile = _guard_class(db, settings, class_id)
    is_head = bool(profile and _has_identity(db, profile) and permissions.can(db, profile, class_id, head_only=True))
    message = parent_messages.send_message(
        db, settings, student_id,
        title=str(payload.get("title") or ""), body=str(payload.get("body") or ""),
        sender_account=settings.teacher_account,
    )
    activity.record(
        db, class_id=class_id, student_id=student_id,
        actor_account=settings.teacher_account,
        actor_role="head_teacher" if is_head else "subject_teacher",
        event_type="parent_message", source_type="parent_message", source_id=str(message.get("id") or ""),
        title="家长沟通：" + str(message.get("title") or "学情沟通"),
        summary=str(message.get("body") or "")[:200],
    )
    return message


@router.get("/class-edu/activity")
def class_activity_feed(class_id: str = Query(min_length=1, max_length=64), settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    _guard_class(db, settings, class_id, head_only=True)
    return {"items": activity.list_for_class(db, class_id)}


@router.post("/class-edu/activity/{event_id}/read")
def read_class_activity(event_id: str, db: Database = Depends(get_db)) -> dict:
    return activity.mark_read(db, event_id)


# ---- 六维学情分析 ----


@router.get("/analysis/classes/{class_id}/status")
def analysis_status(class_id: str, settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    _guard_class(db, settings, class_id)
    return {
        "class_id": class_id,
        "attempts": int(db.scalar("SELECT COUNT(*) FROM analysis_attempts WHERE class_id = ? AND NOT EXISTS (SELECT 1 FROM homework_sets s WHERE s.id=analysis_attempts.set_id AND s.status='cancelled')", (class_id,)) or 0),
        "exams": int(db.scalar("SELECT COUNT(*) FROM analysis_exams WHERE class_id = ?", (class_id,)) or 0),
        "behaviors": int(db.scalar("SELECT COUNT(*) FROM analysis_behaviors WHERE class_id = ?", (class_id,)) or 0),
        "surveys": int(db.scalar("SELECT COUNT(*) FROM analysis_surveys WHERE class_id = ?", (class_id,)) or 0),
        "snapshots": int(db.scalar("SELECT COUNT(*) FROM analysis_snapshots WHERE class_id = ?", (class_id,)) or 0),
        "kp_edges": int(db.scalar("SELECT COUNT(*) FROM analysis_kp_graph") or 0),
    }


@router.get("/analysis/classes/{class_id}/six-dimension")
def six_dimension_report(class_id: str, settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    _guard_class(db, settings, class_id, head_only=True)
    return six_dimension.report(db, class_id, timezone=settings.timezone)


def _class_report_file_path(settings: Settings, class_id: str, month: str) -> Path:
    safe_class = "".join(ch for ch in class_id if ch.isalnum() or ch in "-_")
    return Path(settings.documents_dir) / "homework" / "reports" / "classes" / safe_class / (_report_month_key(month) + ".docx")


@router.post("/analysis/classes/{class_id}/report")
def class_six_dimension_report(class_id: str, payload: dict | None = None, settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    _guard_class(db, settings, class_id, head_only=True)
    class_row = db.query_one("SELECT name FROM org_classes WHERE id = ?", (class_id,))
    report = six_dimension.report(db, class_id, timezone=settings.timezone)
    month = str((payload or {}).get("month") or now_iso()[:7])
    payload_bytes, filename = six_report.build_class(report, class_name=str(class_row["name"]) if class_row else "", month=month)
    path = _class_report_file_path(settings, class_id, month)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload_bytes)
    return {"filename": filename, "month": month, "download_url": "/api/analysis/classes/" + class_id + "/report/file?month=" + month, "pages_url": "/api/analysis/classes/" + class_id + "/report/pages?month=" + month}


@router.get("/analysis/classes/{class_id}/report/file")
def class_saved_report(class_id: str, month: str = Query(default="", max_length=7), settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> Response:
    _guard_class(db, settings, class_id, head_only=True)
    class_row = db.query_one("SELECT name FROM org_classes WHERE id = ?", (class_id,))
    key = _report_month_key(month)
    path = _class_report_file_path(settings, class_id, key)
    if not path.exists():
        raise NotFound("该班级的学情报告")
    filename = "班级学情分析报告_" + key + ".docx"
    return Response(content=path.read_bytes(), media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document", headers={"Content-Disposition": "attachment; filename*=UTF-8''" + quote(filename)})


@router.get("/analysis/classes/{class_id}/report/pages")
def class_report_pages(class_id: str, month: str = Query(default="", max_length=7), settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    _guard_class(db, settings, class_id, head_only=True)
    path = _class_report_file_path(settings, class_id, _report_month_key(month))
    if not path.exists():
        raise NotFound("该班级的学情报告")
    return {"count": preview_pdf.page_count(settings, filename=path.name, body=path.read_bytes())}


@router.get("/analysis/classes/{class_id}/report/pages/{page_no}")
def class_report_page(class_id: str, page_no: int, month: str = Query(default="", max_length=7), settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> Response:
    _guard_class(db, settings, class_id, head_only=True)
    path = _class_report_file_path(settings, class_id, _report_month_key(month))
    if not path.exists():
        raise NotFound("该班级的学情报告")
    image = preview_pdf.render_page(settings, filename=path.name, body=path.read_bytes(), page_no=page_no)
    return Response(content=image, media_type="image/png", headers={"Cache-Control": "private, max-age=86400"})


def _safe_id(value: str) -> str:
    return "".join(ch for ch in str(value) if ch.isalnum() or ch in "-_") or "x"


def _student_label(db: Database, student_id: str) -> str:
    """报告里允许出现的最小标识：学号；没有学号时用 ID 末四位。"""
    row = db.query_one("SELECT student_no FROM class_edu_students WHERE id = ?", (student_id,))
    if row is None:
        row = db.query_one("SELECT student_no FROM org_students WHERE id = ?", (student_id,))
    number = str(row["student_no"]) if row is not None and row["student_no"] else ""
    return number or ("S-" + str(student_id)[-4:])


def _exam_report_root(settings: Settings, paper_id: str) -> Path:
    return Path(settings.documents_dir) / "homework" / "reports" / "exams" / _safe_id(paper_id)


def _homework_report_root(settings: Settings, class_id: str) -> Path:
    return Path(settings.documents_dir) / "homework" / "reports" / "homework" / _safe_id(class_id)


@router.post("/analysis/exam-papers/{paper_id}/report")
def exam_class_report(paper_id: str, payload: dict | None = None, settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    """班级考试诊断报告：统计层算数，技能层成文，直接落 Word。"""
    stats = score_statistics.class_exam_stats(db, paper_id)
    if stats is None:
        raise NotFound("试卷成绩")
    class_id = str(stats["paper"]["class_id"])
    _guard_class(db, settings, class_id, head_only=True)
    month = str((payload or {}).get("month") or now_iso()[:7])
    row = db.query_one("SELECT name FROM org_classes WHERE id = ?", (class_id,))
    body, filename = score_report.build_exam_class(
        stats, class_name=str(row["name"]) if row is not None else "", month=month,
        label_of=lambda sid: _student_label(db, str(sid)),
    )
    path = _exam_report_root(settings, paper_id) / ("class-" + _report_month_key(month) + ".docx")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)
    base = "/api/analysis/exam-papers/" + paper_id + "/report"
    return {"kind": "exam-class", "filename": filename, "month": month, "path": str(path),
            "download_url": base + "/file?month=" + month, "pages_url": base + "/pages?month=" + month}


@router.post("/analysis/exam-papers/{paper_id}/students/{student_id}/report")
def exam_student_report(paper_id: str, student_id: str, payload: dict | None = None, settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    stats = score_statistics.student_exam_stats(db, paper_id, student_id)
    if stats is None:
        raise NotFound("学生成绩")
    _guard_class(db, settings, str(stats["paper"]["class_id"]), head_only=True)
    month = str((payload or {}).get("month") or now_iso()[:7])
    body, filename = score_report.build_exam_student(stats, label=_student_label(db, student_id), month=month)
    path = _exam_report_root(settings, paper_id) / ("student-" + _safe_id(student_id) + "-" + _report_month_key(month) + ".docx")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)
    base = "/api/analysis/exam-papers/" + paper_id + "/students/" + student_id + "/report"
    return {"kind": "exam-student", "filename": filename, "month": month, "path": str(path),
            "download_url": base + "/file?month=" + month, "pages_url": base + "/pages?month=" + month}


@router.get("/analysis/exam-papers/{paper_id}/report/file")
def exam_class_report_file(paper_id: str, month: str = Query(default="", max_length=7), settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> Response:
    stats = score_statistics.class_exam_stats(db, paper_id)
    if stats is None:
        raise NotFound("试卷成绩")
    _guard_class(db, settings, str(stats["paper"]["class_id"]), head_only=True)
    key = _report_month_key(month)
    path = _exam_report_root(settings, paper_id) / ("class-" + key + ".docx")
    if not path.exists():
        raise NotFound("班级成绩诊断报告")
    filename = "班级成绩诊断报告_" + key + ".docx"
    return Response(content=path.read_bytes(), media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": "attachment; filename*=UTF-8''" + quote(filename)})


@router.get("/analysis/exam-papers/{paper_id}/report/pages")
def exam_class_report_pages(paper_id: str, month: str = Query(default="", max_length=7), settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    path = _exam_report_root(settings, paper_id) / ("class-" + _report_month_key(month) + ".docx")
    if not path.exists():
        raise NotFound("班级成绩诊断报告")
    return {"count": preview_pdf.page_count(settings, filename=path.name, body=path.read_bytes())}


@router.get("/analysis/exam-papers/{paper_id}/report/pages/{page_no}")
def exam_class_report_page(paper_id: str, page_no: int, month: str = Query(default="", max_length=7), settings: Settings = Depends(get_settings)) -> Response:
    path = _exam_report_root(settings, paper_id) / ("class-" + _report_month_key(month) + ".docx")
    if not path.exists():
        raise NotFound("班级成绩诊断报告")
    image = preview_pdf.render_page(settings, filename=path.name, body=path.read_bytes(), page_no=page_no)
    return Response(content=image, media_type="image/png", headers={"Cache-Control": "private, max-age=86400"})


@router.get("/analysis/exam-papers/{paper_id}/students/{student_id}/report/file")
def exam_student_report_file(paper_id: str, student_id: str, month: str = Query(default="", max_length=7), settings: Settings = Depends(get_settings)) -> Response:
    key = _report_month_key(month)
    path = _exam_report_root(settings, paper_id) / ("student-" + _safe_id(student_id) + "-" + key + ".docx")
    if not path.exists():
        raise NotFound("个体成绩诊断报告")
    filename = "个体成绩诊断报告_" + key + ".docx"
    return Response(content=path.read_bytes(), media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": "attachment; filename*=UTF-8''" + quote(filename)})


@router.get("/analysis/exam-papers/{paper_id}/students/{student_id}/report/pages")
def exam_student_report_pages(paper_id: str, student_id: str, month: str = Query(default="", max_length=7), settings: Settings = Depends(get_settings)) -> dict:
    path = _exam_report_root(settings, paper_id) / ("student-" + _safe_id(student_id) + "-" + _report_month_key(month) + ".docx")
    if not path.exists():
        raise NotFound("个体成绩诊断报告")
    return {"count": preview_pdf.page_count(settings, filename=path.name, body=path.read_bytes())}


@router.get("/analysis/exam-papers/{paper_id}/students/{student_id}/report/pages/{page_no}")
def exam_student_report_page(paper_id: str, student_id: str, page_no: int, month: str = Query(default="", max_length=7), settings: Settings = Depends(get_settings)) -> Response:
    path = _exam_report_root(settings, paper_id) / ("student-" + _safe_id(student_id) + "-" + _report_month_key(month) + ".docx")
    if not path.exists():
        raise NotFound("个体成绩诊断报告")
    image = preview_pdf.render_page(settings, filename=path.name, body=path.read_bytes(), page_no=page_no)
    return Response(content=image, media_type="image/png", headers={"Cache-Control": "private, max-age=86400"})


@router.post("/analysis/homework-reports")
def homework_report(payload: dict | None = None, settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    """平时作业诊断：有 student_id 出个体报告，否则出班级报告。"""
    body = payload or {}
    class_id = str(body.get("class_id") or "")
    student_id = str(body.get("student_id") or "")
    subject = str(body.get("subject") or "")
    month = str(body.get("month") or now_iso()[:7])
    if not class_id:
        raise BadRequest("需要 class_id", code="bad_report")
    _guard_class(db, settings, class_id, head_only=True)
    row = db.query_one("SELECT name FROM org_classes WHERE id = ?", (class_id,))
    if student_id:
        stats = score_statistics.student_homework_stats(db, class_id, student_id, subject)
        data, filename = score_report.build_homework_student(stats, label=_student_label(db, student_id), month=month, subject=subject)
        key = "student-" + _safe_id(student_id) + "-" + _report_month_key(month)
        kind = "homework-student"
    else:
        stats = score_statistics.class_homework_stats(db, class_id, subject)
        data, filename = score_report.build_homework_class(stats, class_name=str(row["name"]) if row is not None else "", month=month, subject=subject)
        key = "class-" + _report_month_key(month)
        kind = "homework-class"
    path = _homework_report_root(settings, class_id) / (key + ".docx")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    base = "/api/analysis/homework-reports"
    query = "?class_id=" + class_id + "&student_id=" + student_id + "&month=" + month
    return {"kind": kind, "filename": filename, "month": month, "path": str(path),
            "download_url": base + "/file" + query, "pages_url": base + "/pages" + query}


@router.get("/analysis/homework-reports/file")
def homework_report_file(class_id: str = Query(...), student_id: str = Query(default=""), month: str = Query(default="", max_length=7), settings: Settings = Depends(get_settings)) -> Response:
    key = ("student-" + _safe_id(student_id) + "-" if student_id else "class-") + _report_month_key(month)
    path = _homework_report_root(settings, class_id) / (key + ".docx")
    if not path.exists():
        raise NotFound("作业诊断报告")
    filename = ("个体" if student_id else "班级") + "作业诊断报告_" + _report_month_key(month) + ".docx"
    return Response(content=path.read_bytes(), media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": "attachment; filename*=UTF-8''" + quote(filename)})


@router.get("/analysis/homework-reports/pages")
def homework_report_pages(class_id: str = Query(...), student_id: str = Query(default=""), month: str = Query(default="", max_length=7), settings: Settings = Depends(get_settings)) -> dict:
    key = ("student-" + _safe_id(student_id) + "-" if student_id else "class-") + _report_month_key(month)
    path = _homework_report_root(settings, class_id) / (key + ".docx")
    if not path.exists():
        raise NotFound("作业诊断报告")
    return {"count": preview_pdf.page_count(settings, filename=path.name, body=path.read_bytes())}


@router.get("/analysis/homework-reports/pages/{page_no}")
def homework_report_page(class_id: str, page_no: int, student_id: str = Query(default=""), month: str = Query(default="", max_length=7), settings: Settings = Depends(get_settings)) -> Response:
    key = ("student-" + _safe_id(student_id) + "-" if student_id else "class-") + _report_month_key(month)
    path = _homework_report_root(settings, class_id) / (key + ".docx")
    if not path.exists():
        raise NotFound("作业诊断报告")
    image = preview_pdf.render_page(settings, filename=path.name, body=path.read_bytes(), page_no=page_no)
    return Response(content=image, media_type="image/png", headers={"Cache-Control": "private, max-age=86400"})


@router.post("/analysis/attempts")
def import_attempts(payload: dict, db: Database = Depends(get_db)) -> dict:
    class_id = str(payload.get("class_id") or "")
    attempts = payload.get("attempts") or []
    if not class_id or not isinstance(attempts, list):
        raise BadRequest("需要 class_id 与 attempts 数组", code="bad_attempts")
    saved = 0
    stamp = now_iso()
    for item in attempts:
        student_id = str(item.get("student_id") or "")
        if not student_id:
            continue
        kp_ids = item.get("kp_ids") or []
        if isinstance(kp_ids, str):
            kp_ids = [part.strip() for part in kp_ids.split(",") if part.strip()]
        db.execute(
            """INSERT OR IGNORE INTO analysis_attempts
                   (id, student_id, class_id, set_id, question_no, question_id, kp_ids, bloom_level,
                    solo_level, scenario_type, correct, score, difficulty, time_spent_sec, is_valid,
                    source, answered_at, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)""",
            (
                uuid.uuid4().hex,
                student_id,
                class_id,
                str(item.get("set_id") or ""),
                int(item.get("question_no") or 0),
                str(item.get("question_id") or ""),
                json.dumps([str(value) for value in kp_ids], ensure_ascii=False),
                item.get("bloom_level"),
                item.get("solo_level"),
                str(item.get("scenario_type") or ""),
                1 if item.get("correct") else 0,
                float(item["score"]) if item.get("score") is not None else None,
                int(item.get("difficulty") or 1),
                item.get("time_spent_sec"),
                str(item.get("source") or "import"),
                str(item.get("answered_at") or stamp),
                stamp,
            ),
        )
        saved += 1
    return {"saved": saved, "class_id": class_id}


@router.post("/analysis/exams")
def import_exams(payload: dict, db: Database = Depends(get_db)) -> dict:
    class_id = str(payload.get("class_id") or "")
    exams = payload.get("exams") or []
    if not class_id or not isinstance(exams, list):
        raise BadRequest("需要 class_id 与 exams 数组", code="bad_exams")
    saved = 0
    for item in exams:
        db.execute(
            "INSERT INTO analysis_exams (id, class_id, student_id, exam_on, score, full_score, subject, note, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                uuid.uuid4().hex, class_id, str(item.get("student_id") or ""), str(item.get("exam_on") or ""),
                float(item.get("score") or 0), _number(item, "full_score", 100.0),
                str(item.get("subject") or ""), str(item.get("note") or "")[:200], now_iso(),
            ),
        )
        saved += 1
    return {"saved": saved, "class_id": class_id}


@router.post("/analysis/exam-papers")
def import_exam_paper(payload: dict, settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    """导入一次大考/段考的完整数据：试卷头 + 逐题满分/知识点 + 学生总分排名 + 逐题得分。"""
    class_id = str(payload.get("class_id") or "")
    if not class_id:
        raise BadRequest("需要 class_id", code="bad_exam_paper")
    _guard_class(db, settings, class_id)
    name = str(payload.get("name") or "")
    exam_on = str(payload.get("exam_on") or "")
    if not name or not exam_on:
        raise BadRequest("需要考试名称 name 与考试日期 exam_on", code="bad_exam_paper")
    paper_id = uuid.uuid4().hex
    stamp = now_iso()
    db.execute(
        "INSERT INTO exam_papers (id, class_id, name, subject, exam_on, full_score, grade_count, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            paper_id, class_id, name, str(payload.get("subject") or ""), exam_on,
            _number(payload, "full_score", 100.0), int(payload.get("grade_count") or 0), stamp,
        ),
    )
    questions = payload.get("questions") or []
    q_count = 0
    for index, q in enumerate(questions, start=1):
        kp_ids = q.get("kp_ids") or []
        if isinstance(kp_ids, str):
            kp_ids = [part.strip() for part in kp_ids.split(",") if part.strip()]
        db.execute(
            "INSERT INTO exam_paper_questions (id, paper_id, question_no, full_score, kp_ids, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (
                uuid.uuid4().hex, paper_id, str(q.get("question_no") or f"T{index}"),
                float(q.get("full_score") or 0), json.dumps([str(value) for value in kp_ids], ensure_ascii=False), stamp,
            ),
        )
        q_count += 1
    scores = payload.get("scores") or []
    saved = 0
    for item in scores:
        student_id = str(item.get("student_id") or "")
        if not student_id:
            continue
        db.execute(
            "INSERT INTO exam_scores (id, paper_id, student_id, total_score, class_rank, grade_rank, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(paper_id, student_id) DO UPDATE SET total_score=excluded.total_score, class_rank=excluded.class_rank, grade_rank=excluded.grade_rank",
            (
                uuid.uuid4().hex, paper_id, student_id, float(item.get("total_score") or 0),
                item.get("class_rank"), item.get("grade_rank"), stamp,
            ),
        )
        for qs in (item.get("question_scores") or []):
            db.execute(
                "INSERT INTO exam_question_scores (id, paper_id, student_id, question_no, score, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(paper_id, student_id, question_no) DO UPDATE SET score=excluded.score",
                (
                    uuid.uuid4().hex, paper_id, student_id, str(qs.get("question_no") or ""),
                    float(qs.get("score") or 0), stamp,
                ),
            )
        saved += 1
    return {"paper_id": paper_id, "class_id": class_id, "students": saved, "questions": q_count}


@router.post("/analysis/exam-papers/parse-file")
def parse_exam_paper_file(payload: dict, settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    """把成绩表图片/Excel/CSV/Word/PDF 解析为可核对的导入预览，不写入考试数据。"""
    class_id = str(payload.get("class_id") or "")
    if class_id:
        _guard_class(db, settings, class_id)
    from .score_sheet_import import parse_score_sheet
    return parse_score_sheet(settings, payload.get("name", ""), payload.get("content_base64", ""))


@router.get("/analysis/exam-papers")
def list_exam_papers(class_id: str = Query(default=""), settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    sql = "SELECT * FROM exam_papers"
    params: list = []
    if class_id:
        _guard_class(db, settings, class_id, head_only=True)
        sql += " WHERE class_id = ?"
        params.append(class_id)
    sql += " ORDER BY exam_on DESC"
    rows = db.query(sql, params)
    return {"items": [
        {
            "id": str(r["id"]), "class_id": str(r["class_id"]), "name": str(r["name"]),
            "subject": str(r["subject"]), "exam_on": str(r["exam_on"]),
            "full_score": float(r["full_score"]), "grade_count": int(r["grade_count"] or 0),
        }
        for r in rows
    ]}


@router.get("/analysis/exam-papers/{paper_id}/stats")
def exam_class_stats(paper_id: str, settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    stats = score_statistics.class_exam_stats(db, paper_id)
    if stats is None:
        raise NotFound("试卷")
    _guard_class(db, settings, str(stats["paper"]["class_id"]), head_only=True)
    return stats


@router.get("/analysis/exam-papers/{paper_id}/students/{student_id}/stats")
def exam_student_stats(paper_id: str, student_id: str, settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    stats = score_statistics.student_exam_stats(db, paper_id, student_id)
    if stats is None:
        raise NotFound("学生成绩")
    _guard_class(db, settings, str(stats["paper"]["class_id"]), head_only=True)
    return stats


@router.get("/analysis/homework-stats")
def homework_class_stats(class_id: str = Query(...), subject: str = Query(default=""), settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    _guard_class(db, settings, class_id, head_only=True)
    return score_statistics.class_homework_stats(db, class_id, subject)


@router.get("/analysis/homework-stats/students/{student_id}")
def homework_student_stats(student_id: str, class_id: str = Query(...), subject: str = Query(default=""), settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    _guard_class(db, settings, class_id, head_only=True)
    return score_statistics.student_homework_stats(db, class_id, student_id, subject)


@router.post("/analysis/behaviors")
def import_behaviors(payload: dict, db: Database = Depends(get_db)) -> dict:
    class_id = str(payload.get("class_id") or "")
    rows = payload.get("rows") or []
    if not class_id or not isinstance(rows, list):
        raise BadRequest("需要 class_id 与 rows 数组", code="bad_behaviors")
    saved = 0
    for item in rows:
        db.execute(
            """INSERT INTO analysis_behaviors
                   (id, class_id, day, effective_minutes, planned_minutes, corrections_done, corrections_total,
                    second_correct_rate, tasks_done, tasks_planned, reviews, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                uuid.uuid4().hex, class_id, str(item.get("day") or ""),
                float(item.get("effective_minutes") or 0), float(item.get("planned_minutes") or 0),
                int(item.get("corrections_done") or 0), int(item.get("corrections_total") or 0),
                item.get("second_correct_rate"), int(item.get("tasks_done") or 0),
                int(item.get("tasks_planned") or 0), int(item.get("reviews") or 0), now_iso(),
            ),
        )
        saved += 1
    return {"saved": saved, "class_id": class_id}


@router.post("/analysis/surveys")
def import_surveys(payload: dict, db: Database = Depends(get_db)) -> dict:
    class_id = str(payload.get("class_id") or "")
    rows = payload.get("rows") or []
    if not class_id or not isinstance(rows, list):
        raise BadRequest("需要 class_id 与 rows 数组", code="bad_surveys")
    saved = 0
    for item in rows:
        db.execute(
            "INSERT INTO analysis_surveys (id, class_id, scale, item_scores, alpha, taken_at, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                uuid.uuid4().hex, class_id, str(item.get("scale") or ""),
                json.dumps(item.get("item_scores") or [], ensure_ascii=False),
                item.get("alpha"), str(item.get("taken_at") or now_iso()), now_iso(),
            ),
        )
        saved += 1
    return {"saved": saved, "class_id": class_id}


@router.post("/analysis/survey-rounds")
def create_survey_round(payload: dict, settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    """教师发起一次学生自陈量表轮次（学期初/期末），生成学生端量表链接。"""
    class_id = str(payload.get("class_id") or "")
    if not class_id:
        raise BadRequest("需要 class_id", code="bad_class")
    _guard_class(db, settings, class_id, head_only=True)
    name = str(payload.get("name") or "").strip() or "学情自评"
    term = str(payload.get("term") or "").strip()
    from app.domain.teaching.homework_delivery_portal import portal_url
    base, _local = portal_url(settings, db)
    token = secrets.token_urlsafe(32)
    round_id = uuid.uuid4().hex
    db.execute(
        "INSERT INTO analysis_survey_rounds (id, class_id, name, term, token, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (round_id, class_id, name, term, token, now_iso()),
    )
    return {"id": round_id, "class_id": class_id, "name": name, "term": term,
            "token": token, "url": base + "survey/" + token}


@router.get("/analysis/survey-rounds")
def list_survey_rounds(class_id: str = Query(...), settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    rows = db.query(
        "SELECT id, name, term, token, created_at FROM analysis_survey_rounds WHERE class_id = ? ORDER BY created_at DESC, id DESC",
        (class_id,),
    )
    total = db.scalar("SELECT COUNT(*) FROM class_edu_students WHERE class_id = ? AND deleted_at IS NULL", (class_id,)) or 0
    from app.domain.teaching.homework_delivery_portal import portal_url
    base, _local = portal_url(settings, db)
    items = []
    for row in rows:
        filled = db.scalar(
            "SELECT COUNT(DISTINCT student_id) FROM analysis_surveys WHERE class_id = ? AND survey_round = ? AND source = 'student'",
            (class_id, row["id"]),
        ) or 0
        items.append({"id": row["id"], "name": row["name"], "term": row["term"], "token": row["token"],
                      "created_at": row["created_at"], "url": base + "survey/" + row["token"],
                      "filled": filled, "total": total})
    return {"items": items}


@router.post("/analysis/kp-graph")
def import_kp_graph(payload: dict, db: Database = Depends(get_db)) -> dict:
    edges = payload.get("edges") or []
    saved = 0
    for item in edges:
        kp_id = str(item.get("kp_id") or "").strip()
        prereq = str(item.get("prereq_kp_id") or "").strip()
        if not kp_id or not prereq:
            continue
        db.execute("INSERT OR IGNORE INTO analysis_kp_graph (kp_id, prereq_kp_id) VALUES (?, ?)", (kp_id, prereq))
        saved += 1
    return {"saved": saved}


@router.post("/analysis/snapshots")
def save_snapshot(payload: dict, settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    class_id = str(payload.get("class_id") or "")
    if not class_id:
        raise BadRequest("需要 class_id", code="bad_class")
    # 班级级 + 学生级快照都写：学生视图按 student_id 过滤快照。
    return six_dimension.save_snapshots(
        db, class_id, period=str(payload.get("period") or ""), timezone=settings.timezone
    )


@router.get("/analysis/classes/{class_id}/target")
def get_analysis_target(class_id: str, db: Database = Depends(get_db)) -> dict:
    row = db.query_one("SELECT target_score FROM analysis_targets WHERE class_id = ?", (class_id,))
    return {"class_id": class_id, "target_score": float(row["target_score"]) if row else None}


@router.post("/analysis/classes/{class_id}/target")
def save_analysis_target(class_id: str, payload: dict, db: Database = Depends(get_db)) -> dict:
    score = _number(payload, "target_score", 85.0, minimum=0.0, maximum=100.0)
    db.execute(
        "INSERT INTO analysis_targets (class_id, target_score, updated_at) VALUES (?, ?, ?) "
        "ON CONFLICT(class_id) DO UPDATE SET target_score = excluded.target_score, updated_at = excluded.updated_at",
        (class_id, score, now_iso()),
    )
    return {"class_id": class_id, "target_score": score}


@router.patch("/homework/sets/{set_id}/questions/{question_no}", dependencies=[Depends(_school_paper_scope)])
def update_question_tags(set_id: str, question_no: int, payload: dict, db: Database = Depends(get_db)) -> dict:
    return homework_set.update_question_metadata(db, set_id, question_no, payload)


@router.get("/profile")
def teacher_profile(settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    """当前登录教师的画像：地区、学制、学科、班级、教材、渠道、任职关系。"""
    if not settings.center_url:
        return {"assignments": [], "classes": [], "subjects": []}
    data = _center_profile(settings,True)
    if not data:
        raise AppError(502, "profile_unreachable", "读取教师画像失败：校内中心不可达")
    permissions.sync(db, data)
    return data


@router.post("/wecom/mapping/sync")
def sync_parent_mapping(db: Database = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict:
    """从企业微信家校通讯录自动同步学生↔家长映射。"""
    return parent_mapping.sync(db, settings)


@router.get("/settings/parent-channel")
def get_parent_channel(db: Database = Depends(get_db)) -> dict:
    return {
        "mode": state.get_meta(db, "parent_channel_mode") or "group",
        "wecom_group_webhook": state.get_meta(db, "wecom_group_webhook"),
        "dingtalk_group_webhook": state.get_meta(db, "dingtalk_group_webhook"),
        "dingtalk_group_secret": state.get_meta(db, "dingtalk_group_secret"),
    }


@router.put("/settings/parent-channel")
def save_parent_channel(payload: dict, db: Database = Depends(get_db)) -> dict:
    mode = str(payload.get("mode") or "group")
    if mode not in ("group", "school"):
        raise BadRequest("通知方式只能是 group 或 school", code="bad_mode")
    state.set_meta(db, "parent_channel_mode", mode)
    for key in ("wecom_group_webhook", "dingtalk_group_webhook", "dingtalk_group_secret"):
        if key in payload:
            state.set_meta(db, key, str(payload.get(key) or ""))
    return get_parent_channel(db)


@router.post("/class-edu/students/{student_id}/communication-draft")
def communication_draft(student_id: str, payload: dict, db: Database = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict:
    student = class_edu.get_student(db, student_id)
    _guard_class(db, settings, str(student["class_id"]))
    return parent_communication.draft(db, settings, student_id, str(payload.get("prompt") or ""))


@router.post("/writing/polish")
def writing_polish(payload: dict, settings: Settings = Depends(get_settings)) -> dict:
    return writing.polish(settings, str(payload.get("text") or ""), str(payload.get("style") or ""))


@router.get("/homework/sets/{set_id}/export", dependencies=[Depends(_school_paper_scope)])
def homework_export(set_id: str, db: Database = Depends(get_db), settings: Settings = Depends(get_settings)) -> Response:
    data = homework_set.get_set(db, set_id)
    class_row = db.query_one("SELECT name FROM org_classes WHERE id = ?", (data["class_id"],))
    payload, filename = homework_file.build_docx({
        "title": "试卷" if data["document_kind"]=="exam" else "作业",
        "class_name": str(class_row["name"]) if class_row else "",
        "subject": data["subject"],
        "scope": data["scope"],
        "extra_scope": data.get("extra_scope") or "",
        "questions": data.get("questions") or [],
        "read_figure": homework_file.figure_reader(db, settings),
    })
    return Response(content=payload, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": "attachment; filename=homework.docx; filename*=UTF-8''" + quote(filename)})


@router.get("/homework/sets/{set_id}/preview-pages", dependencies=[Depends(_school_paper_scope)])
def homework_preview_pages(
    set_id: str,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    data = homework_set.get_set(db, set_id)
    class_row = db.query_one("SELECT name FROM org_classes WHERE id = ?", (data["class_id"],))
    payload, filename = homework_file.build_docx({
        "title": "试卷" if data["document_kind"]=="exam" else "作业预览",
        "class_name": str(class_row["name"]) if class_row else "",
        "subject": data["subject"],
        "scope": data["scope"],
        "extra_scope": data.get("extra_scope") or "",
        "questions": data.get("questions") or [],
        "read_figure": homework_file.figure_reader(db, settings),
    })
    return {"count": preview_pdf.page_count(settings, filename=filename, body=payload)}


@router.get("/homework/sets/{set_id}/preview-pages/{page_no}", dependencies=[Depends(_school_paper_scope)])
def homework_preview_page(
    set_id: str,
    page_no: int,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    data = homework_set.get_set(db, set_id)
    class_row = db.query_one("SELECT name FROM org_classes WHERE id = ?", (data["class_id"],))
    payload, filename = homework_file.build_docx({
        "title": "试卷" if data["document_kind"]=="exam" else "作业预览",
        "class_name": str(class_row["name"]) if class_row else "",
        "subject": data["subject"],
        "scope": data["scope"],
        "extra_scope": data.get("extra_scope") or "",
        "questions": data.get("questions") or [],
        "read_figure": homework_file.figure_reader(db, settings),
    })
    image = preview_pdf.render_page(settings, filename=filename, body=payload, page_no=page_no)
    return Response(content=image, media_type="image/png", headers={"Cache-Control": "private, max-age=86400"})


def _save_analysis_rows(db: Database, student: dict, kind: str, rows: list[dict], month: str = "", author_account: str = "") -> int:
    class_id = str(student["class_id"])
    student_id = str(student["id"])
    stamp = now_iso()
    saved = 0
    for index, item in enumerate(rows):
        if kind == "exams":
            day = analysis_import.month_day(item.get("date") or item.get("exam_on"), month)
            db.execute(
                "INSERT INTO analysis_exams (id, class_id, student_id, exam_on, score, full_score, subject, note, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (uuid.uuid4().hex, class_id, student_id, day, float(item.get("score") or 0), _number(item, "full_score", 100.0), str(item.get("subject") or ""), "", stamp),
            )
        elif kind == "behaviors":
            day = analysis_import.month_day(item.get("date") or item.get("day"), month)
            db.execute(
                """INSERT INTO analysis_behaviors
                   (id, class_id, student_id, day, effective_minutes, planned_minutes, corrections_done, corrections_total,
                    second_correct_rate, tasks_done, tasks_planned, reviews, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (uuid.uuid4().hex, class_id, student_id, day, float(item.get("effective_minutes") or 0), float(item.get("planned_minutes") or 0),
                 int(item.get("corrections_done") or 0), int(item.get("corrections_total") or 0),
                 float(item["second_correct_rate"]) if item.get("second_correct_rate") not in (None, "") else None,
                 int(item.get("tasks_done") or 0), int(item.get("tasks_planned") or 0), int(item.get("reviews") or 0), stamp),
            )
        elif kind == "surveys":
            scores = item.get("scores") or item.get("item_scores") or []
            if isinstance(scores, str):
                scores = [float(part) for part in scores.replace("，", ",").split(",") if part.strip()]
            scores = [max(1.0, min(5.0, float(part))) for part in scores]
            scale = str(item.get("scale") or "").strip()
            scale = {"自我效能": "efficacy", "适应性归因": "attribution", "成长型思维": "mindset", "焦虑": "anxiety"}.get(scale, scale)
            if scale not in ("efficacy", "attribution", "mindset", "anxiety"):
                raise BadRequest("量表 scale 需为 efficacy/attribution/mindset/anxiety 之一", code="bad_scale")
            alpha = item.get("alpha")
            if alpha not in (None, ""):
                alpha = float(alpha)
                if alpha > 1:
                    alpha = alpha / 100.0
                alpha = max(0.0, min(1.0, alpha))
            db.execute(
                "INSERT INTO analysis_surveys (id, class_id, student_id, scale, item_scores, alpha, taken_at, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (uuid.uuid4().hex, class_id, student_id, scale, json.dumps(scores, ensure_ascii=False),
                 alpha, analysis_import.month_day(item.get("date") or item.get("taken_at"), month), stamp),
            )
        elif kind == "kp-graph":
            kp_id = str(item.get("kp_id") or "").strip()
            prereq = str(item.get("prereq_kp_id") or "").strip()
            if kp_id and prereq:
                db.execute("INSERT OR IGNORE INTO analysis_kp_graph (kp_id, prereq_kp_id) VALUES (?, ?)", (kp_id, prereq))
                saved += 1
            continue
        elif kind == "attempts":
            kp = item.get("kp_ids") or []
            if isinstance(kp, str):
                kp = [part.strip() for part in kp.replace("，", ",").split(",") if part.strip()]
            db.execute(
                """INSERT OR IGNORE INTO analysis_attempts
                   (id, student_id, class_id, set_id, question_no, question_id, kp_ids, bloom_level, solo_level,
                    scenario_type, correct, score, difficulty, time_spent_sec, is_valid, source, answered_at, created_at)
                   VALUES (?, ?, ?, '', ?, '', ?, ?, ?, ?, ?, ?, ?, ?, 1, 'manual', ?, ?)""",
                (uuid.uuid4().hex, student_id, class_id, index + 1, json.dumps([str(value) for value in kp], ensure_ascii=False),
                 item.get("bloom_level"), item.get("solo_level"), str(item.get("scenario_type") or ""),
                 1 if str(item.get("correct")).lower() in ("1", "对", "正确", "true") else 0,
                 None, int(item.get("difficulty") or 1), item.get("time_spent_sec") or None,
                 analysis_import.month_day(item.get("date"), month), stamp),
            )
        else:
            raise BadRequest("未知录入类型", code="bad_analysis_kind")
        saved += 1
    return saved


@router.get("/analysis/students/{student_id}/six-dimension")
def student_six_dimension(student_id: str, settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    student = class_edu.get_student(db, student_id)
    class_id = str(student["class_id"])
    profile = _center_profile(settings)
    if not _has_identity(db, profile):
        return six_dimension.report(db, class_id, student_id, timezone=settings.timezone)
    rows = permissions.assignments(db, profile, class_id)
    if any(row["role"] == "head_teacher" for row in rows):
        return six_dimension.report(db, class_id, student_id, timezone=settings.timezone)
    subject = next((row["subject"] for row in rows if row["subject"]), "")
    if not subject:
        from app.core.errors import Forbidden
        raise Forbidden("当前账号没有该班级的学情权限")
    return six_dimension.report(db, class_id, student_id, subject, timezone=settings.timezone)


@router.post("/analysis/students/{student_id}/manual")
def student_manual_entry(student_id: str, payload: dict, settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    student = class_edu.get_student(db, student_id)
    kind = str(payload.get("kind") or "")
    if kind == "surveys":
        _guard_class(db, settings, str(student["class_id"]), head_only=True)
    rows = payload.get("rows") or []
    if not isinstance(rows, list) or not rows:
        raise BadRequest("需要录入行", code="empty_rows")
    saved = _save_analysis_rows(db, student, kind, rows, str(payload.get("month") or ""))
    return {"saved": saved, "student_id": student_id, "kind": kind}


@router.post("/analysis/students/{student_id}/upload")
def student_upload(student_id: str, payload: dict, settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> dict:
    student = class_edu.get_student(db, student_id)
    filename = str(payload.get("filename") or "")
    try:
        content = base64.b64decode(str(payload.get("content") or ""))
    except ValueError as exc:
        raise BadRequest("文件内容不是有效的 base64", code="bad_file") from exc
    kind = str(payload.get("kind") or "")
    month = str(payload.get("month") or "")
    parsed_kind, rows = analysis_import.parse(filename, content)
    if parsed_kind == "surveys":
        _guard_class(db, settings, str(student["class_id"]), head_only=True)
    if kind and kind != parsed_kind:
        raise BadRequest("文件内容与所选类型不一致：" + parsed_kind, code="kind_mismatch")
    saved = _save_analysis_rows(db, student, parsed_kind, rows, month, settings.teacher_account)
    return {"saved": saved, "student_id": student_id, "kind": parsed_kind}


@router.get("/analysis/students/{student_id}/target")
def student_target(student_id: str, db: Database = Depends(get_db)) -> dict:
    row = db.query_one("SELECT target_score FROM analysis_student_targets WHERE student_id = ?", (student_id,))
    return {"student_id": student_id, "target_score": float(row["target_score"]) if row else None}


@router.post("/analysis/students/{student_id}/target")
def save_student_target(student_id: str, payload: dict, db: Database = Depends(get_db)) -> dict:
    score = _number(payload, "target_score", 85.0, minimum=0.0, maximum=100.0)
    db.execute(
        "INSERT INTO analysis_student_targets (student_id, target_score, updated_at) VALUES (?, ?, ?) "
        "ON CONFLICT(student_id) DO UPDATE SET target_score = excluded.target_score, updated_at = excluded.updated_at",
        (student_id, score, now_iso()),
    )
    return {"student_id": student_id, "target_score": score}


@router.post("/analysis/students/{student_id}/report")
def student_six_dimension_report(student_id: str, payload: dict | None = None, settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> Response:
    student = class_edu.get_student(db, student_id)
    _guard_class(db, settings, str(student["class_id"]), head_only=True)
    class_row = db.query_one("SELECT name FROM org_classes WHERE id = ?", (str(student["class_id"]),))
    report = six_dimension.report(db, str(student["class_id"]), student_id, timezone=settings.timezone)
    month = str((payload or {}).get("month") or now_iso()[:7])
    payload_bytes, filename = six_report.build(
        report,
        student_name=str(student.get("name") or ""),
        class_name=str(class_row["name"]) if class_row else "",
        month=month,
    )
    path = _report_file_path(settings, student_id, month)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload_bytes)
    base = "/api/analysis/students/" + student_id + "/report"
    return {"filename": filename, "month": month, "path": str(path),
            "download_url": base + "/file?month=" + month, "pages_url": base + "/pages?month=" + month}


@router.get("/analysis/students/{student_id}/report/file")
def student_saved_report(student_id: str, month: str = Query(default="", max_length=7), settings: Settings = Depends(get_settings), db: Database = Depends(get_db)) -> Response:
    student = class_edu.get_student(db, student_id)
    _guard_class(db, settings, str(student["class_id"]), head_only=True)
    class_row = db.query_one("SELECT name FROM org_classes WHERE id = ?", (str(student["class_id"]),))
    key = _report_month_key(month)
    path = _report_file_path(settings, student_id, key)
    if not path.exists():
        raise NotFound("该月六维报告")
    filename = "学生个体学情分析报告_" + key + ".docx"
    return Response(
        content=path.read_bytes(),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": "attachment; filename*=UTF-8''" + quote(filename)},
    )


@router.get("/analysis/students/{student_id}/report/pages")
def student_report_pages(student_id: str, month: str = Query(default="", max_length=7), db: Database = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict:
    student = class_edu.get_student(db, student_id)
    _guard_class(db, settings, str(student["class_id"]), head_only=True)
    path = _report_file_path(settings, student_id, _report_month_key(month))
    if not path.exists():
        raise NotFound("该月学情报告")
    return {"count": preview_pdf.page_count(settings, filename=path.name, body=path.read_bytes())}


@router.get("/analysis/students/{student_id}/report/pages/{page_no}")
def student_report_page(student_id: str, page_no: int, month: str = Query(default="", max_length=7), db: Database = Depends(get_db), settings: Settings = Depends(get_settings)) -> Response:
    student = class_edu.get_student(db, student_id)
    _guard_class(db, settings, str(student["class_id"]), head_only=True)
    path = _report_file_path(settings, student_id, _report_month_key(month))
    if not path.exists():
        raise NotFound("该月学情报告")
    image = preview_pdf.render_page(settings, filename=path.name, body=path.read_bytes(), page_no=page_no)
    return Response(content=image, media_type="image/png", headers={"Cache-Control": "private, max-age=86400"})


from . import homework_bank, homework_delivery_routes, homework_intake_routes, homework_processing_routes

from . import homework_exam_bank, homework_exam_imports

for homework_router in (homework_exam_bank.router, homework_exam_imports.router, homework_bank.router, homework_delivery_routes.router, homework_intake_routes.router, homework_processing_routes.router):
    router.include_router(homework_router)
