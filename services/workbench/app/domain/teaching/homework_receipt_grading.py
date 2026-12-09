"""未登记收件的临时逐题初批。只有归属确认后才可写入学生提交。"""
import hashlib
import json
import time
import uuid

from app.core.clock import now_iso
from app.domain.center import Center
from app.domain.teaching import homework_grading, homework_set


def _snapshot(questions, answers):
    # 识别框与行序不改变作答，教师更改的任何文字均须重新批改。
    values=sorted((int(a["no"]),str(a["answer"])) for a in json.loads(answers) if str(a.get("answer") or "").strip())
    encoded=json.dumps(values,ensure_ascii=False,separators=(",",":"))
    return hashlib.sha256((questions+"\n"+encoded).encode()).hexdigest()


def pregrade(db,settings,set_id,rid):
    row=db.query_one("""SELECT r.answers,s.questions,s.subject,s.class_id,s.document_kind
        FROM homework_receipts r JOIN homework_sets s ON s.id=r.set_id
        WHERE r.id=? AND r.set_id=? AND s.document_kind IN ('homework','exam') AND s.status='confirmed'
        AND r.status='review' AND r.submission_id=''""",(rid,set_id))
    if not row:
        return
    questions=homework_set.upload_questions(homework_set.get_set(db,set_id)["questions"])
    if not questions:
        return
    if any(not (q.get("answer") or "").strip() for q in questions):
        homework_set.complete_published_answers(db,settings,homework_set.get_set(db,set_id))
        row["questions"]=db.scalar("SELECT questions FROM homework_sets WHERE id=?",(set_id,))
        questions=homework_set.upload_questions(homework_set.get_set(db,set_id)["questions"])
    snapshot=_snapshot(row["questions"],row["answers"])
    claim=uuid.uuid4().hex
    stamp=int(time.time())
    acquired=db.execute("""INSERT INTO homework_receipt_grades(receipt_id,snapshot,claim,claimed_at)
        SELECT r.id,?,?,? FROM homework_receipts r JOIN homework_sets s ON s.id=r.set_id
        WHERE r.id=? AND r.set_id=? AND r.status='review' AND r.submission_id='' AND r.answers=? AND s.questions=?
        ON CONFLICT(receipt_id) DO UPDATE SET snapshot=excluded.snapshot,claim=excluded.claim,claimed_at=excluded.claimed_at,grade=NULL
        WHERE homework_receipt_grades.snapshot!=excluded.snapshot OR
              (homework_receipt_grades.grade IS NULL AND homework_receipt_grades.claimed_at<=?)""",
        (snapshot,claim,stamp,rid,set_id,row["answers"],row["questions"],stamp-300))
    if not acquired:
        return
    try:
        marks=homework_grading.mark_answers(db,Center(settings),settings,row,questions,[row])[0][1]
        encoded=json.dumps(sorted(marks,key=lambda m:m["no"]),ensure_ascii=False)
        db.execute("""UPDATE homework_receipt_grades SET grade=? WHERE receipt_id=? AND claim=? AND EXISTS (
            SELECT 1 FROM homework_receipts r JOIN homework_sets s ON s.id=r.set_id
            WHERE r.id=? AND r.status='review' AND r.submission_id='' AND r.answers=? AND s.questions=?)""",
            (encoded,rid,claim,rid,row["answers"],row["questions"]))
    finally:
        # 失败或识别过程中改答时，释放自己的租约供下一次重试。
        db.execute("DELETE FROM homework_receipt_grades WHERE receipt_id=? AND claim=? AND grade IS NULL",(rid,claim))


def decorate(db,set_id,items):
    for item in items:
        item["provisional_grade"]=None
    eligible={item["id"]:item for item in items if item.get("status")=="review" and not item.get("submission_id")}
    if not eligible:
        return items
    questions=db.scalar("SELECT questions FROM homework_sets WHERE id=? AND document_kind IN ('homework','exam')",(set_id,))
    if not questions:
        return items
    for row in db.query("""SELECT p.receipt_id,p.grade,p.snapshot,r.answers FROM homework_receipt_grades p
        JOIN homework_receipts r ON p.receipt_id=r.id WHERE r.set_id=? AND r.status='review' AND r.submission_id='' AND p.grade IS NOT NULL
        AND EXISTS (SELECT 1 FROM homework_sets s WHERE s.id=r.set_id AND s.questions=?)""",(set_id,questions)):
        item=eligible.get(row["receipt_id"])
        if item and row["snapshot"]==_snapshot(questions,row["answers"]) and item["answers"]==json.loads(row["answers"]):
            item["provisional_grade"]=json.loads(row["grade"])
    return items


def apply_to_submission(db,set_id,ids,sid):
    if len(ids)!=1:
        return False
    with db.transaction() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row=conn.execute("""SELECT p.snapshot,p.grade,r.answers AS recognized,s.questions,h.answers
            FROM homework_receipts r JOIN homework_receipt_grades p ON p.receipt_id=r.id
            JOIN homework_submissions h ON h.id=r.submission_id AND h.set_id=r.set_id AND h.student_id=r.student_id
            JOIN homework_sets s ON s.id=r.set_id
            WHERE r.id=? AND r.set_id=? AND h.id=? AND s.document_kind IN ('homework','exam') AND r.status='submitted'
            AND r.identity_verified=1 AND p.grade IS NOT NULL AND h.grade_status='submitted' AND h.grade='[]'
            AND NOT EXISTS(SELECT 1 FROM homework_receipts more WHERE more.submission_id=h.id AND more.id!=r.id
                AND more.status NOT IN ('split','discarded','returned'))""",(ids[0],set_id,sid)).fetchone()
        if not row or any(a.get("teacher_modified") for a in json.loads(row["answers"])):
            return False
        if any(_snapshot(row["questions"],row[key])!=row["snapshot"] for key in ("answers","recognized")):
            return False
        marks=json.loads(row["grade"])
        active=homework_set.upload_questions(homework_set.get_set(db,set_id)["questions"])
        if not active or {m["no"] for m in marks}!={q["no"] for q in active}:
            return False
        total=round(sum(m["score"] or 0 for m in marks),3)
        maximum=round(sum(m["max"] for m in marks),3)
        conn.execute("UPDATE homework_submissions SET grade_status='graded',grade=?,graded_at=?,total_score=?,max_score=? WHERE id=?",
                     (row["grade"],now_iso(),total,maximum,sid))
        return True
