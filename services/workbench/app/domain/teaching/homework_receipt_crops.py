"""Prepare answer snippets once, from the student's original page."""
import json
import math
from io import BytesIO

from PIL import Image
from PIL.PngImagePlugin import PngInfo

from app.domain.teaching.homework_intake_focus import locate_answer_boxes


def prepare(db, set_id, rid):
    row = db.query_one("""SELECT answers FROM homework_receipts WHERE id=? AND set_id=? AND status IN ('review','submitted')
        AND NOT EXISTS(SELECT 1 FROM homework_receipt_crop_pages c WHERE c.receipt_id=id AND c.answers_snapshot=answers)""", (rid,set_id))
    if not row:
        return
    items = json.loads(row["answers"])
    staged = []
    if items:
        from app.domain.teaching.homework_intake import numbered_answer_boxes
        from app.domain.teaching.homework_submission_detail import _bbox
        raw = db.scalar("SELECT image FROM homework_receipts WHERE id=? AND set_id=?", (rid,set_id))
        numbers = [a["no"] for a in items]
        boxes = {a["no"]: b for a in items if (b := _bbox(a))}
        if len(boxes) < len(items):
            aligned = numbered_answer_boxes(raw, numbers)
            boxes = {**aligned, **boxes}
            missing = {a["no"]: a.get("answer","") for a in items if a["no"] not in boxes}
            boxes.update(locate_answer_boxes(raw, missing, numbers))
        with Image.open(BytesIO(raw)) as page:
            w,h = page.size
            for no, box in boxes.items():
                if no not in numbers or not _bbox({"bbox":box}):
                    continue
                x0,y0,x1,y1 = box
                cut = page.crop((math.floor(w*x0/1000), math.floor(h*y0/1000), math.ceil(w*x1/1000), math.ceil(h*y1/1000)))
                out = BytesIO()
                # Keep the exact fallback position alongside the crop, never infer it from the question index.
                metadata=PngInfo()
                metadata.add_text("answer_bbox",json.dumps(box))
                cut.save(out,format="PNG",pnginfo=metadata)
                staged.append((rid,no,out.getvalue()))
    with db.transaction() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if not conn.execute("SELECT 1 FROM homework_receipts WHERE id=? AND set_id=? AND answers=? AND status IN ('review','submitted')", (rid,set_id,row["answers"])).fetchone():
            return
        conn.execute("DELETE FROM homework_receipt_crop_pages WHERE receipt_id=?", (rid,))
        conn.execute("INSERT INTO homework_receipt_crop_pages VALUES(?,?)", (rid,row["answers"]))
        conn.executemany("INSERT INTO homework_receipt_crops VALUES(?,?,?)", staged)
