"""作业名单快照、截止策略、投递回执和学生端作业票据。"""
import hashlib
import json
import secrets
import uuid
from datetime import datetime, timedelta

from app.core.clock import now, now_iso, parse_iso, to_iso
from app.core.errors import AppError, BadRequest, Conflict, NotFound, Unauthorized


def deadline_values(due_at, allow_late):
    if allow_late is not None and type(allow_late) is not bool:
        raise BadRequest("请选择是否允许迟交")
    if due_at:
        try:
            dt = datetime.fromisoformat(str(due_at))
            if dt.tzinfo is None:
                raise ValueError
            due_at = to_iso(dt)
        except (TypeError, ValueError, OverflowError):
            raise BadRequest("截止时间须包含有效日期、时间和时区") from None
    return due_at or "", int(allow_late is not False)


def set_deadline(db, set_id, due_at, allow_late):
    row = db.query_one("SELECT due_at, allow_late FROM homework_sets WHERE id=?", (set_id,))
    if not row:
        raise NotFound("作业")
    due, late = deadline_values(row["due_at"] if due_at is None else due_at,
                                bool(row["allow_late"]) if allow_late is None else allow_late)
    db.execute("UPDATE homework_sets SET due_at=?,allow_late=? WHERE id=?", (due, late, set_id))
    return due


def check_submission(db, set_id, student_id, submitted_at=None):
    policy = db.query_one("SELECT due_at,allow_late,assigned_at,status FROM homework_sets WHERE id=?", (set_id,))
    if not policy:
        raise NotFound("作业")
    if policy["status"] == "cancelled":
        raise Conflict("本次发布已撤销，不能继续提交。",code="publication_cancelled")
    if policy["assigned_at"] and not db.scalar("SELECT 1 FROM homework_assigned_students WHERE set_id=? AND student_id=?", (set_id, student_id)):
        raise BadRequest("学生不在本次发放名单")
    from app.domain.teaching.homework_submission_detail import student_policy
    due = student_policy(db, set_id, student_id, policy["due_at"])["due_at"]
    late = bool(due and parse_iso(submitted_at or now_iso()) > parse_iso(due))
    if late and not policy["allow_late"]:
        raise Conflict("作业已截止且不允许迟交", code="deadline_passed")
    return late


def roster(db, paper):
    if db.scalar("SELECT assigned_at FROM homework_sets WHERE id=?", (paper["id"],)):
        return db.query("SELECT student_id AS id,name FROM homework_assigned_students WHERE set_id=? ORDER BY name,id", (paper["id"],))
    return db.query("""SELECT id,name FROM class_edu_students WHERE class_id=? AND deleted_at IS NULL
                       AND (?='' OR id=?) ORDER BY name,id""", (paper["class_id"], paper["student_id"], paper["student_id"]))


def delivery_status(db, set_id):
    from app.domain.teaching.homework_set import get_set
    paper = get_set(db, set_id)
    policy = db.query_one("SELECT due_at,allow_late,assigned_at FROM homework_sets WHERE id=?", (set_id,))
    assigned = roster(db, paper)
    rows = db.query("SELECT student_id,is_late,grade_status,grade_published_at FROM homework_submissions WHERE set_id=?", (set_id,))
    received = {r["student_id"] for r in rows}
    from app.domain.teaching.homework_intake import received_student_ids
    received.update(received_student_ids(db, set_id))
    missing = [s for s in assigned if s["id"] not in received] if policy["assigned_at"] else []
    deliveries = db.query("SELECT id,channel,status,note,created_at,receipt FROM homework_deliveries WHERE set_id=? ORDER BY created_at DESC,id", (set_id,))
    for row in deliveries:
        detail = json.loads(row.pop("receipt"))
        row["failed_count"] = len(detail.get("invalid_parent_userid",[]))
        row["mode"] = detail.get("mode","")
        if row["status"] == "sending" and parse_iso(row["created_at"]) < now()-timedelta(minutes=3):
            row["status"] = "unknown"
    return {**policy, "allow_late": bool(policy["allow_late"]), "students": assigned, "missing": missing,
            "late": sum(r["is_late"] for r in rows), "published_grades": sum(bool(r["grade_published_at"]) for r in rows),
            "ready": sum(r["grade_status"]=="confirmed" and not r["grade_published_at"] for r in rows),
            "deliveries": deliveries}


def _assign(conn, paper, stamp, due, late):
    set_id = paper["id"]
    if not conn.execute("SELECT assigned_at FROM homework_sets WHERE id=?", (set_id,)).fetchone()[0]:
        conn.execute("""INSERT INTO homework_assigned_students(set_id,student_id,name)
                        SELECT ?,id,name FROM class_edu_students WHERE class_id=? AND deleted_at IS NULL AND (?='' OR id=?)""",
                     (set_id,paper["class_id"],paper["student_id"],paper["student_id"]))
    conn.execute("UPDATE homework_sets SET assigned_at=CASE WHEN assigned_at='' THEN ? ELSE assigned_at END,due_at=?,allow_late=? WHERE id=?", (stamp,due,late,set_id))


def require_real(paper):
    if paper.get("status") == "cancelled":
        raise Conflict("本次发布已撤销，请新建作业或试卷。",code="publication_cancelled")
    if paper.get("test_mode"):
        raise Conflict("本机测试发布仅供本教师使用，不能向学生或家长发放。")


def publish_to_students(db, paper, due_at, allow_late, *, screen=False):
    require_real(paper)
    if paper["status"] != "confirmed":
        raise Conflict("请先确认生成，再发送。")
    if not paper["student_id"] and paper["layer"] in {"top","middle","bottom"}:
        raise BadRequest("分层作业缺少明确的发放名单")
    set_id = paper["id"]
    if screen and paper["student_id"]:
        raise BadRequest("班级大屏仅展示全班作业或试卷")
    channel = "class_screen" if screen else "student_portal"
    key = channel + ":" + set_id
    note = "作业已发布到班级展示页。" if screen else "已发布到学生答题入口。"
    if screen and paper["document_kind"] == "exam":
        note = "试卷已发布到班级展示页。"
    extra = {}
    stamp = now_iso()
    with db.transaction() as conn:
        conn.execute("BEGIN IMMEDIATE")
        policy = conn.execute("SELECT due_at,allow_late,status FROM homework_sets WHERE id=?", (set_id,)).fetchone()
        if policy["status"] != "confirmed":
            raise Conflict("套题已撤销或尚未确认，不能发布。",code="publication_cancelled")
        due, late = deadline_values(policy[0] if due_at is None else due_at, bool(policy[1]) if allow_late is None else allow_late)
        if screen:
            row = conn.execute("SELECT external_ref FROM homework_deliveries WHERE class_id=? AND channel='class_screen' LIMIT 1", (paper["class_id"],)).fetchone()
            extra["screen_key"] = row[0] if row else secrets.token_urlsafe(32)
        inserted = conn.execute("""INSERT INTO homework_deliveries(id,set_id,class_id,channel,status,note,created_at,published_at,dispatch_key,external_ref)
            VALUES(?,?,?,?,'sent',?,?,?,?,?) ON CONFLICT(dispatch_key) DO NOTHING""",
            (uuid.uuid4().hex,set_id,paper["class_id"],channel,note,stamp,stamp,key,extra.get("screen_key",""))).rowcount
        if inserted:
            _assign(conn, paper, stamp, due, late)
    return {"status":"sent","set_id":set_id,"channel":channel,"note":note,**extra}


def dispatch(db, paper, delivery, channel, due_at=None, allow_late=None, retry_key=""):
    set_id = paper["id"]
    key = hashlib.sha256(json.dumps([set_id,channel.name,delivery["mode"]]).encode()).hexdigest()
    stamp = now_iso()
    # Single reservation before any external side effect, also across processes and restarts.
    policy = db.query_one("SELECT due_at,allow_late FROM homework_sets WHERE id=?", (set_id,))
    due, late = deadline_values(policy["due_at"] if due_at is None else due_at,
                                bool(policy["allow_late"]) if allow_late is None else allow_late)
    with db.transaction() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT status FROM homework_sets WHERE id=?",(set_id,)).fetchone()[0] != "confirmed":
            raise Conflict("套题已撤销或尚未确认，不能发布。",code="publication_cancelled")
        # Older deployments recorded successful sends without an operation key.
        conn.execute("""UPDATE homework_deliveries SET dispatch_key=? WHERE id=(
            SELECT id FROM homework_deliveries WHERE set_id=? AND channel=? AND dispatch_key IS NULL
            AND status IN ('sent','recorded') ORDER BY published_at DESC LIMIT 1)
            AND NOT EXISTS (SELECT 1 FROM homework_deliveries WHERE dispatch_key=?)""", (key,set_id,channel.name,key))
        inserted = conn.execute("""INSERT INTO homework_deliveries(id,set_id,class_id,channel,status,note,created_at,dispatch_key)
                                   VALUES (?,?,?,?,'sending',?,?,?) ON CONFLICT(dispatch_key) DO NOTHING""",
                                (delivery["id"],set_id,paper["class_id"],channel.name,"正在发送，重试不会再次投递",stamp,key)).rowcount
        if not inserted:
            previous = conn.execute("SELECT * FROM homework_deliveries WHERE dispatch_key=?", (key,)).fetchone()
            detail = json.loads(previous["receipt"])
            partial_retry = previous["status"] in {"partial","rejected"} and retry_key == previous["id"] and detail.get("invalid_parent_userid")
            if previous["status"] != "retryable" and not partial_retry:
                return {k:previous[k] for k in ("id","set_id","status","note","external_ref","channel")}
            if partial_retry or detail.get("retry_to"):
                delivery["parent_userids"] = detail.get("invalid_parent_userid") or detail["retry_to"]
                detail["retry_to"] = delivery["parent_userids"]
                delivery["previous_sent"] = detail.get("sent_count",0)
                conn.execute("UPDATE homework_deliveries SET receipt=? WHERE id=?", (json.dumps(detail,ensure_ascii=False),previous["id"]))
            conn.execute("UPDATE homework_deliveries SET status='sending',created_at=?,note='正在重新发送' WHERE id=?", (stamp,previous["id"]))
            delivery["id"] = previous["id"]
        _assign(conn, paper, stamp, due, late)
    try:
        result = channel.publish(delivery=delivery)
    except BadRequest as err:
        db.execute("UPDATE homework_deliveries SET status='retryable',note=? WHERE id=?", (err.message,delivery["id"]))
        raise
    except Exception:
        db.execute("UPDATE homework_deliveries SET status='unknown',note=? WHERE id=?", ("未取得渠道回执。请先向收件方核实，避免重复发放。",delivery["id"]))
        raise AppError(502,"delivery_unknown","未取得渠道回执。请在发放记录核实结果，重复点击不会再次发送。") from None
    if delivery.get("previous_sent"):
        result["sent_count"] = result.get("sent_count",0) + delivery["previous_sent"]
        result["note"] = f"累计成功 {result['sent_count']} 位，仍有 {len(result.get('invalid_parent_userid',[]))} 位未送达"
        if result["status"] == "rejected":
            result["status"] = "partial"
    result["mode"] = delivery["mode"]
    db.execute("UPDATE homework_deliveries SET status=?,external_ref=?,note=?,published_at=?,receipt=? WHERE id=?",
               (result["status"],result.get("external_ref",""),result["note"],now_iso(),json.dumps(result,ensure_ascii=False),delivery["id"]))
    return {**result,"id":delivery["id"],"set_id":set_id,"channel":channel.name}


def reconcile(db,set_id,delivery_id,received):
    if type(received) is not bool:
        raise BadRequest("请确认渠道是否送达")
    row=db.query_one("SELECT status,created_at FROM homework_deliveries WHERE id=? AND set_id=?", (delivery_id,set_id))
    if not row or not (row["status"]=="unknown" or row["status"]=="sending" and parse_iso(row["created_at"])<now()-timedelta(minutes=3)):
        raise Conflict("仅可核对未取得回执的投递")
    status,note=("sent","教师已向收件方核实送达") if received else ("retryable","教师已核实所有收件人均未收到，可以重新发送")
    if not db.execute("UPDATE homework_deliveries SET status=?,note=? WHERE id=? AND status=?", (status,note,delivery_id,row["status"])):
        raise Conflict("回执已变更，请刷新")
    return {"status":status,"note":note}


def publish_grades(db,set_id):
    if db.scalar("SELECT status FROM homework_sets WHERE id=?",(set_id,)) == "cancelled":
        raise Conflict("本次发布已撤销，不能发布成绩。",code="publication_cancelled")
    count = db.execute("""UPDATE homework_submissions SET grade_published_at=?
                          WHERE set_id=? AND grade_status='confirmed' AND grade_published_at=''""", (now_iso(),set_id))
    return {"published": count}


def selected_paper(db, paper, class_id, numbers):
    require_real(paper)
    selected=[dict(q) for q in paper["questions"] if q["no"] in numbers]
    if not selected or len(selected)!=len(numbers):
        raise BadRequest("选择的题号不在套题中")
    if paper["class_id"]==class_id and len(selected)==len(paper["questions"]):
        return paper["id"]
    if paper["student_id"] and class_id!=paper["class_id"]:
        raise BadRequest("个人作业仅能向该生所在班发放")
    identity=json.dumps([paper["id"],class_id,[q["no"] for q in selected]])
    target_id=uuid.uuid5(uuid.NAMESPACE_URL,"edu-homework:"+identity).hex
    scope=paper["scope"]
    if len(selected)!=len(paper["questions"]):
        scope+=" · 第"+ "、".join(str(q["no"]) for q in selected)+"题"
    for i,q in enumerate(selected,1):
        q["no"]=i
    stamp=now_iso()
    db.execute("""INSERT INTO homework_sets(id,class_id,student_id,subject,scope,layer,extra_scope,difficulty,question_count,
               questions,status,created_at,updated_at,confirmed_at,due_at,allow_late,document_kind)
               VALUES(?,?,?,?,?,?,?,?,?,?,'confirmed',?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING""",
               (target_id,class_id,paper["student_id"],paper["subject"],scope,paper["layer"],paper["extra_scope"],paper["difficulty"],
                len(selected),json.dumps(selected,ensure_ascii=False),stamp,stamp,stamp,paper["due_at"],int(paper["allow_late"]),paper["document_kind"]))
    return target_id


def issue_ticket(db, paper, student_id):
    from .homework_submission_mode import require_upload
    require_upload(paper["questions"])
    if paper["status"]!="confirmed" or not any(s["id"]==student_id for s in roster(db,paper)):
        raise BadRequest("请选择本套作业内的学生")
    token=secrets.token_urlsafe(32)
    expiry=to_iso(now()+timedelta(days=90))
    with db.transaction() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT status FROM homework_sets WHERE id=?",(paper["id"],)).fetchone()[0] != "confirmed":
            raise Conflict("本次发布已撤销或尚未确认，不能生成学生链接。",code="publication_cancelled")
        conn.execute("DELETE FROM homework_student_tickets WHERE set_id=? AND student_id=?", (paper["id"],student_id))
        conn.execute("INSERT INTO homework_student_tickets VALUES(?,?,?,?)", (_token_hash(token),paper["id"],student_id,expiry))
    return token,expiry


def resolve_ticket(db,token):
    if len(token)!=43:
        raise Unauthorized("个人链接失效，请联系教师")
    row = db.query_one("""SELECT t.set_id,t.student_id,t.expires_at FROM homework_student_tickets t
                          JOIN homework_sets s ON s.id=t.set_id JOIN class_edu_students p ON p.id=t.student_id
                          WHERE t.token_hash=? AND t.expires_at>? AND p.deleted_at IS NULL AND p.class_id=s.class_id AND s.status='confirmed'""",
                       (_token_hash(token),now_iso()))
    if not row:
        raise Unauthorized("个人链接失效，请联系教师")
    return row["set_id"],row["student_id"]


def _token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def issue_class_ticket(db, paper):
    from .homework_submission_mode import require_upload
    require_upload(paper["questions"])
    if paper["status"] != "confirmed" or paper["student_id"] or paper["layer"] not in ("", "all"):
        raise BadRequest("班级共用码仅适用于已确认的全班作业")
    token = "class." + secrets.token_urlsafe(32)
    expiry = to_iso(now() + timedelta(days=90))
    with db.transaction() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT status FROM homework_sets WHERE id=?",(paper["id"],)).fetchone()[0] != "confirmed":
            raise Conflict("本次发布已撤销或尚未确认，不能生成班级链接。",code="publication_cancelled")
        conn.execute("DELETE FROM homework_class_tickets WHERE set_id=?", (paper["id"],))
        if not conn.execute("SELECT assigned_at FROM homework_sets WHERE id=?", (paper["id"],)).fetchone()[0]:
            conn.execute("""INSERT INTO homework_assigned_students(set_id,student_id,name)
                            SELECT ?,id,name FROM class_edu_students WHERE class_id=? AND deleted_at IS NULL""",
                         (paper["id"], paper["class_id"]))
            conn.execute("UPDATE homework_sets SET assigned_at=? WHERE id=?", (now_iso(), paper["id"]))
        conn.execute("INSERT INTO homework_class_tickets(token_hash,set_id,expires_at) VALUES(?,?,?)",
                     (_token_hash(token), paper["id"], expiry))
    return token, expiry


def resolve_class_ticket(db, token):
    row = db.query_one("SELECT t.set_id FROM homework_class_tickets t JOIN homework_sets s ON s.id=t.set_id WHERE t.token_hash=? AND t.expires_at>? AND s.status='confirmed'",
                       (_token_hash(token), now_iso()))
    if not row:
        raise Unauthorized("班级链接已失效，请联系教师")
    return row["set_id"]


def claim_class_ticket(db, token, name, student_no):
    set_id = resolve_class_ticket(db, token)
    student_no="" if student_no is None else student_no
    if not (isinstance(name,str) and 0<len(name.strip())<=40 and isinstance(student_no,str) and len(student_no.strip())<=32):
        raise BadRequest("请填写本次作业学生的姓名")
    child = "submit." + secrets.token_urlsafe(32)
    parent_hash = _token_hash(token)
    with db.transaction() as conn:
        row = conn.execute("""SELECT s.id FROM class_edu_students s
                              JOIN homework_sets p ON p.class_id=s.class_id
                              JOIN homework_assigned_students a ON a.set_id=p.id AND a.student_id=s.id
                              WHERE p.id=? AND s.deleted_at IS NULL AND s.name=? AND (?='' OR s.student_no=?)""",
                           (set_id,name.strip(),student_no.strip(),student_no.strip())).fetchall()
        if len(row)>1 and not student_no.strip():
            raise BadRequest("本班有同名学生，请补充学号",code="student_no_required")
        if len(row) != 1:
            raise Unauthorized("姓名与学号未能核对，请联系教师")
        check_submission(db, set_id, row[0][0])
        updated = conn.execute("""INSERT INTO homework_class_upload_tickets(token_hash,class_token_hash,student_id)
                                  SELECT ?,token_hash,? FROM homework_class_tickets WHERE token_hash=? AND expires_at>?
                                  ON CONFLICT(class_token_hash,student_id) DO UPDATE SET token_hash=excluded.token_hash""",
                               (_token_hash(child), row[0][0], parent_hash, now_iso()))
        if not updated.rowcount:
            raise Unauthorized("班级链接已失效，请联系教师")
    return child


def resolve_upload_ticket(db, token):
    row = db.query_one("""SELECT c.set_id,u.student_id FROM homework_class_upload_tickets u
                          JOIN homework_class_tickets c ON c.token_hash=u.class_token_hash
                          JOIN homework_sets p ON p.id=c.set_id JOIN class_edu_students s ON s.id=u.student_id AND s.class_id=p.class_id
                          JOIN homework_assigned_students a ON a.set_id=p.id AND a.student_id=s.id
                           WHERE u.token_hash=? AND c.expires_at>? AND s.deleted_at IS NULL AND p.status='confirmed'""",
                       (_token_hash(token), now_iso()))
    if not row:
        raise Unauthorized("交卷凭证已失效，请重新扫码核对姓名和学号")
    return row["set_id"], row["student_id"]

