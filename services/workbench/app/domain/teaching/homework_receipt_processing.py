"""Process two receipt pages at a time across teacher and student uploads."""
import json
from concurrent.futures import ThreadPoolExecutor

from app.core.errors import AppError

from app.domain.teaching import homework_intake as intake
from app.domain.teaching import homework_receipt_grading, homework_receipt_crops


_readers = ThreadPoolExecutor(max_workers=2, thread_name_prefix="homework-ocr")


def read_pages(db, settings, set_id, ids, queued_only=True):
    def read_one(rid):
        key = intake.claim(db, set_id, rid, queued_only=queued_only)
        if not key:
            return
        intake.transcribe(db, settings, set_id, rid, key)
        homework_receipt_crops.prepare(db, set_id, rid)
        row=db.query_one("""SELECT batch_id FROM homework_receipts WHERE id=? AND set_id=? AND status='review'
                AND submission_id='' AND (identity_verified=0 OR note!='')""", (rid, set_id))
        if row:
            return rid,row["batch_id"]

    scans={}
    for pending in _readers.map(read_one, ids):
        if not pending:
            continue
        rid,batch=pending
        if batch.startswith("qr:"):
            scans.setdefault(batch,[]).append(rid)
        else:
            homework_receipt_grading.pregrade(db, settings, set_id, rid)
    for batch,receipts in scans.items():
        _register_scan(db,settings,set_id,batch)
        for rid in receipts:
            if db.scalar("SELECT 1 FROM homework_receipts WHERE id=? AND set_id=? AND status='review' AND submission_id=''",(rid,set_id)):
                homework_receipt_grading.pregrade(db, settings, set_id, rid)


def _register_scan(db,settings,set_id,batch):
    """Bind a QR upload as a unit. A second name or an uncertain header requires review."""
    pages=db.query("""SELECT id,status,student_id,answers,note FROM homework_receipts
        WHERE set_id=? AND batch_id=? AND status!='returned' ORDER BY page_no""",(set_id,batch))
    if not pages or not pages[0]["student_id"] or any(p["status"]!="review" for p in pages):
        return
    student=pages[0]["student_id"]
    values={}
    for page in pages:
        if page["student_id"]!=student and (page["student_id"] or "未署名续页" not in page["note"]):
            return
        for a in json.loads(page["answers"]):
            no=a["no"]
            # Do not silently choose between conflicting page answers.
            if no in values and values[no]!=a["answer"]:
                return
            values[no]=a["answer"]
    try:
        result=intake.accept(db,set_id,[p["id"] for p in pages],student,
                             [{"no":n,"answer":v} for n,v in sorted(values.items())],scan_snapshot=pages)
    except AppError as exc:
        db.execute("""UPDATE homework_receipts SET note=trim(note||'；'||?,'；')
                    WHERE set_id=? AND batch_id=? AND status='review' AND instr(note,?)=0""",
                   (exc.message,set_id,batch,exc.message))
        return
    intake.grade_received_homework(db,settings,set_id,result["id"])
