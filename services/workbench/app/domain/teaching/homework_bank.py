"""作业题库与不可变的试卷模板版本。个人题与模板保存在教师机，校级题由校内中心共享。"""
import hashlib
import json

from fastapi import APIRouter, Depends, Request, Response
from . import homework_figures

from app.api.deps import get_db, get_settings
from app.core.clock import now_iso
from app.core.config import Settings
from app.core.db import Database
from app.core.errors import AppError, BadRequest, Conflict, Unauthorized
from app.domain import state
from app.domain.homework_bank_queries import browse_page
from app.domain.teaching.homework_set import clean_questions

router = APIRouter(prefix="/homework", tags=["homework"])


def identity(db: Database = Depends(get_db), settings: Settings = Depends(get_settings)):
    if settings.center_url and not state.session(db, settings)["valid"]:
        raise Unauthorized("请先登录本校教师账号")
    who = state.identity(db, settings)
    if not who["account"] or not who["school_code"]:
        raise Unauthorized("请先登录本校教师账号")
    return who["school_code"], who["account"]


SCHOOL_SOURCE = "校级共享题库"


def _school_result(result):
    if result.ok and isinstance(result.data, dict):
        return result.data
    reason = result.error or "暂时无法连接校内中心"
    for status, code in ((401,"unauthorized"),(403,"forbidden"),(429,"rate_limited")):
        if reason == f"校内中心返回 {status}" or reason.endswith(f"（{code}）"):
            raise AppError(status, code, reason)
    if reason == "校内中心返回 404":
        raise AppError(503, "school_bank_unavailable", "校内中心尚未开通共享题库，暂时无法读取学校题目。可切换到个人题库，或联系学校管理员。")
    raise AppError(503, "school_bank_unavailable", "校内资料暂不可用：" + reason)


def _school_questions(center, token):
    # 检索只返回片段。先按教师权限列校内目录，再读取可见题库的完整正文。
    def read(path):
        result = center.get(path, token)
        if not result.ok and result.error in ("校内中心返回 502", "校内中心不可达：ConnectTimeout", "校内中心不可达：ConnectError"):
            result = center.get(path, token)
        return _school_result(result)

    docs = read("/api/kb/documents?corpus=school&limit=500").get("items")
    if not isinstance(docs, list):
        raise AppError(502, "school_bank_format", "校内资料目录格式不正确。")
    rows = {}
    for doc in docs:
        if (not isinstance(doc,dict) or doc.get("corpus")!="school" or doc.get("status")!="active"
                or doc.get("permission") not in ("school","public") or doc.get("source")!=SCHOOL_SOURCE):
            continue
        key = doc.get("id")
        if not isinstance(key,str) or not key.replace("-","").replace("_","").isalnum():
            raise AppError(502, "school_bank_format", "共享题库资料编号无效。")
        detail = read(f"/api/kb/documents/{key}/read")
        if detail.get("id")!=key or detail.get("zone")!="school":
            raise AppError(502, "school_bank_format", "共享题库与校内资料不一致。")
        try:
            data = json.loads(detail["body"])
            subject, grade = data["subject"], data.get("grade","")
            if not isinstance(subject,str) or not subject.strip() or not isinstance(grade,str):
                raise ValueError
            questions = clean_questions(data["questions"])
        except (ValueError, KeyError, TypeError, BadRequest) as exc:
            raise AppError(502, "school_bank_format", "校内共享题库缺少完整的学科或题目。") from exc
        for q in questions:
            rows.setdefault((subject,grade,q["stem"]), {**q, "subject":subject, "grade":grade, "pool":"school",
                "editable":False, "source":doc.get("title") or SCHOOL_SOURCE, "source_scope":str(data.get("scope") or "")})
    return rows


def school_call(request, db, settings, payload=None, *, importing=False, query=None, suffix=""):
    session = state.session(db, settings)
    if not session["valid"]:
        raise Unauthorized("使用校级题库需要有效的校内登录")
    center, token = request.app.state.center, session["token"]
    # 全部题库分页时只在同一次教师请求内复用目录，避免跨账号或跨请求缓存。
    cache = getattr(request, "state", None)
    entries = getattr(cache, "school_questions", None)
    if entries is None:
        entries = _school_questions(center, token)
        if cache is not None:
            cache.school_questions = entries
    if payload is not None:
        subject, grade = payload["subject"], payload["grade"]
        if payload.get("previous"):
            raise BadRequest("校内共享题目由资料中心审核，不能直接修改。")
        unique = {q["stem"]:q for q in payload["questions"] if (subject,grade,q["stem"]) not in entries}
        result = {"saved":0,"duplicates":len(payload["questions"])-len(unique),"submitted":len(unique)}
        if unique:
            topic = payload.get("scope") or next(iter(unique.values())).get("knowledge_point") or ""
            content = {"subject":subject,"grade":grade,"scope":topic,"questions":list(unique.values())}
            title = " · ".join(filter(None,[SCHOOL_SOURCE,grade+subject,topic,f"{len(unique)} 题"]))
            receipt = _school_result(center.post("/api/kb/submissions", token, json={
                "corpus":"school","source":SCHOOL_SOURCE,"title":title[:200],"body":json.dumps(content,ensure_ascii=False)}))
            if not receipt.get("id") or receipt.get("status")!="pending":
                raise AppError(502,"school_submission_unknown","未收到校内资料审核回执，请在资料中心核对投稿。")
        return result
    rows = list(entries.values())
    if suffix == "/candidates":
        return {"items":[q for q in rows if q["subject"]==query["subject"]], "next_after":None}
    if suffix != "/browse":
        return {"items":rows}
    snapshot = Database(":memory:")
    try:
        snapshot.execute("CREATE TABLE shared(subject TEXT, grade TEXT, stem TEXT, answer TEXT, question TEXT)")
        with snapshot.transaction() as conn:
            conn.executemany("INSERT INTO shared VALUES(?,?,?,?,?)", (
                (q["subject"],q["grade"],q["stem"],q["answer"],json.dumps(q,ensure_ascii=False)) for q in rows))
        return browse_page(snapshot, "shared", "1=1", (), **query)
    finally:
        snapshot.close()


@router.get("/figures/{key}")
def teacher_figure(key:str, request:Request, account=Depends(identity),db=Depends(get_db),settings=Depends(get_settings)):
    png=homework_figures.get(db,account,key,request.app.state.center,state.session(db,settings)["token"],preview=True)
    return Response(png,media_type="image/png")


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


def import_private(conn, account, subject, grade, questions, source_scope=""):
    if not isinstance(source_scope, str) or len(source_scope)>500:
        raise BadRequest("原卷范围应为 500 字以内的文字。")
    saved=0
    for q in questions:
        entry={**q,"source_scope":source_scope.strip()} if source_scope.strip() else q
        saved+=conn.execute("""INSERT INTO homework_private_questions(school,owner,subject,grade,stem,answer,question)
            SELECT ?,?,?,?,?,?,? WHERE NOT EXISTS (SELECT 1 FROM homework_private_questions
            WHERE school=? AND owner=? AND subject=? AND stem=?)""",
            (*account,subject,grade,q["stem"],q["answer"],json.dumps(entry,ensure_ascii=False),*account,subject,q["stem"])).rowcount
        if q.get("figure_id"):
            conn.execute("""UPDATE homework_private_questions SET question=json_set(question,'$.figure_id',?)
                WHERE school=? AND owner=? AND subject=? AND stem=? AND answer=? AND COALESCE(json_extract(question,'$.figure_id'),'')=''""",
                (q["figure_id"],*account,subject,q["stem"],q["answer"]))
    return {"saved":saved,"duplicates":len(questions)-saved}


def save_questions_impl(payload: dict, request: Request, account, db: Database, settings: Settings) -> dict:
    """保存题目到个人/校级题库：路由与"回收历史套题"共用同一段逻辑。"""
    questions = clean_questions(payload.get("questions"))
    subject = str(payload.get("subject") or "").strip()
    grade = str(payload.get("grade") or "").strip()
    if not subject or len(subject) > 32 or len(grade) > 32:
        raise BadRequest("请填写学科，并检查学科、年级长度")
    for key in dict.fromkeys(q["figure_id"] for q in questions if q.get("figure_id")):
        op=homework_figures.share if payload.get("pool")=="school" else homework_figures.get
        op(db,account,key,request.app.state.center,state.session(db,settings)["token"])
    if payload.get("pool") == "school":
        return school_call(request, db, settings, {"subject": subject, "grade": grade, "questions": questions, "scope":str(payload.get("scope") or payload.get("source_scope") or "")[:500], "previous":payload.get("previous")},
                           importing=payload.get("import_only") is True)
    if payload.get("pool", "private") != "private":
        raise BadRequest("请选择个人或校级题库")
    with db.transaction() as conn:
        if payload.get("import_only") is True:
            return import_private(conn,account,subject,grade,questions,payload.get("source_scope",""))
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


@router.post("/bank")
def save_questions(payload: dict, request: Request, account=Depends(identity), db: Database = Depends(get_db),
                   settings: Settings = Depends(get_settings)):
    return save_questions_impl(payload, request, account, db, settings)


@router.get("/bank/completed-sets")
def completed_sets(db: Database = Depends(get_db), settings: Settings = Depends(get_settings)):
    from .routes import _history_roles,_test_owner
    from .homework_set import desk_scope
    scope = desk_scope(_history_roles(db, settings))
    rows = db.query("""SELECT s.id,s.scope,s.subject,c.name AS class_name,c.grade AS grade
                       FROM homework_sets s JOIN org_classes c ON c.id=s.class_id WHERE s.status!='cancelled' AND (s.test_owner='' OR s.test_owner=?) AND c.deleted_at IS NULL
                       AND EXISTS(SELECT 1 FROM homework_submissions g WHERE g.set_id=s.id)
                       AND NOT EXISTS(SELECT 1 FROM homework_submissions g WHERE g.set_id=s.id AND g.grade_status<>'confirmed')
                       ORDER BY s.created_at DESC""",(_test_owner(db,settings),))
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
    return save_questions_impl({"subject":completed["subject"],"grade":completed["grade"],"questions":questions},
                               request,account,db,settings)


@router.get("/templates")
def templates(account=Depends(identity), db: Database = Depends(get_db)):
    rows = db.query("""SELECT title, version, subject, questions, created_at FROM homework_templates
                       WHERE school=? AND owner=? ORDER BY title, version DESC""", account)
    return {"items": [{**r, "questions": json.loads(r["questions"])} for r in rows]}


@router.post("/templates")
def save_template(payload: dict, account=Depends(identity), db: Database = Depends(get_db)):
    questions = clean_questions(payload.get("questions"))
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
