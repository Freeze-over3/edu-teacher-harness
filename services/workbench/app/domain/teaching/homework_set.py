"""班级作业套题：草稿保存、确认与导出。

生成本身由 DSH 会话完成（模型按提示词产题），这里只做结构校验、持久化与导出。
不记录学生级对错，避免把敏感数据带进题库。
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import uuid
from dataclasses import replace
from datetime import date
from io import BytesIO

from app.core.clock import now_iso
from app.core.config import Settings
from app.core.db import Database
from app.core.errors import AppError, BadRequest, Conflict, NotFound
from app.domain import state
from . import homework_figures
from .homework_submission_mode import submission_mode, upload_questions
from app.domain.teaching import homework_channel, homework_delivery, parent_mapping

MAX_QUESTIONS = 60
DIFFICULTIES = ("easy", "medium", "hard", "mixed")


def _int_or_none(value) -> int | None:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if 1 <= number <= 6 else None


def _solo_or_none(value) -> int | None:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if 0 <= number <= 4 else None


def score_fields(item: dict) -> dict:
    raw = item.get("score", 1)
    try:
        score = float(1 if raw == "" else raw)
    except (TypeError, ValueError):
        raise BadRequest("单题分值须为正数") from None
    if isinstance(raw, bool) or not math.isfinite(score) or not 0 < score <= 10000 or round(score, 3) != score:
        raise BadRequest("单题分值须在 0 至 10000 之间，最多三位小数")
    tags = item.get("tags") or []
    if isinstance(tags, str):
        tags = re.split(r"[,，、;；]", tags)
    if not isinstance(tags, list) or any(not isinstance(t, str) for t in tags):
        raise BadRequest("标签应为文本或文本列表")
    tags = list(dict.fromkeys(t.strip() for t in tags if t.strip()))
    source = str(item.get("source") or "").strip()
    if len(tags) > 30 or any(len(t) > 80 for t in tags) or len(source) > 300:
        raise BadRequest("标签或来源过长")
    return {"score": score, "tags": tags, "source": source}


def clean_questions(raw: list, *, manual_entry=False) -> list[dict]:
    if not isinstance(raw, list) or not raw:
        raise BadRequest("题目不能为空", code="missing_questions")
    if len(raw) > MAX_QUESTIONS:
        raise BadRequest(f"单套最多 {MAX_QUESTIONS} 题", code="too_many_questions")
    cleaned: list[dict] = []
    for index, item in enumerate(raw, start=1):
        if not isinstance(item, dict):
            raise BadRequest("题目格式不正确", code="bad_question")
        stem = str(item.get("stem") or "").strip()
        answer = str(item.get("answer") or "").strip()
        mode = submission_mode(item)
        if not stem or (not answer and not manual_entry and mode=="upload"):
            raise BadRequest(f"第 {index} 题缺少题干或答案", code="incomplete_question")
        minutes = item.get("estimated_minutes")
        if minutes is not None and (type(minutes) is not int or not 1 <= minutes <= 120):
            raise BadRequest(f"第 {index} 题预计用时应为 1 到 120 分钟的整数")
        label = item.get("type") or "练习"
        if not isinstance(label,str) or not 1 <= len(label.strip()) <= 60 or item.get("custom_type") is True and not item.get("type"):
            raise BadRequest(f"第 {index} 题的题型名称须为1至60字")
        cleaned.append(
            {
                "no": index, "submission_mode": mode,
                **homework_figures.fields(item),
                **({"estimated_minutes": minutes} if minutes is not None else {}),
                **({"origin": item["origin"]} if item.get("origin") in ("ai", "bank") else {}),
                **({"custom_type": True} if item.get("custom_type") is True else {}),
                **score_fields(item),
                "stem": stem[:2000],
                "answer": answer[:1000],
                "explanation": str(item.get("explanation") or "")[:1000],
                "knowledge_point": str(item.get("knowledge_point") or "")[:120],
                "difficulty": str(item.get("difficulty") or "")[:16],
                "type": label,
                "kind": "subjective" if not answer or str(item.get("kind") or "").lower() == "subjective" else "objective",
                "bloom_level": _int_or_none(item.get("bloom_level")),
                "solo_level": _solo_or_none(item.get("solo_level")),
                "scenario_type": (str(item.get("scenario_type") or "") if str(item.get("scenario_type") or "") in ("常规", "新情境") else ""),
            }
        )
    return cleaned



def next_title(db, class_id, subject, kind, test_owner=""):
    if kind not in ("homework", "exam"):
        raise BadRequest("请选择作业或试卷。")
    klass = db.query_one("SELECT name,grade FROM org_classes WHERE id=? AND deleted_at IS NULL", (class_id,))
    if not klass:
        raise BadRequest("请选择发布班级。")
    grade = (klass["grade"] or "").strip()
    if not grade:
        match = re.search(r"[一二三四五六七八九十0-9]+年级", klass["name"])
        grade = match.group() if match else klass["name"]
    suffix = "试卷" if kind == "exam" else "作业"
    prefix = grade + subject.strip() + "第"
    rows = db.query("""SELECT DISTINCT s.id,s.scope FROM homework_sets s
        JOIN org_classes c ON c.id=s.class_id
        WHERE c.deleted_at IS NULL AND s.status!='cancelled' AND c.grade=? AND s.subject=? AND s.document_kind=?
        AND (s.test_owner='' OR s.test_owner=?) AND EXISTS
        (SELECT 1 FROM homework_deliveries d WHERE d.set_id=s.id AND d.status IN ('sent','recorded'))""",
        (klass["grade"],subject.strip(),kind,test_owner))
    # 旧的自定义标题不追溯编号；已发送的编号保留，删除测试尾号后可复用。
    used = {r["scope"] for r in rows}
    def numeral(n):
        digits = "零一二三四五六七八九"
        if n < 10:
            return digits[n]
        if n < 20:
            return "十" + (digits[n % 10] if n % 10 else "")
        if n < 100:
            return digits[n // 10] + "十" + (digits[n % 10] if n % 10 else "")
        return str(n)
    numbered = {r["scope"] for r in rows if r["scope"].startswith(prefix) and r["scope"].endswith("次"+suffix)}
    n = 1
    # 至少跨过已使用的最高编号，防止删除中间测试记录后与现有材料重名。
    for title in numbered:
        text = title[len(prefix):-len("次"+suffix)]
        number = int(text) if text.isdecimal() else next((i for i in range(1,100) if numeral(i)==text),0)
        n = max(n, number + 1)
    while prefix + numeral(n) + "次" + suffix in used:
        n += 1
    return {"title": prefix + numeral(n) + "次" + suffix, "class_id":class_id, "subject":subject, "document_kind":kind}

def save_set(db: Database, payload: dict, *, test_owner: str = "", settings=None) -> dict:
    kind = payload.get("document_kind", "homework")
    if kind not in ("exam", "homework"):
        raise BadRequest("请选择试卷或作业")
    explicit_title = "title" in payload
    title = payload.get("title") if explicit_title else payload.get("scope")
    if not isinstance(title,str) or not 1 <= len(title.strip()) <= 500:
        raise BadRequest("请填写作业或试卷名称，最多500字")
    content_scope = payload.get("extra_scope") or (payload.get("scope", "") if explicit_title else "")
    if not isinstance(content_scope,str) or len(content_scope)>500:
        raise BadRequest("教学内容最多500字")
    questions = clean_questions(payload.get("questions"), manual_entry=kind == "homework" and payload.get("manual_entry") is True)
    keys = {q["figure_id"] for q in questions if q.get("figure_id")}
    if keys:
        from app.core.config import load_settings
        from app.domain.center import Center
        from .homework_bank import identity
        cfg=settings or load_settings()
        account=identity(db,cfg)
        for key in keys:
            homework_figures.get(db,account,key,Center(cfg),state.session(db,cfg)["token"])
    difficulty = str(payload.get("difficulty") or "mixed")
    if difficulty not in DIFFICULTIES:
        raise BadRequest("难度只能是 easy/medium/hard/mixed", code="bad_difficulty")
    due, late = homework_delivery.deadline_values(payload.get("due_at"),payload.get("allow_late"))
    if test_owner:
        try:
            request_id = uuid.UUID(str(payload.get("request_id")))
        except ValueError:
            raise BadRequest("本机测试发布缺少有效的请求标识") from None
        set_id = uuid.uuid5(uuid.NAMESPACE_URL, f"homework-local-test:{test_owner}:{request_id}").hex
    else:
        key = str(payload.get("idempotency_key") or "").strip()
        set_id = uuid.uuid5(uuid.NAMESPACE_URL, "edu-homework-set:" + key).hex if key else uuid.uuid4().hex
    stamp = now_iso()
    class_id = str(payload.get("class_id") or "")[:64]
    student_id = str(payload.get("student_id") or "")[:64]
    content = (class_id, student_id, str(payload.get("subject") or "")[:32], title,
               content_scope, str(payload.get("layer") or "")[:16], difficulty,
               len(questions), json.dumps(questions,ensure_ascii=False), due, late, kind)
    if test_owner:
        signature = hashlib.sha256(json.dumps(content,ensure_ascii=False).encode()).hexdigest()
        existing = db.scalar("SELECT receipt FROM homework_deliveries WHERE set_id=? AND channel='local_test'", (set_id,))
        if existing:
            if json.loads(existing).get("signature") != signature:
                raise Conflict("本次测试发布的内容已更改，请重新发布。")
            return get_set(db, set_id)
        if any(not q["answer"] for q in upload_questions(questions)):
            questions = prepare_reference_answers(db, settings, payload.get("subject", ""), questions)
            content = (*content[:8], json.dumps(questions, ensure_ascii=False), *content[9:])
    with db.transaction() as conn:
        inserted = conn.execute("""INSERT INTO homework_sets
            (id,class_id,student_id,subject,scope,extra_scope,layer,difficulty,question_count,questions,due_at,
             allow_late,document_kind,test_owner,created_at,updated_at,status)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'draft') ON CONFLICT(id) DO NOTHING""",
            (set_id,*content,test_owner,stamp,stamp)).rowcount
        if test_owner:
            if inserted:
                conn.execute("UPDATE homework_sets SET status='confirmed',confirmed_at=? WHERE id=?", (stamp,set_id))
                homework_delivery._assign(conn, {"id":set_id,"class_id":class_id,"student_id":student_id},stamp,due,late)
                conn.execute("""INSERT INTO homework_deliveries(id,set_id,class_id,channel,status,note,created_at,published_at,receipt)
                    VALUES(?,?,?,'local_test','recorded',?,?,?,?)""",
                    (uuid.uuid4().hex,set_id,class_id,"本机测试发布，未向学生或家长发送通知。",stamp,stamp,
                     json.dumps({"mode":"local_test","signature":signature})))
            else:
                row = conn.execute("SELECT receipt FROM homework_deliveries WHERE set_id=? AND channel='local_test'",(set_id,)).fetchone()
                if not row or json.loads(row[0]).get("signature") != signature:
                    raise Conflict("本次测试发布的内容已更改，请重新发布。")
    return get_set(db, set_id)


# A legacy receipt can predate assigned_at. A failed retry does not undo an earlier delivery.
_DELIVERY_STATE = """COALESCE((SELECT d.status FROM homework_deliveries d WHERE d.set_id=s.id
    ORDER BY (d.status IN ('sent','partial','recorded')) DESC, d.created_at DESC, d.id DESC LIMIT 1),'')"""


def get_set(db: Database, set_id: str) -> dict:
    row = db.query_one(f"""SELECT s.*, c.name AS class_name, {_DELIVERY_STATE} AS delivery_state
        FROM homework_sets s LEFT JOIN org_classes c ON c.id=s.class_id WHERE s.id=?""", (set_id,))
    if row is None:
        raise NotFound("作业套题")
    return _view(dict(row),db)


def homework_from_exam(db: Database, exam_id: str) -> dict:
    exam = get_set(db, exam_id)
    homework_delivery.require_real(exam)
    if exam["document_kind"] != "exam" or exam["status"] != "confirmed":
        raise BadRequest("请先确认生成试卷")
    stamp = now_iso()
    db.execute("""INSERT INTO homework_sets
        (id,class_id,student_id,subject,scope,extra_scope,layer,difficulty,question_count,questions,status,created_at,updated_at,source_exam_id)
        SELECT ?,class_id,student_id,subject,scope,extra_scope,layer,difficulty,question_count,questions,'draft',?,?,id
        FROM homework_sets WHERE id=? ON CONFLICT(source_exam_id) WHERE source_exam_id IS NOT NULL DO NOTHING""",
        (uuid.uuid4().hex,stamp,stamp,exam_id))
    return get_set(db,db.scalar("SELECT id FROM homework_sets WHERE source_exam_id=?",(exam_id,)))


def list_sets(db: Database, *, class_id: str = "", limit: int = 20, subject: str = "", test_owner: str = "") -> list[dict]:
    sql = "SELECT * FROM homework_sets"
    params: list[object] = [test_owner]
    where = ["document_kind='homework'", "status!='cancelled'", "(test_owner='' OR test_owner=?)"]
    if class_id:
        where.append("class_id = ?")
        params.append(class_id)
    if subject:
        where.append("subject = ?")
        params.append(subject)
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY created_at DESC LIMIT ?"
    params.append(max(1, min(limit, 100)))
    return [_view(dict(row),db) for row in db.query(sql, params)]


def desk_scope(assignments: list[dict]) -> set[tuple[str, str]]:
    today = date.today().isoformat()
    return {
        (row["class_name"], "" if row["role"] == "head_teacher" else row["subject"])
        for row in assignments if row["role"] in {"head_teacher", "subject_teacher"}
        and (not row.get("valid_from") or row["valid_from"] <= today)
        and (not row.get("valid_to") or row["valid_to"] >= today)
    }


def desk(db: Database, assignments: list[dict], kind: str = "homework", *, test_owner: str = "") -> dict:
    """最近 100 套及更早已发放的任教材料，每份提交只计一次。"""
    scope = desk_scope(assignments)
    if not scope and not test_owner:
        return {"items": []}
    values = ", ".join("(?, ?)" for _ in scope) or "(NULL,NULL)"
    rows = db.query(
        f"""WITH allowed(class_name, subject) AS (VALUES {values}),
                 visible AS (
                    SELECT s.*, c.name AS class_name, {_DELIVERY_STATE} AS delivery_state, CASE WHEN s.assigned_at!='' THEN
                       (SELECT COUNT(*) FROM homework_assigned_students a WHERE a.set_id=s.id)
                       ELSE COALESCE(NULLIF((SELECT COUNT(*) FROM class_edu_students st WHERE st.class_id=c.id AND st.deleted_at IS NULL),0),c.student_count) END AS class_size
                    FROM homework_sets s JOIN org_classes c ON c.id = s.class_id
                    WHERE c.deleted_at IS NULL AND s.status!='cancelled' AND s.document_kind=? AND (
                        (s.test_owner<>'' AND s.test_owner=?) OR s.test_owner='' AND EXISTS (
                        SELECT 1 FROM allowed a WHERE a.class_name = c.name
                        AND (a.subject = '' OR a.subject = s.subject)))),
                 recent AS (SELECT * FROM visible WHERE delivery_state IN ('sent','partial','recorded')
                    OR id IN (SELECT id FROM visible ORDER BY created_at DESC,id DESC LIMIT 100))
            SELECT r.*, (SELECT COUNT(*) FROM (
                 SELECT student_id FROM homework_submissions WHERE set_id=r.id UNION
                 SELECT student_id FROM homework_receipts WHERE set_id=r.id AND identity_verified=1 AND status NOT IN ('discarded','split','returned'))) AS received,
                SUM(CASE WHEN g.grade_status = 'submitted' THEN 1 ELSE 0 END) AS pending,
                SUM(CASE WHEN g.grade_status = 'graded' THEN 1 ELSE 0 END) AS reviewing,
                SUM(CASE WHEN g.grade_status = 'confirmed' THEN 1 ELSE 0 END) AS reviewed,
                SUM(CASE WHEN g.grade_status = 'confirmed' THEN g.total_score ELSE 0 END) AS reviewed_score,
                SUM(CASE WHEN g.grade_status = 'confirmed' THEN g.max_score ELSE 0 END) AS reviewed_max,
                SUM(CASE WHEN g.grade_status IN ('graded', 'confirmed')
                    AND strftime('%Y-%m', g.graded_at, 'localtime') = strftime('%Y-%m','now','localtime')
                    THEN 1 ELSE 0 END) AS month_graded
            FROM recent r LEFT JOIN homework_submissions g ON g.set_id = r.id
            GROUP BY r.id ORDER BY r.created_at DESC, r.id DESC""",
        [part for pair in scope for part in pair] + [kind,test_owner],
    )
    fields = ("class_name", "class_size", "received", "pending", "reviewing", "reviewed", "reviewed_score", "reviewed_max", "month_graded")
    return {"items": [{**_view(row,db), **{key: row[key] for key in fields}} for row in rows]}


def confirm_set(db: Database, set_id: str) -> dict:
    stamp = now_iso()
    # 乐观锁：仅当还不是 confirmed 时才推进，避免并发双击重复确认。
    updated = db.execute(
        "UPDATE homework_sets SET status = 'confirmed', confirmed_at = ?, updated_at = ? WHERE id = ? AND status = 'draft'",
        (stamp, stamp, set_id),
    )
    if not updated:
        row = db.query_one("SELECT id,status FROM homework_sets WHERE id = ?", (set_id,))
        if row is None:
            raise NotFound("作业套题")
        if row["status"] == "cancelled":
            raise Conflict("本次发布已撤销，不能再次确认或发布，请新建作业或试卷。", code="publication_cancelled")
        raise Conflict("这套题已确认", code="already_confirmed")
    return get_set(db, set_id)


def cancel_set(db: Database, set_id: str) -> dict:
    """只撤销本机发布事实和学生入口，保留原投递、答卷与评分。"""
    with db.transaction() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT status FROM homework_sets WHERE id=?", (set_id,)).fetchone()
        if row is None:
            raise NotFound("作业或试卷")
        if row["status"] != "cancelled":
            if conn.execute("SELECT 1 FROM homework_deliveries WHERE set_id=? AND status='sending' LIMIT 1",(set_id,)).fetchone():
                raise Conflict("正在发送，请等待渠道返回结果后再撤销。",code="publication_sending")
            conn.execute("UPDATE homework_sets SET status='cancelled',updated_at=? WHERE id=?",(now_iso(),set_id))
        external = sorted({r[0] for r in conn.execute("""SELECT channel FROM homework_deliveries WHERE set_id=?
            AND status IN ('sent','partial','unknown') AND channel NOT IN ('local_test','manual','class_screen','student_portal')""",(set_id,))})
    note = "已撤销本工作台的发布，学生入口已关闭，回收和统计已下架；答卷和评分保留供教师追溯。"
    if external:
        note += "已发送或送达情况不明的外部通知不会自动消失，请在原渠道核实并另行撤回。"
    return {"id":set_id,"status":"cancelled","cancelled":True,"note":note,"external_channels":external,
            "external_retraction_required":bool(external)}


def update_question_metadata(db: Database, set_id: str, question_no: int, payload: dict) -> dict:
    """教师抽审：修改单题的 bloom/SOLO/情境标注；已确认套题不允许改。"""
    data = get_set(db, set_id)
    if data["status"] != "draft":
        raise Conflict("套题已确认，不能再改题目标注", code="already_confirmed")
    questions = data["questions"]
    target = next((item for item in questions if int(item["no"]) == int(question_no)), None)
    if target is None:
        raise NotFound("题目")
    if "bloom_level" in payload:
        value = payload.get("bloom_level")
        target["bloom_level"] = None if value in (None, "") else _int_or_none(value)
    if "solo_level" in payload:
        value = payload.get("solo_level")
        target["solo_level"] = None if value in (None, "") else _solo_or_none(value)
    if "scenario_type" in payload:
        value = str(payload.get("scenario_type") or "")
        target["scenario_type"] = value if value in ("常规", "新情境") else ""
    db.execute(
        "UPDATE homework_sets SET questions = ?, updated_at = ? WHERE id = ?",
        (json.dumps(questions, ensure_ascii=False), now_iso(), set_id),
    )
    return {"set_id": set_id, "question": target}


def prepare_reference_answers(db, settings, subject, questions):
    from .homework_generation import complete_reference_answers
    session = state.session(db, settings)
    return complete_reference_answers(settings, session["token"] if session["valid"] else "", subject, questions)


def complete_published_answers(db, settings, paper):
    if paper["document_kind"] not in ("homework","exam") or paper["delivery_state"] not in ("sent", "partial", "recorded"):
        raise AppError(409, "homework_not_sent", "请选择已发布作业")
    missing = {q["no"]: q for q in upload_questions(paper["questions"]) if not (q.get("answer") or "").strip()}
    if not missing:
        return paper
    generated = prepare_reference_answers(db, settings, paper["subject"], [dict(q, answer="") for q in missing.values()])
    by_no = {q["no"]: q for q in generated}
    with db.transaction() as conn:
        original = conn.execute("SELECT questions FROM homework_sets WHERE id=?", (paper["id"],)).fetchone()[0]
        questions = json.loads(original)
        changed = False
        for q in questions:
            if (q.get("answer") or "").strip() or q["no"] not in missing:
                continue
            if {**q,"submission_mode":submission_mode(q)} != missing.get(q["no"]):
                raise Conflict("作业内容已经更改，请重新补全参考答案")
            result = by_no[q["no"]]
            q.update(answer=result["answer"], kind=result["kind"])
            changed = True
        if changed and not conn.execute("UPDATE homework_sets SET questions=?,updated_at=? WHERE id=? AND questions=?",
                (json.dumps(questions, ensure_ascii=False), now_iso(), paper["id"], original)).rowcount:
            raise Conflict("参考答案已更新，请刷新后重试")
    return get_set(db, paper["id"])


def update_reference_answers(db, set_id, changes):
    if not isinstance(changes, list) or not 1 <= len(changes) <= MAX_QUESTIONS:
        raise BadRequest("请选择要修改参考答案的题目")
    with db.transaction() as conn:
        original = conn.execute("SELECT questions FROM homework_sets WHERE id=?", (set_id,)).fetchone()[0]
        questions = json.loads(original)
        by_no = {q["no"]: q for q in questions}
        for change in changes:
            if not isinstance(change, dict) or type(change.get("no")) is not int:
                raise BadRequest("题号无效")
            q = by_no.pop(change["no"], None)
            answer = change.get("answer")
            if q is None or not isinstance(answer, str) or not 1 <= len(answer.strip()) <= 1000:
                raise BadRequest("请确认题号，并填写 1 到 1000 字的参考答案")
            if not isinstance(change.get("previous_answer"), str):
                raise BadRequest("缺少原参考答案，请重新打开作业")
            if (q.get("answer") or "") not in (change["previous_answer"], answer.strip()):
                raise Conflict(f"第 {q['no']} 题的答案已更新，请刷新后核对")
            q["answer"] = answer.strip()
        updated = conn.execute("UPDATE homework_sets SET questions=?,updated_at=? WHERE id=? AND questions=?",
                               (json.dumps(questions, ensure_ascii=False), now_iso(), set_id, original))
        if not updated.rowcount:
            raise Conflict("参考答案已更新，请刷新后核对")
    return get_set(db, set_id)


def publish_request(db, settings, set_id, payload):
    paper = get_set(db,set_id)
    homework_delivery.require_real(paper)
    if paper["status"] != "confirmed":
        raise Conflict("套题确认后才能发布", code="not_confirmed")
    if paper["document_kind"] == "homework" and any(not q["answer"] for q in upload_questions(paper["questions"])):
        before = db.scalar("SELECT questions FROM homework_sets WHERE id=?", (set_id,))
        questions = prepare_reference_answers(db, settings, paper["subject"], json.loads(before))
        if not db.execute("UPDATE homework_sets SET questions=?,updated_at=? WHERE id=? AND questions=?",
                          (json.dumps(questions, ensure_ascii=False), now_iso(), set_id, before)):
            raise Conflict("作业内容已更新，请重新发布")
    if payload.get("mode") == "class_screen":
        from app.domain.teaching.homework_delivery_portal import portal_url
        base, local = portal_url(settings, db)
        result = homework_delivery.publish_to_students(db, get_set(db, set_id), None, None, screen=True)
        screen_url = base + "#screen." + result.pop("screen_key")
        return {**result, "screen_url": screen_url, "local_only": local}
    options = dict(due_at=payload.get("due_at"), allow_late=payload.get("allow_late"))
    if "notify_parents" not in payload:
        return publish_set(db, settings, set_id, note=str(payload.get("note") or ""), channel_name=str(payload.get("channel") or ""),
                           mode=str(payload.get("mode") or ""), retry_key=payload.get("request_id",""), **options)
    notify = payload["notify_parents"]
    if type(notify) is not bool:
        raise BadRequest("请选择是否同时通知家长")
    paper = get_set(db, set_id)
    published = homework_delivery.publish_to_students(db, paper, options["due_at"], options["allow_late"])
    if not notify:
        return {**published, "parent_status":"off", "note":published["note"]+"未通知家长，可自行转发二维码或 Word。"}
    mode = "school_file" if payload.get("mode") == "school_file" else ("personalized_parent" if paper["student_id"] else "class_parents")
    try:
        try:
            notice = publish_set(db, settings, set_id, channel_name="wecom_parent_app", mode=mode, **options)
        except BadRequest as missing:
            if missing.code != "missing_parent_mapping" or not settings.center_url:
                raise
            session = state.session(db, settings)
            parent_mapping.sync(db, replace(settings, token=session["token"] if session["valid"] else ""))
            notice = publish_set(db, settings, set_id, channel_name="wecom_parent_app", mode=mode, **options)
    except AppError as exc:
        reason = "这个班还没有绑定可接收通知的家长账号。可同步家长名单后重试，或自行转发二维码。" if exc.code=="missing_parent_mapping" else exc.message
        return {**published, "parent_status":exc.code, "note":published["note"]+"家长通知："+reason}
    return {**published, "parent_status":notice["status"], "note":published["note"]+"家长通知："+notice["note"]}


def publish_set(db: Database, settings: Settings, set_id: str, *, note: str = "", channel_name: str = "", mode: str = "", due_at=None, allow_late=None, retry_key="") -> dict:
    """发布作业：统一作业发给全班家长/班级群；个性化作业只发对应学生家长。"""
    data = get_set(db, set_id)
    homework_delivery.require_real(data)
    if data["status"] != "confirmed":
        raise Conflict("套题确认后才能发布", code="not_confirmed")
    session = state.session(db, settings)
    settings = replace(settings, token=session["token"] if session["valid"] else "")
    target = mode or ("personalized_parent" if data.get("student_id") else "class_parents")
    if target == "dingtalk_homework":
        bindings = os.getenv("EDU_DINGTALK_CLASS_MAP", "").strip()
        if bindings:
            try:
                mapping = json.loads(bindings)
            except ValueError:
                mapping = None
            if not isinstance(mapping, dict):
                raise BadRequest("班级对应表格式错误，请检查 EDU_DINGTALK_CLASS_MAP。")
            binding = mapping.get(data["class_id"])
            if not isinstance(binding, str) or not binding.strip():
                raise BadRequest("所选班级尚未绑定钉钉家校本。")
            settings = replace(settings, dingtalk_class_id=binding.strip())
        elif settings.dingtalk_class_id and settings.dingtalk_class_id != data["class_id"] and db.scalar(
            "SELECT COUNT(*) FROM org_classes WHERE deleted_at IS NULL"
        ) > 1:
            raise BadRequest("工作台有多个班级，请先绑定所选班级的钉钉家校本。")
        channel = homework_channel.get_channel(settings, "dingtalk_homework")
    elif target == "school_file":
        channel = homework_channel.get_channel(settings, "wecom_parent_file")
    elif target == "group":
        wecom_webhook = state.get_meta(db, "wecom_group_webhook").strip()
        dingtalk_webhook = state.get_meta(db, "dingtalk_group_webhook").strip()
        if wecom_webhook:
            channel = homework_channel.WeComChannel(wecom_webhook)
        elif dingtalk_webhook:
            channel = homework_channel.DingTalkRelayChannel(
                settings, dingtalk_webhook, state.get_meta(db, "dingtalk_group_secret").strip()
            )
        else:
            channel = homework_channel.get_channel(settings, "wecom")
    else:
        channel = homework_channel.get_channel(settings, channel_name)

    mappings = db.query(
        """SELECT student_id, student_name, parent_userid, is_subscribe FROM student_parent_map
            WHERE class_id = ? AND parent_userid != ''""",
        (data["class_id"],),
    )
    if data.get("student_id"):
        mappings = [row for row in mappings if str(row["student_id"]) == data["student_id"]]
    eligible = {s["id"] for s in homework_delivery.roster(db, data)}
    mappings = [r for r in mappings if r["student_id"] in eligible]
    if not data.get("student_id") and data.get("layer") in {"top","middle","bottom"}:
        raise BadRequest("分层作业缺少明确的发放名单")
    parent_userids = []
    unsubscribed = 0
    for row in mappings:
        parent_userid = str(row["parent_userid"])
        if parent_userid and parent_userid not in parent_userids:
            parent_userids.append(parent_userid)
            if not int(row["is_subscribe"] or 0):
                unsubscribed += 1
    if target in ("group", "dingtalk_homework"):
        pass
    elif channel.name != "manual" and not parent_userids:
        raise BadRequest("没有可用的家长映射，请先在作业页同步家长映射", code="missing_parent_mapping")
    class_row = db.query_one("SELECT name FROM org_classes WHERE id = ?", (data["class_id"],))
    delivery = {
        "id": uuid.uuid4().hex,
        "set_id": set_id,
        "class_id": data["class_id"],
        "class_name": str(class_row["name"]) if class_row else "",
        "subject": data["subject"],
        "scope": data["scope"],
        "question_count": data["question_count"],
        "document_kind": data["document_kind"],
        "title": f"{'试卷' if data['document_kind']=='exam' else '作业'}发放：{data['subject'] or ''} {data['scope'] or ''}".strip(),
        "questions": [{"no": item.get("no"), "stem": item.get("stem"), "score": item.get("score",1),
                       **({"figure_id": item["figure_id"]} if item.get("figure_id") else {})} for item in data.get("questions", [])],
        "extra_scope": data.get("extra_scope") or "",
        "layer": data.get("layer") or "",
        "channel": channel.name,
        "mode": target,
        "student_ids": [str(row["student_id"]) for row in mappings] if target != "group" else [],
        "parent_userids": parent_userids if target != "group" else [],
        "unsubscribed": unsubscribed,
        "note": (note or "")[:200],
    }
    due, _ = homework_delivery.deadline_values(data["due_at"] if due_at is None else due_at, allow_late)
    delivery["due_at"] = due
    delivery["message"] = homework_channel.build_message(delivery)
    has_figures = any(q.get("figure_id") for q in delivery["questions"])
    if channel.name == "wecom_parent_app" and (has_figures or len(delivery["message"]["markdown"].encode("utf8")) > 2000):
        channel = homework_channel.get_channel(settings, "wecom_parent_file")
        delivery["channel"] = channel.name
    elif channel.name not in {"manual","wecom_parent_file","dingtalk_homework"} and len(delivery["message"]["markdown"].encode("utf8")) > 2000:
        raise BadRequest("题目超过本渠道正文长度，请选择 Word 文件发放")

    if has_figures:
        if channel.name == "wecom_parent_file":
            from app.domain.teaching.homework_file import figure_reader
            delivery["read_figure"] = figure_reader(db, settings)
        elif channel.name != "manual":
            raise BadRequest("所选通知渠道只接收文字。带图题目可选择学校通知 Word 文件或发布到班级端。")
    return homework_delivery.dispatch(db,data,delivery,channel,due_at,allow_late,retry_key)


def _view(row: dict, db=None) -> dict:
    try:
        questions = json.loads(row["questions"])
    except ValueError:
        questions = []
    # 老卷不改库存 JSON。曾对这些线下题正式评分时保留原来的计分口径。
    legacy = [q["no"] for q in questions if not q.get("submission_mode") and submission_mode(q)=="offline"]
    if legacy and db and db.scalar("""WITH confirmed AS (
            SELECT grade FROM homework_submissions WHERE set_id=:id AND grade_status='confirmed'
            UNION ALL SELECT e.grade FROM homework_submissions h JOIN homework_grade_events e ON e.submission_id=h.id
            WHERE h.set_id=:id AND h.grade_status!='confirmed' AND e.status='confirmed')
            SELECT 1 FROM confirmed, json_each(confirmed.grade) mark
            WHERE json_extract(mark.value,'$.no') IN (SELECT value FROM json_each(:legacy)) LIMIT 1""",
            (row["id"],json.dumps(legacy))):
        for q in questions:
            if q["no"] in legacy:
                q["submission_mode"]="upload"
    for q in questions:
        q["submission_mode"]=submission_mode(q)
    return {
        "upload_question_count":len(upload_questions(questions)),
        "class_screen_supported": not bool(row.get("test_owner")),
        "test_mode": bool(row.get("test_owner")),
        "id": str(row["id"]),
        "class_id": str(row["class_id"]),
        "class_name": row.get("class_name") or "",
        "delivery_state": "cancelled" if row["status"] == "cancelled" else row.get("delivery_state") or "",
        "cancelled": row["status"] == "cancelled",
        "document_kind": row["document_kind"],
        "source_exam_id": row.get("source_exam_id") or "",
        "student_id": str(row["student_id"] or ""),
        "subject": str(row["subject"]),
        "extra_scope": str(row["extra_scope"] or ""),
        "layer": str(row["layer"] or ""),
        "scope": str(row["scope"]),
        "difficulty": str(row["difficulty"]),
        "question_count": int(row["question_count"]),
        "questions": questions,
        "status": str(row["status"]),
        "created_at": str(row["created_at"]),
        "updated_at": str(row["updated_at"]),
        "confirmed_at": str(row["confirmed_at"]),
        "due_at": row["due_at"], "allow_late": bool(row["allow_late"]), "assigned_at": row["assigned_at"],
    }


__all__ = ["clean_questions", "confirm_set", "get_set", "list_sets", "publish_set", "save_set", "update_question_metadata"]
