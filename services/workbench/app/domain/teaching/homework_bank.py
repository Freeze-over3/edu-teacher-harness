"""作业题库与不可变的试卷模板版本。个人题与模板保存在教师机，校级题由校内中心共享。"""
import hashlib
import json

from fastapi import APIRouter, Depends, Request

from app.api.deps import get_db, get_settings
from app.core.clock import now_iso
from app.core.config import Settings
from app.core.db import Database
from app.core.errors import AppError, BadRequest, Conflict, Unauthorized
from app.domain import state
from app.domain.teaching.homework_set import _clean_questions

router = APIRouter(prefix="/homework", tags=["homework"])


def identity(db: Database = Depends(get_db), settings: Settings = Depends(get_settings)):
    who = state.identity(db, settings)
    if not who["account"] or not who["school_code"]:
        raise Unauthorized("请先登录本校教师账号")
    return who["school_code"], who["account"]


def school_call(request, db, settings, payload=None):
    token = state.session(db, settings)
    if not token["valid"]:
        raise Unauthorized("使用校级题库需要有效的校内登录")
    center = request.app.state.center
    path = "/api/homework/shared-questions"
    result = center.get(path, token["token"]) if payload is None else center.post(path, token["token"], json=payload)
    if not result.ok or not isinstance(result.data, dict):
        raise AppError(503, "school_bank_unavailable", result.error or "校级题库暂不可用")
    return result.data


@router.get("/bank")
def bank(request: Request, pool: str = "private", account=Depends(identity), db: Database = Depends(get_db),
         settings: Settings = Depends(get_settings)):
    if pool == "school":
        return school_call(request, db, settings)
    if pool != "private":
        raise BadRequest("请选择个人或校级题库")
    rows = db.query("SELECT subject, grade, question FROM homework_private_questions WHERE school=? AND owner=? ORDER BY subject, grade, stem", account)
    return {"items": [{**json.loads(r["question"]), "grade": r["grade"], "subject": r["subject"], "pool": pool,
                       "editable": True, "revision": hashlib.sha256(r["question"].encode()).hexdigest()} for r in rows]}


@router.post("/bank")
def save_questions(payload: dict, request: Request, account=Depends(identity), db: Database = Depends(get_db),
                   settings: Settings = Depends(get_settings)):
    questions = _clean_questions(payload.get("questions"))
    subject = str(payload.get("subject") or "").strip()
    grade = str(payload.get("grade") or "").strip()
    if not subject or len(subject) > 32 or len(grade) > 32:
        raise BadRequest("请填写学科，并检查学科、年级长度")
    if payload.get("pool") == "school":
        return school_call(request, db, settings, {"subject": subject, "grade": grade, "questions": questions, "previous":payload.get("previous")})
    if payload.get("pool", "private") != "private":
        raise BadRequest("请选择个人或校级题库")
    with db.transaction() as conn:
        previous = payload.get("previous")
        if previous is not None:
            if not isinstance(previous, dict) or len(questions) != 1:
                raise BadRequest("请选择一道题进行编辑")
            old = tuple(str(previous.get(k) or "") for k in ("subject","grade","stem","answer"))
            where = "school=? AND owner=? AND subject=? AND grade=? AND stem=? AND answer=?"
            row = conn.execute("SELECT question FROM homework_private_questions WHERE " + where, (*account, *old)).fetchone()
            if not row or hashlib.sha256(row[0].encode()).hexdigest() != previous.get("revision"):
                raise Conflict("题目已变化，请刷新后再编辑")
            new = (subject, grade, questions[0]["stem"], questions[0]["answer"])
            if old != new and conn.execute("SELECT 1 FROM homework_private_questions WHERE " + where, (*account, *new)).fetchone():
                raise Conflict("库中已存在相同题干和答案")
            conn.execute("DELETE FROM homework_private_questions WHERE " + where, (*account, *old))
        for q in questions:
            conn.execute("""INSERT INTO homework_private_questions (school,owner,subject,grade,stem,answer,question)
                         VALUES (?,?,?,?,?,?,?) ON CONFLICT(school,owner,subject,grade,stem,answer) DO UPDATE SET question=excluded.question""",
                         (*account, subject, grade, q["stem"], q["answer"], json.dumps(q, ensure_ascii=False)))
    return {"saved": len(questions)}


@router.get("/bank/completed-sets")
def completed_sets(db: Database = Depends(get_db), settings: Settings = Depends(get_settings)):
    from .routes import _homework_roles
    from .homework_set import desk_scope
    scope = desk_scope(_homework_roles(db, settings))
    rows = db.query("""SELECT s.id,s.scope,s.subject,c.name AS class_name,c.grade AS grade
                       FROM homework_sets s JOIN org_classes c ON c.id=s.class_id WHERE c.deleted_at IS NULL
                       AND EXISTS(SELECT 1 FROM homework_submissions g WHERE g.set_id=s.id)
                       AND NOT EXISTS(SELECT 1 FROM homework_submissions g WHERE g.set_id=s.id AND g.grade_status<>'confirmed')
                       ORDER BY s.created_at DESC""")
    return {"items": [r for r in rows if (r["class_name"],r["subject"]) in scope or (r["class_name"],"") in scope]}


@router.post("/bank/completed-sets/{set_id}")
def recover_set(set_id: str, request: Request, account=Depends(identity), db: Database = Depends(get_db),
                settings: Settings = Depends(get_settings)):
    from .homework_set import get_set
    completed = next((r for r in completed_sets(db,settings)["items"] if r["id"] == set_id),None)
    if not completed:
        raise BadRequest("请选择任教范围内已完成批改和复核的套题")
    questions = get_set(db,set_id)["questions"]
    for q in questions:
        if not q.get("source"):
            q["source"] = (completed["scope"] or "历史套题")[:300]
    return save_questions({"subject":completed["subject"],"grade":completed["grade"],"questions":questions},
                          request,account,db,settings)


@router.get("/templates")
def templates(account=Depends(identity), db: Database = Depends(get_db)):
    rows = db.query("""SELECT title, version, subject, questions, created_at FROM homework_templates
                       WHERE school=? AND owner=? ORDER BY title, version DESC""", account)
    return {"items": [{**r, "questions": json.loads(r["questions"])} for r in rows]}


@router.post("/templates")
def save_template(payload: dict, account=Depends(identity), db: Database = Depends(get_db)):
    questions = _clean_questions(payload.get("questions"))
    title = str(payload.get("title") or "").strip()
    subject = str(payload.get("subject") or "").strip()
    if not title or len(title) > 120 or len(subject) > 32:
        raise BadRequest("模板名称须在 1 至 120 字内，学科最多 32 字")
    with db.transaction() as conn:
        version = conn.execute("SELECT COALESCE(MAX(version),0) FROM homework_templates WHERE school=? AND owner=? AND title=?",
                               (*account, title)).fetchone()[0]
        if type(payload.get("expected_version", 0)) is not int or payload.get("expected_version", 0) != version:
            raise Conflict("模板版本已更新，请刷新后再保存")
        conn.execute("""INSERT INTO homework_templates(school,owner,title,version,subject,questions,created_at) VALUES(?,?,?,?,?,?,?)""",
                     (*account, title, version + 1, subject, json.dumps(questions, ensure_ascii=False), now_iso()))
    return {"title": title, "version": version + 1}
