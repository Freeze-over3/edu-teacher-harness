"""作业收卷按套题保存原页，识别和教师核对均可恢复。"""
import base64
import hashlib
import json
import re
import uuid
import unicodedata
from dataclasses import replace
from datetime import timedelta
from io import BytesIO
from pathlib import Path

from app.core.clock import now, now_iso, to_iso
from app.core.errors import AppError, BadRequest, Conflict, NotFound
from app.domain import state
from app.domain.center import Center
from app.domain.teaching import homework_grading, homework_intake_media as media, homework_set, homework_photo

META = "id,set_id,channel,filename,page_no,received_at,student_id,bound_student,identity_verified,status,text,answers,note,submission_id"
PROMPT = ("转写学生答卷，不解题，不补写。返回 JSON 对象，student_no、student_name 仅取卷头，"
          "answers 为含 no 和 answer 的数组，text 为全文，confidence 为 0 至 1 数值。"
          "看不清请标 [待核对]，手写填 handwritten:true。保留分数、上下标。")


def roster(db, paper):
    return db.query("SELECT id,name,student_no FROM class_edu_students WHERE class_id=? AND deleted_at IS NULL "
                    "AND (?='' OR id=?) ORDER BY student_no,name", (paper["class_id"], paper["student_id"],paper["student_id"]))


def _match(students, hint, is_filename=False):
    compact = unicodedata.normalize("NFKC",hint).strip()
    compact = re.sub(r"(?<=[\u3400-\u9fff])\s+(?=[\u3400-\u9fff])","",compact)
    # 避免姓名或考号短串在其他姓名/考号中误配，重名及矛盾信息转人工。
    ids=set()
    for student in students:
        number, name = student["student_no"] or "", student["name"] or ""
        if number and re.search(r"(?<![A-Za-z0-9])"+re.escape(number)+r"(?![A-Za-z0-9])", compact):
            ids.add(student["id"])
        if name and (name == compact or re.search(r"(?:姓名\s*[:：]?\s*|^|[\s_\-（(])"+re.escape(name)+r"(?=$|[\s_\-）)。，,;；])",compact)):
            ids.add(student["id"])
    return ids


def list_receipts(db, set_id):
    rows=db.query("SELECT "+META+" FROM homework_receipts WHERE set_id=? AND status NOT IN ('discarded','split') ORDER BY received_at,rowid",(set_id,))
    for row in rows:
        row["answers"]=json.loads(row["answers"])
    return rows


def received_student_ids(db, set_id):
    return {r["student_id"] for r in db.query("SELECT DISTINCT student_id FROM homework_receipts WHERE set_id=? AND student_id!='' AND identity_verified=1 AND status NOT IN ('discarded','split')",(set_id,))}


def _paper(db, set_id):
    paper=homework_set.get_set(db,set_id)
    if paper["status"]!="confirmed":
        raise Conflict("请先确认套题")
    return paper


def receive(db, set_id, filename, data, channel, *, student_id="", received_at=None):
    from app.domain.teaching.homework_delivery import check_submission
    paper=_paper(db,set_id)
    students=roster(db,paper)
    stamp=received_at or now_iso()
    if student_id:
        check_submission(db,set_id,student_id,stamp)
    out=[]
    pixels=0
    with db.transaction() as conn:
        for name,num,page in media.pages(filename,data):
            pixels+=page.width*page.height
            if len(out)>=media.MAX_PAGES or pixels>120_000_000:
                raise BadRequest("单个文件超过 100 页或总像素过大，请拆分为多个文件")
            found=_match(students,Path(name).stem,is_filename=True)
            candidate=student_id or (next(iter(found)) if len(found)==1 else "")
            digest=hashlib.sha256(f"{page.width}x{page.height}:".encode()+page.tobytes()).hexdigest()
            # 保护无卷头且内容相同的不同学生；可识别的文件名和凭证独立绑定。
            hint=candidate or Path(name).stem
            current=conn.execute("SELECT id,status FROM homework_receipts WHERE set_id=? AND digest=? AND identity_hint=?",
                                 (set_id,digest,hint)).fetchone()
            if current:
                if current["status"]=="discarded":
                    conn.execute("UPDATE homework_receipts SET status='queued',received_at=?,student_id=?,identity_verified=?,note='' WHERE id=?",(stamp,candidate,int(bool(student_id)),current['id']))
                out.append({"id":current["id"],"duplicate":current["status"]!="discarded"})
                continue
            note=""
            if candidate and not student_id:
                try:
                    check_submission(db,set_id,candidate,stamp)
                except AppError as exc:
                    note=exc.message
            receipt_id=uuid.uuid4().hex
            buffer=BytesIO()
            page.save(buffer,format="PNG")
            conn.execute("INSERT INTO homework_receipts(id,set_id,channel,filename,page_no,digest,identity_hint,image,received_at,student_id,bound_student,identity_verified,note) "
                         "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",(receipt_id,set_id,channel,name[:200],num,digest,hint,buffer.getvalue(),stamp,candidate,student_id,int(bool(student_id)),note))
            out.append({"id":receipt_id,"duplicate":False})
    return out


def receive_student(db,settings,set_id,student_id,name,content_base64):
    if not isinstance(name,str) or not name.lower().endswith(media.IMAGE_TYPES) or not isinstance(content_base64,str) or len(content_base64)>4*1024**2:
        raise BadRequest("请选择 3 MiB 以内 JPG/PNG 原图")
    try:
        data=base64.b64decode(content_base64,validate=True)
    except (ValueError,TypeError) as exc:
        raise BadRequest("图片数据无效") from exc
    return receive(db,set_id,name,data,"student",student_id=student_id)[0]


def _receipt(db,set_id,receipt_id,fields=META):
    row=db.query_one("SELECT "+fields+" FROM homework_receipts WHERE id=? AND set_id=? AND status NOT IN ('discarded','split')",(receipt_id,set_id))
    if not row:
        raise NotFound("收件")
    return row


def _parsed(data):
    text=str(data.get("text") or "").strip()
    obj=data
    if text.lstrip("`").lstrip().startswith(("{","json")):
        try:
            obj=json.loads(re.sub(r"^```(?:json)?\s*|\s*```$","",text,flags=re.I))
        except ValueError:
            pass
    if not isinstance(obj,dict):
        obj={}
    transcript=str(obj.get("text") or text)[:32000]
    header=" ".join(str(obj.get(k) or "") for k in ("student_no","student_name")).strip()
    if not header:
        header=" ".join(transcript.splitlines()[:2])
        header=re.split(r"(?:^|\s)1[.．、)）]",header)[0].strip()
    answers=obj.get("answers")
    if not isinstance(answers,list):
        answers=[{"no":int(n),"answer":a.strip()} for n,a in re.findall(r"^\s*(\d{1,2})\s*[.．·、)）:：]\s*(.+?)\s*$",transcript,re.M)]
    return header, transcript, answers, obj


def claim(db,set_id,receipt_id):
    key=uuid.uuid4().hex
    count=db.execute("UPDATE homework_receipts SET status='reading',read_at=?,read_key=? WHERE id=? AND set_id=? "
                     "AND (status IN ('queued','review') OR (status='reading' AND read_at<?))",
                     (now_iso(),key,receipt_id,set_id,to_iso(now()-timedelta(minutes=4))))
    return key if count else ""


def transcribe(db,settings,set_id,receipt_id,key):
    try:
        from PIL import Image
        row=_receipt(db,set_id,receipt_id,"filename,image,received_at,student_id,bound_student,digest")
        with Image.open(BytesIO(row["image"])) as im:
            im.thumbnail((2000,2500))
            encoded=BytesIO()
            im.convert("RGB").save(encoded,format="JPEG",quality=90)
        session=state.session(db,settings)
        if not session["valid"]:
            raise AppError(401,"unauthorized","请先登录教师工作台，或按原图人工核对")
        result=Center(replace(settings,token=session["token"])).post("/api/vision/ocr",session["token"],json={
            "image_base64":base64.b64encode(encoded.getvalue()).decode(),"prompt":PROMPT},timeout=125)
        ocr_data=result.data or {}
        used_local=False
        if not result.ok or not (ocr_data.get("text") or ocr_data.get("answers")):
            fallback=homework_photo.windows_text(encoded.getvalue(),".jpg")
            if not fallback:
                raise AppError(502,"vision_unavailable",result.error or "未识别出文字，请按原页核对")
            ocr_data={"text":fallback}
            used_local=True
        header,text,answers,obj=_parsed(ocr_data)
        paper=_paper(db,set_id)
        students=roster(db,paper)
        head=_match(students,header)
        named=_match(students,Path(row["filename"]).stem)
        if row["bound_student"]:
            # 个人凭证不能被 OCR 改绑到其他人。
            match=row["bound_student"]
        else:
            match=next(iter(head)) if len(head)==1 else (next(iter(named)) if not head and len(named)==1 else "")
        notes=[]
        if head and ((named and head!=named) or (row["bound_student"] and head!={row["bound_student"]})):
            notes.append("卷头与收件身份不一致，请核对")
            match=row["bound_student"]
        if not match:
            notes.append("请核对学生归属")
        else:
            from app.domain.teaching.homework_delivery import check_submission
            try:
                check_submission(db,set_id,match,row["received_at"])
            except AppError as exc:
                notes.append(exc.message)
        valid={q["no"] for q in paper["questions"]}
        if used_local:
            parsed_answers={a["no"]:a["answer"] for a in answers}
            uncertain={n for n,value in parsed_answers.items() if re.search(r"[A-Za-z]\s+[A-Za-z]",value)}
            for a in homework_photo.missing_answer_lines(encoded.getvalue(),(valid-parsed_answers.keys())|uncertain):
                prev=parsed_answers.get(a["no"],"")
                if not prev or re.sub(r"\s","",prev)==re.sub(r"\s","",a["answer"]):
                    parsed_answers[a["no"]]=a["answer"]
            answers=[{"no":n,"answer":value} for n,value in parsed_answers.items()]
        cleaned={}
        for item in answers:
            if isinstance(item,dict) and str(item.get("no","")).isdigit() and int(item["no"]) in valid:
                number=int(item["no"])
                if number in cleaned: notes.append("题号重复，请对照原图")
                cleaned[number]=str(item.get("answer") or "")[:4000]
        confidence=obj.get("confidence")
        if type(confidence) not in (int,float) or not 0.9<=confidence<=1 or obj.get("handwritten") or "[待核对]" in text:
            notes.append("手写、模糊或置信度不足，请逐题核对")
        if set(cleaned)!=valid or not all(cleaned.values()): notes.append("答题内容不完整")
        # 相同归属和相同原始像素才在跨来源时去重。
        with db.transaction() as conn:
            duplicate=match and conn.execute("SELECT id FROM homework_receipts WHERE set_id=? AND student_id=? AND digest=? AND id!=? "
                "AND status IN ('review','submitted') ORDER BY rowid LIMIT 1",(set_id,match,row["digest"],receipt_id)).fetchone()
            if duplicate:
                notes.append("已合并到同一学生的相同答卷")
            verified=bool(row["bound_student"] or (match and not notes and head=={match}))
            conn.execute("UPDATE homework_receipts SET status=?,student_id=?,identity_verified=?,text=?,answers=?,note=?,read_key='' WHERE id=? AND read_key=?",
                ("discarded" if duplicate else "review",match,int(verified),text,json.dumps([{"no":k,"answer":v} for k,v in sorted(cleaned.items())],ensure_ascii=False),
                 "；".join(dict.fromkeys(notes)),receipt_id,key))
    except Exception as exc:
        db.execute("UPDATE homework_receipts SET status='review',note=?,read_key='' WHERE id=? AND read_key=?",
                   (exc.message if isinstance(exc,AppError) else "识别未完成，可按原图人工核对或重新识别",receipt_id,key))


def accept(db,set_id,ids,student_id,answers):
    """同一学生的多个原页与文本提交一次提交事务，复点时返回原提交。"""
    if not isinstance(ids,list) or not 1<=len(ids)<=100 or not all(isinstance(i,str) for i in ids) or len(set(ids))!=len(ids):
        raise BadRequest("请选择同一学生的原页")
    if not isinstance(answers,list) or not answers or any(not isinstance(a,dict) for a in answers):
        raise BadRequest("请按原图录入逐题答案")
    with db.transaction() as conn:
        rows=[_receipt(db,set_id,i) for i in ids]
        if any(r["bound_student"] and r["bound_student"]!=student_id for r in rows):
            raise BadRequest("个人提交的答卷须按原提交学生登记")
        if any(r["status"]=="submitted" for r in rows):
            if all(r["status"]=="submitted" and r["student_id"]==student_id and r["submission_id"]==rows[0]["submission_id"] for r in rows):
                existing=db.scalar("SELECT answers FROM homework_submissions WHERE id=? AND set_id=?",(rows[0]["submission_id"],set_id))
                if existing and json.loads(existing)==answers:
                    return {"id":rows[0]["submission_id"], "duplicate":True}
            raise Conflict("含已登记的答卷，请刷新")
        class ReceiptTransaction:
            def __getattr__(self, name):
                return getattr(db,name)
            def execute(self, sql, params=()):
                return conn.execute(sql,params).rowcount
        submission=homework_grading.save_submission(ReceiptTransaction(),set_id,student_id,answers,create_only=True,
                                                     received_at=max(r["received_at"] for r in rows))
        for r in rows:
            conn.execute("UPDATE homework_receipts SET status='submitted',student_id=?,identity_verified=1,submission_id=?,read_key='' WHERE id=?",
                         (student_id,submission["id"],r["id"]))
        return {"id":submission["id"], "duplicate":False}

def split_page(db,set_id,rid,percent):
    from PIL import Image
    if type(percent) not in (int,float) or not 1<=percent<=99:
        raise BadRequest("请在原页 1% 至 99% 位置选取分割线")
    with db.transaction() as conn:
        row=_receipt(db,set_id,rid,"*")
        if row["status"]=="submitted":
            raise Conflict("已登记答卷不能重新分割")
        with Image.open(BytesIO(row["image"])) as image:
            w,h=image.size
            y=round(h*percent/100)
            if min(y,h-y)<12:
                raise BadRequest("原页太小，无法在此位置分割")
            ids=[]
            for n,(top,bottom) in enumerate(((0,y),(y,h)),1):
                part=image.crop((0,top,w,bottom)).convert("RGB")
                buffer=BytesIO();part.save(buffer,"PNG")
                digest=hashlib.sha256(f"{w}x{bottom-top}:".encode()+part.tobytes()).hexdigest()
                pk=uuid.uuid4().hex
                conn.execute("INSERT INTO homework_receipts(id,set_id,channel,filename,page_no,digest,identity_hint,image,received_at,student_id,bound_student,identity_verified) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",(pk,set_id,row["channel"],row["filename"],row["page_no"],digest,rid+"-"+str(n),buffer.getvalue(),
                    row["received_at"],row["bound_student"],row["bound_student"],int(bool(row["bound_student"]))))
                ids.append(pk)
        conn.execute("UPDATE homework_receipts SET status='split',read_key='' WHERE id=?",(rid,))
    return {"ids":ids}


