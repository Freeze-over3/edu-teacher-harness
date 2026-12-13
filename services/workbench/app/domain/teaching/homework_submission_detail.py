"""已发布作业的学生名单、教师逐题复核与个人跟进。"""
import json
import math
from io import BytesIO

from PIL import Image

from app.core.clock import now_iso, parse_iso
from app.core.errors import BadRequest, Conflict, NotFound
from app.domain.teaching import homework_delivery, homework_grading, homework_set


def _published(db, set_id):
    paper = homework_set.get_set(db, set_id)
    if paper["delivery_state"] not in ("sent", "partial", "recorded"):
        raise Conflict("请选择已发布的作业或试卷")
    return {**paper,"questions":homework_set.upload_questions(paper["questions"])}


def student_policy(db, set_id, student_id, default_due):
    row = db.query_one("SELECT due_at,reminded_at,returned_at,return_reason FROM homework_student_followup WHERE set_id=? AND student_id=?",
                       (set_id, student_id)) or {}
    due_dates = [d for d in (default_due, row.get("due_at")) if d]
    return {"due_at": max(due_dates, key=parse_iso) if due_dates else "",
            **{k: row.get(k) or "" for k in ("reminded_at", "returned_at", "return_reason")}}


def roster(db, set_id, tab="submitted", q="", status="", page=1, page_size=20, unresolved=False):
    paper = _published(db, set_id)
    if tab not in ("submitted", "missing") or status not in ("", "pending", "needs_review", "teacher_graded", "missing", "returned"):
        raise BadRequest("未知的提交或批改状态")
    if not paper["questions"]:
        return {"items":[],"total":0,"submitted_count":0,"missing_count":0,"page":1,
                "page_size":min(max(1,page_size),100),"offline_only":True}
    # 仅把当页学生发回工作台，名单沿用发布时的快照。旧作业没有快照时回到原班级。
    sql = """WITH assigned AS (
        SELECT a.student_id,a.name,coalesce(s.student_no,'') student_no FROM homework_assigned_students a
        LEFT JOIN class_edu_students s ON s.id=a.student_id WHERE a.set_id=:id AND :snapshot
        UNION ALL SELECT id,name,student_no FROM class_edu_students WHERE NOT :snapshot AND class_id=:class_id
        AND deleted_at IS NULL AND (:one='' OR id=:one)
    ), nums AS (SELECT json_extract(value,'$.no') no FROM json_each(:questions)),
    marks AS (SELECT h.id submission_id,n.no,json_extract(j.value,'$.verdict') verdict
        FROM homework_submissions h CROSS JOIN nums n
        LEFT JOIN json_each(h.grade) j ON json_extract(j.value,'$.no')=n.no WHERE h.set_id=:id AND h.grade_status='graded'),
    grades AS (SELECT submission_id,
        count(CASE WHEN coalesce(verdict,'') NOT IN ('correct','partial','wrong') THEN 1 END) review_count,
        min(CASE WHEN coalesce(verdict,'') NOT IN ('correct','partial','wrong') THEN no END) first_review_no
        FROM marks GROUP BY submission_id),
    receipts AS (SELECT student_id,max(received_at) received_at FROM homework_receipts WHERE set_id=:id
        AND identity_verified=1 AND status IN ('queued','reading','review','submitted') GROUP BY student_id),
    entries AS (SELECT a.*,coalesce(h.id,'') submission_id,coalesce(h.submitted_at,r.received_at,'') submitted_at,
        CASE WHEN coalesce(julianday(f.due_at),0)>coalesce(julianday(:due),0) THEN f.due_at ELSE :due END due_at,
        coalesce(f.reminded_at,'') reminded_at,coalesce(f.returned_at,'') returned_at,
        CASE WHEN h.id IS NULL AND r.student_id IS NULL THEN CASE WHEN coalesce(f.returned_at,'')!='' THEN 'returned' ELSE 'missing' END
        WHEN h.grade_status='graded' THEN 'needs_review'
        WHEN h.grade_status='confirmed' THEN 'teacher_graded'
        ELSE 'pending' END status, coalesce(h.grade_status,'') grade_status,
        coalesce(g.review_count,0) review_count, g.first_review_no
        FROM assigned a LEFT JOIN homework_submissions h ON h.set_id=:id AND h.student_id=a.student_id
        LEFT JOIN grades g ON g.submission_id=h.id LEFT JOIN receipts r ON r.student_id=a.student_id
        LEFT JOIN homework_student_followup f ON f.set_id=:id AND f.student_id=a.student_id)
    """
    args = {"id": set_id, "snapshot": bool(paper["assigned_at"]), "class_id": paper["class_id"], "one": paper["student_id"] or "",
            "questions": json.dumps([{"no": item["no"]} for item in paper["questions"]]), "due": paper["due_at"] or "",
            "missing": tab == "missing", "q": q.strip().casefold(), "status": status, "unresolved": bool(unresolved)}
    where = """(status IN ('missing','returned'))=:missing AND (:status='' OR status=:status)
        AND (:unresolved=0 OR grade_status='graded') AND (instr(lower(name),:q)>0 OR instr(lower(student_no),:q)>0)"""
    # Database 的 query 方法只接收位置参数；复用相同命名参数的 SQL 在同一只读快照中执行。
    with db.transaction() as conn:
        counts = conn.execute(sql + "SELECT count(*),count(CASE WHEN status IN ('missing','returned') THEN 1 END),count(CASE WHEN " + where + " THEN 1 END) FROM entries", args).fetchone()
        size = min(max(1, page_size), 100)
        current = min(max(1, page), max(1, (counts[2]+size-1)//size))
        items = conn.execute(sql + "SELECT * FROM entries WHERE " + where +
            " ORDER BY student_no='',student_no,name,student_id LIMIT :limit OFFSET :offset", {**args, "limit": size, "offset": (current-1)*size}).fetchall()
    return {"items": [dict(row) for row in items], "total": counts[2], "page": current, "page_size": size,
            "submitted_count": counts[0]-counts[1], "missing_count": counts[1]}


def _submission(db, set_id, sid):
    row = db.query_one("SELECT * FROM homework_submissions WHERE id=? AND set_id=?", (sid, set_id))
    if not row:
        raise NotFound("当前提交")
    return row


def _bbox(item):
    box = item.get("bbox")
    if (isinstance(box, list) and len(box)==4 and all(type(v) in (int,float) and math.isfinite(v) for v in box)
            and 0<=box[0]<box[2]<=1000 and 0<=box[1]<box[3]<=1000):
        return box


def _evidence(db, set_id, sid, numbers):
    from app.domain.teaching.homework_receipt_crops import prepare
    evidence = {n: [] for n in numbers}
    pages = db.query("SELECT id,page_no,answers FROM homework_receipts WHERE set_id=? AND submission_id=? AND status IN ('queued','reading','review','submitted') ORDER BY page_no,rowid", (set_id, sid))
    originals = []
    for page in pages:
        prepare(db,set_id,page["id"])
        saved = {r["question_no"] for r in db.query("SELECT question_no FROM homework_receipt_crops WHERE receipt_id=?", (page["id"],))}
        def crop_box(no):
            if no not in saved:
                return None
            # Existing crops may predate position metadata. Leave them unlocated.
            raw = db.scalar("""SELECT c.image FROM homework_receipt_crops c JOIN homework_receipt_crop_pages p
                ON p.receipt_id=c.receipt_id WHERE c.receipt_id=? AND c.question_no=? AND p.answers_snapshot=?""",
                (page["id"],no,page["answers"]))
            if raw:
                try:
                    with Image.open(BytesIO(raw)) as cropped:
                        return _bbox({"bbox":json.loads(cropped.info.get("answer_bbox","null"))})
                except (OSError,TypeError,ValueError):
                    return None
        original = {"receipt_id": page["id"], "page_no": page["page_no"], "bbox": None, "recognized": "", "cropped": False}
        originals.append(original)
        for answer in json.loads(page["answers"]):
            if isinstance(answer, dict) and answer.get("no") in evidence:
                box = _bbox(answer) or crop_box(answer["no"])
                evidence[answer["no"]].append({**original, "bbox": box, "recognized": answer.get("answer", ""), "cropped": answer["no"] in saved})
        for no in saved.intersection(evidence):
            if not any(e["receipt_id"]==page["id"] for e in evidence[no]):
                evidence[no].append({**original, "cropped":True, "bbox":crop_box(no)})
    # 某题完全漏识时，教师仍可逐页核对这位学生交来的原件。
    return {no: found or originals for no, found in evidence.items()}


def detail(db, set_id, sid):
    paper = _published(db, set_id)
    row = _submission(db, set_id, sid)
    student = db.query_one("SELECT name,student_no FROM class_edu_students WHERE id=?", (row["student_id"],)) or {}
    answers = {a["no"]: a for a in json.loads(row["answers"])}
    marks = {m["no"]: m for m in json.loads(row["grade"])}
    suggestions = {n:m for n,m in marks.items() if not m.get("manual")}
    if any(m.get("manual") for m in marks.values()):
        history = db.query("""SELECT grade FROM homework_grade_events WHERE submission_id=? AND
            julianday(recorded_at)>=julianday(?) ORDER BY id DESC""", (sid, row["submitted_at"]))
        for event in history:
            for m in json.loads(event["grade"]):
                if not m.get("manual") and m.get("verdict") in ("correct","partial","wrong"):
                    suggestions.setdefault(m["no"],m)
    evidence = _evidence(db, set_id, sid, [q["no"] for q in paper["questions"]])
    questions = []
    for question in paper["questions"]:
        no = question["no"]
        mark = marks.get(no, {})
        suggestion = suggestions.get(no, {})
        ai_verdict = suggestion.get("verdict") if suggestion.get("verdict") in ("correct","partial","wrong") else None
        verdict = mark.get("verdict")
        if verdict not in ("correct", "partial", "wrong"):
            verdict = None
        questions.append({"no": no, "type":question.get("type","练习"), "submission_mode":"upload", "stem": question["stem"], "figure_id": question.get("figure_id") or "",
            "reference_answer": question.get("answer") or "", "answer": answers.get(no, {}).get("answer", ""),
            "recognized_answer": "\n".join(dict.fromkeys(e["recognized"] for e in evidence[no] if e["recognized"])),
            "ai_verdict": ai_verdict, "ai_score": suggestion.get("score") if ai_verdict else None,
            "ai_note": suggestion.get("rationale", ""),
            "verdict": verdict,
            "score": mark.get("score") if verdict else None, "max_score": question.get("score", 1),
            "note": mark.get("teacher_comment", ""), "rationale": mark.get("rationale", ""),
            "teacher_modified": bool(mark.get("manual") or answers.get(no, {}).get("teacher_modified")),
            "teacher_confirmed": row["grade_status"]=="confirmed" or (
                row["grade_status"]=="graded" and mark.get("teacher_confirmed") is True and verdict is not None),
            "needs_review": row["grade_status"]=="graded" and verdict is None,
            "images": [{k:v for k,v in e.items() if k!="recognized"} for e in evidence[no]]})
    # 整份确认与逐题标记分开。改过一题或没有红框，都不等于教师已确认整份。
    status = {"graded":"needs_review", "confirmed":"teacher_graded"}.get(row["grade_status"], "pending")
    unresolved = [q["no"] for q in questions if q["needs_review"]]
    return {"id": sid, "student_id": row["student_id"], "name": student.get("name", ""), "student_no": student.get("student_no", ""),
            "status": status, "grade_status": row["grade_status"], "submitted_at": row["submitted_at"],
            "document_kind":paper["document_kind"],"total_score":row["total_score"],
            "max_score":round(sum(q["max_score"] for q in questions),3),
            "review_version": homework_grading._review_version(row),
            "review_count": len(unresolved), "first_review_no": min(unresolved) if unresolved else None, "questions": questions,
            "pages": db.query("SELECT id receipt_id,page_no FROM homework_receipts WHERE set_id=? AND submission_id=? AND status IN ('queued','reading','review','submitted') ORDER BY received_at,rowid",(set_id,sid))}


def image(db, set_id, sid, no, rid, locate=False):
    paper = _published(db, set_id)
    _submission(db, set_id, sid)
    if not any(q["no"]==no for q in paper["questions"]):
        raise NotFound("本题原图")
    cached = db.scalar("""SELECT c.image FROM homework_receipt_crops c JOIN homework_receipt_crop_pages p ON c.receipt_id=p.receipt_id
        JOIN homework_receipts r ON r.id=c.receipt_id AND r.answers=p.answers_snapshot WHERE c.receipt_id=? AND c.question_no=?
        AND r.set_id=? AND r.submission_id=? AND r.status IN ('review','submitted')""", (rid,no,set_id,sid))
    if cached:
        return cached, True
    entry = next((r for r in _evidence(db, set_id, sid, [no])[no] if r["receipt_id"]==rid), None)
    if not entry:
        raise NotFound("本题原图")
    data = db.scalar("SELECT image FROM homework_receipts WHERE id=? AND set_id=? AND submission_id=? AND status IN ('queued','reading','review','submitted')", (rid, set_id, sid))
    if not data:
        raise NotFound("答卷原页")
    box = entry["bbox"]
    if not box and locate:
        from app.domain.teaching.homework_intake_focus import locate_answer_box
        box = _bbox({"bbox": locate_answer_box(data, no, entry["recognized"], [q["no"] for q in paper["questions"]])})
    if not box:
        return data, False
    with Image.open(BytesIO(data)) as original:
        x0,y0,x1,y1 = box
        w,h = original.size
        cropped = original.crop((math.floor(w*x0/1000), math.floor(h*y0/1000), math.ceil(w*x1/1000), math.ceil(h*y1/1000)))
        out = BytesIO()
        cropped.save(out, format="PNG")
        return out.getvalue(), True


def _check_version(row, payload):
    if not payload.get("review_version") or payload["review_version"] != homework_grading._review_version(row):
        raise Conflict("这份答卷已经变化，请重新打开后核对")


def _clear_results(conn, set_id, student_id):
    conn.execute("DELETE FROM homework_student_errors WHERE set_id=? AND student_id=?", (set_id, student_id))
    conn.execute("DELETE FROM analysis_attempts WHERE set_id=? AND student_id=? AND source='homework'", (set_id, student_id))


def edit(db, set_id, sid, no, payload):
    paper = _published(db, set_id)
    by_no = {q["no"]:q for q in paper["questions"]}
    if no not in by_no:
        raise NotFound("本次作业的题目")
    if "confirmed" in payload and type(payload["confirmed"]) is not bool:
        raise BadRequest("确认状态应为布尔值")
    for field, limit in (("answer", 4000), ("note", 500)):
        if field in payload and (not isinstance(payload[field], str) or len(payload[field])>limit):
            raise BadRequest("答案或评语格式无效")
    with db.transaction() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = _submission(db, set_id, sid)
        _check_version(row, payload)
        answers = {item["no"]:item for item in json.loads(row["answers"]) if item["no"] in by_no}
        marks = {item["no"]:item for item in json.loads(row["grade"]) if item["no"] in by_no}
        previous = marks.get(no, {})
        old_answer = answers.get(no, {}).get("answer", "")
        answer = payload.get("answer", old_answer)
        changed_answer = answer != old_answer
        old_verdict = previous.get("verdict") if previous.get("verdict") in ("correct", "partial", "wrong") else None
        verdict = payload.get("verdict", None if changed_answer else old_verdict)
        maximum = float(by_no[no].get("score", 1))
        if payload.get("score") is not None:
            value = payload["score"]
            if type(value) not in (int,float) or not 0<=value<=maximum or round(value,3)!=value:
                raise BadRequest("得分须为零至本题满分之间的数字，最多三位小数")
            if paper["document_kind"]=="exam" and "verdict" not in payload:
                verdict = homework_grading._verdict(value,maximum)
        if verdict not in (None, "correct", "partial", "wrong"):
            raise BadRequest("请选择有效的批改结果")
        points = maximum if verdict=="correct" else 0.0
        if verdict=="partial":
            points = payload.get("score", previous.get("score") if old_verdict=="partial" else round(maximum/2,3))
            if type(points) not in (int,float) or not 0<points<maximum or round(points,3)!=points:
                raise BadRequest("部分正确请填写大于零且小于本题满分的得分")
        elif payload.get("score") is not None and (verdict is None or payload["score"]!=points):
            raise BadRequest("得分与本题结论不一致")
        note = payload.get("note", previous.get("teacher_comment", ""))
        changed = bool(changed_answer or verdict!=old_verdict or (verdict and points!=previous.get("score"))
                       or note!=previous.get("teacher_comment", ""))
        confirming = payload.get("confirmed") is True
        if confirming and (not verdict or (not changed and previous.get("score") is None)):
            raise Conflict("请先给这一题选择有效的批改结果", code="manual_review_needed")
        if changed:
            answers[no] = {**answers.get(no, {}), "no": no, "answer": answer, "teacher_modified": True}
            before = row["grade_status"]
            # 一旦教师给出结论，继续允许其他题逐项复核。仅更正初批前的识别文字仍可送 AI 批改。
            if before=="submitted" and not verdict and not note:
                conn.execute("UPDATE homework_submissions SET answers=? WHERE id=?", (json.dumps(list(answers.values()), ensure_ascii=False), sid))
            else:
                for n,q in by_no.items():
                    if n not in marks:
                        marks[n] = {"no": n, "max": q.get("score",1), "kind":q.get("kind","objective"),
                                    "verdict":"manual", "score":None, "rationale":""}
                # 旧版已确认的答卷没有逐题字段。重开时先保留其余题目的确认。
                if before=="confirmed":
                    for mark in marks.values():
                        mark["teacher_confirmed"] = mark.get("verdict") in ("correct","partial","wrong")
                marks[no] = {**marks[no], "teacher_confirmed":False, "verdict":verdict or "manual", "score":points if verdict else None, "max":maximum,
                              "teacher_comment":note, "manual":True, "rationale":"教师复核",
                              "review_reason":"" if verdict else "unrecognized"}
                marks[no] = homework_grading.review_steps(marks[no])
                if before=="confirmed":
                    _clear_results(conn, set_id, row["student_id"])
                updated = [marks[n] for n in by_no]
                conn.execute("""UPDATE homework_submissions SET answers=?, grade=?,grade_status='graded',total_score=?,max_score=?,
                    graded_at=?,confirmed_at='',grade_published_at='' WHERE id=?""",
                    (json.dumps(list(answers.values()), ensure_ascii=False), json.dumps(updated, ensure_ascii=False),
                     round(sum((m.get("score") or 0) for m in updated),3), round(sum(q.get("score",1) for q in by_no.values()),3), now_iso(),sid))
        # 详情里可一次保存并确认。与外部卡片确认共用版本检查和最终落库事务。
        if confirming and (changed or (row["grade_status"]=="graded" and not previous.get("teacher_confirmed"))):
            marks[no]["teacher_confirmed"] = True
            updated = [marks[n] for n in by_no if n in marks]
            if len(updated)==len(by_no) and all(m.get("teacher_confirmed") is True for m in updated):
                homework_grading.finalize_review(conn, paper, row, updated)
            else:
                conn.execute("UPDATE homework_submissions SET grade=? WHERE id=? AND grade_status='graded'",
                             (json.dumps(updated, ensure_ascii=False),sid))
    return detail(db, set_id, sid)


def return_submission(db, set_id, sid, payload):
    from app.domain.teaching.homework_intake import release_attempt
    _published(db, set_id)
    reason = payload.get("reason", "")
    if not isinstance(reason,str) or len(reason)>500:
        raise BadRequest("退回原因最多 500 字")
    stamp = now_iso()
    with db.transaction() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = _submission(db, set_id, sid)
        _check_version(row, payload)
        student_id = row["student_id"]
        events = db.query("SELECT recorded_at,status,grade FROM homework_grade_events WHERE submission_id=? ORDER BY id", (sid,))
        receipts = [r["id"] for r in db.query("SELECT id FROM homework_receipts WHERE submission_id=? AND set_id=?", (sid,set_id))]
        conn.execute("INSERT INTO homework_returned_submissions VALUES(?,?,?,?,?,?,?,?)",
            (sid,set_id,student_id,stamp,reason,json.dumps(row, ensure_ascii=False),json.dumps(events, ensure_ascii=False),json.dumps(receipts)))
        conn.execute("DELETE FROM homework_grade_events WHERE submission_id=?", (sid,))
        _clear_results(conn, set_id, student_id)
        release_attempt(conn, set_id, student_id)
        conn.execute("DELETE FROM homework_submissions WHERE id=?", (sid,))
        conn.execute("""INSERT INTO homework_student_followup(set_id,student_id,returned_at,return_reason) VALUES(?,?,?,?)
            ON CONFLICT(set_id,student_id) DO UPDATE SET returned_at=excluded.returned_at,return_reason=excluded.return_reason""",
            (set_id,student_id,stamp,reason))
    return {"ok":True, "student_id":student_id, "returned_at":stamp}


def follow_up(db, set_id, student_id, action, payload):
    paper = _published(db, set_id)
    if not paper["questions"]:
        raise BadRequest("本次为线下任务，无需催交或延时。")
    with db.transaction() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if not any(s["id"]==student_id for s in homework_delivery.roster(db,paper)):
            raise NotFound("本次作业名单中的学生")
        if db.scalar("SELECT 1 FROM homework_submissions WHERE set_id=? AND student_id=?", (set_id, student_id)) or db.scalar(
            "SELECT 1 FROM homework_receipts WHERE set_id=? AND student_id=? AND identity_verified=1 AND status IN ('queued','reading','review','submitted')", (set_id,student_id)):
            raise Conflict("该学生已经提交，请刷新名单")
        if action=="remind":
            conn.execute("""INSERT INTO homework_student_followup(set_id,student_id,reminded_at) VALUES(?,?,?)
                ON CONFLICT(set_id,student_id) DO UPDATE SET reminded_at=excluded.reminded_at""", (set_id,student_id,now_iso()))
        else:
            due,_ = homework_delivery.deadline_values(payload.get("due_at"),None)
            previous = student_policy(db,set_id,student_id,paper["due_at"])["due_at"]
            if not due or parse_iso(due)<=parse_iso(now_iso()) or (previous and parse_iso(due)<=parse_iso(previous)):
                raise BadRequest("加时截止时间须晚于当前时间和原截止时间")
            conn.execute("""INSERT INTO homework_student_followup(set_id,student_id,due_at) VALUES(?,?,?)
                ON CONFLICT(set_id,student_id) DO UPDATE SET due_at=excluded.due_at""", (set_id,student_id,due))
    return {"ok":True, **student_policy(db,set_id,student_id,paper["due_at"])}
