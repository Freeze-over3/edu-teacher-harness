"""作业收卷按套题保存原页，识别和教师核对均可恢复。"""
import base64
import hashlib
import json
import re
import time
import uuid
import unicodedata
from statistics import median
from difflib import SequenceMatcher
from dataclasses import replace
from datetime import timedelta
from io import BytesIO
from pathlib import Path

from app.api.deps import CenterResult
from app.core.clock import now, now_iso, to_iso
from app.core.errors import AppError, BadRequest, Conflict, NotFound
from app.domain import state
from app.domain.center import Center
from app.domain.teaching import homework_grading, homework_intake_media as media, homework_set, homework_photo
from app.domain.teaching.homework_intake_focus import _marks, focused_page
from .homework_submission_mode import require_upload, upload_questions

META = "id,set_id,channel,filename,page_no,received_at,read_at,student_id,bound_student,identity_verified,status,text,answers,note,submission_id,batch_id"
PROMPT = ("只抄学生手写或勾选的作答，逐行区分左侧题号和右侧作答，题号可能没有标点。"
          "带印刷题干的卷面请逐栏逐题检查题号、填空线、括号、圈选、勾选和题下答题区；勿把选项、分值、页码或分问号当作独立题号。"
          "每题仅转写学生笔迹，同一题多个空和小问按原序合并。"
          "保留原写的数字、字母、正负号、上下标和多行算式。不要解题或把数字换算为选项。"
          "划改只读清楚的新答案；整题明确涂销且没有新答案写[已涂销]；完整作答区确为空白写[未作答]；"
          "有笔迹但无法辨认写[待核对]。未见该题则省略。跳过印刷题干、参考答案和解析。"
          '只输出JSON：{"student_name":"","student_no":"","handwritten":true,"confidence":0.0,"answers":[]}。'
          "姓名学号仅取卷头；每项含no、answer，尽量逐题提供原图千分坐标bbox [左,上,右,下]，紧围本题笔迹或确定空白的答题区，不能定位则省略坐标，禁止等距估算。不重复输出全文。")
TRANSCRIPT_PROMPT = ("照图逐行抄录卷头和手写答案。左列是题号，即使没有标点；右侧每题按原笔迹抄成“题号. 作答”。"
                     "数字仍写数字，不转换成选项。明确整题涂掉无新答案标[已涂销]，完整空白答区标[未作答]，"
                     "字迹不清标[待核对]，未见该题则省略。保留正负号、上下标及多行算式。"
                     "题干卷逐栏核对填空线、括号、圈选和每题下方的手写作答，同题分问合并。跳过题干和印刷参考答案，不推断。只输出转写。")
HEADER_PROMPT = "只抄录图片中的学生署名和学号。题号、算式不算学号；没写的留空，读不出写[待核对]。输出姓名：…、学号：…两行。"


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


def _header_match(students, header, obj):
    """姓名与学号同时出现时，必须共同指向同一名册记录。"""
    normalize=lambda s:unicodedata.normalize("NFKC",str(s or "")).strip()
    name,number=normalize(obj.get("student_name")),normalize(obj.get("student_no"))
    header=normalize(header)
    if not name:
        label=re.search(r"(?:学生姓名|姓名)\s*[:：]?\s*(.*?)(?=\s*(?:学号|考号|班级|[,，;；])|$)",header)
        if label:name=label[1].strip()
        elif re.fullmatch(r"[\u3400-\u9fff·]{2,12}",header):name=header
    if not number:
        label=re.search(r"(?:学号|考号|考生号)\s*[:：]?\s*([\w.-]+)",header,re.ASCII)
        if label:number=label[1]
    if not name or not number:
        fields=re.sub(r"(?:学生姓名|姓名|考生号|学号|考号)\s*[:：]?", " ",header)
        fields=[s for s in re.split(r"[\s,，;；]+",fields) if s]
        if len(fields)==2:
            raw_name=next((s for s in fields if re.fullmatch(r"[\u3400-\u9fff·]{2,12}",s)),"")
            raw_no=next((s for s in fields if re.fullmatch(r"(?=.*\d)[a-zA-Z\d.-]+",s)),"")
            if raw_name and raw_no:
                name=name or raw_name
                number=number or raw_no
    missing={"","无","未知","未填写","未填","无名","未署名","无姓名","未写姓名","[待核对]"}
    if name in missing:name=""
    if number in missing:number=""
    if name or number:
        return {s["id"] for s in students if
                (not name or normalize(s["name"]).replace(" ","")==name.replace(" ","")) and
                (not number or normalize(s["student_no"])==number)},True
    ids=_match(students,header)
    return ids,bool(ids)


def list_receipts(db, set_id):
    rows=db.query("SELECT "+META+" FROM homework_receipts WHERE set_id=? AND status NOT IN ('discarded','split','returned') ORDER BY received_at,rowid",(set_id,))
    allowed={q["no"] for q in _paper(db,set_id)["questions"]} if rows else set()
    for row in rows:
        row["answers"]=[a for a in json.loads(row["answers"]) if a.get("no") in allowed]
    return rows


def received_student_ids(db, set_id):
    return {r["student_id"] for r in db.query("SELECT DISTINCT student_id FROM homework_receipts WHERE set_id=? AND student_id!='' AND identity_verified=1 AND status NOT IN ('discarded','split','returned')",(set_id,))}


def _paper(db, set_id):
    paper=homework_set.get_set(db,set_id)
    if paper["status"]!="confirmed":
        raise Conflict("请先确认套题")
    return {**paper,"questions":upload_questions(paper["questions"])}


def receive(db, set_id, filename, data, channel, *, student_id="", received_at=None):
    return receive_files(db,set_id,[(filename,data)],channel,student_id=student_id,received_at=received_at)


def _check_attempt(conn,set_id,student_id,batches):
    row=conn.execute("SELECT batch_id FROM homework_attempt_claims WHERE set_id=? AND student_id=?",(set_id,student_id)).fetchone()
    if ((row and row[0] not in batches) or
        conn.execute("SELECT 1 FROM homework_submissions WHERE set_id=? AND student_id=?",(set_id,student_id)).fetchone()):
        raise Conflict("该学生已交过本次答卷。请等待老师退回后再提交。",code="already_submitted")


def release_attempt(conn,set_id,student_id):
    """在教师退回的同一事务内隐去旧原件并释放该生下一次提交名额。"""
    conn.execute("""UPDATE homework_receipts SET status='returned',identity_hint='returned:'||id,read_key=''
                    WHERE set_id=? AND (bound_student=? OR student_id=?) AND status NOT IN ('discarded','split','returned')""",
                 (set_id,student_id,student_id))
    conn.execute("DELETE FROM homework_attempt_claims WHERE set_id=? AND student_id=?",(set_id,student_id))


def _unread_mark(question):
    return {"no":question["no"],"kind":question.get("kind"),"verdict":"manual","max":question.get("score",1),
            "score":None,"review_reason":"unrecognized","rationale":"未能识别作答，请对照原页核对"}


def _mark_empty(conn,db,set_id,sid,answers):
    if any(str(a.get("answer") or "").strip() for a in answers):
        return
    marks=[_unread_mark(q) for q in _paper(db,set_id)["questions"]]
    conn.execute("""UPDATE homework_submissions SET grade_status='graded',grade=?,graded_at=?,max_score=?
                    WHERE id=? AND grade_status='submitted'""",(json.dumps(marks,ensure_ascii=False),now_iso(),sum(q["max"] for q in marks),sid))


def receive_files(db,set_id,files,channel,*,student_id="",received_at=None):
    from app.domain.teaching.homework_delivery import check_submission
    paper=_paper(db,set_id)
    require_upload(paper["questions"])
    students=roster(db,paper)
    stamp=received_at or now_iso()
    if student_id:
        check_submission(db,set_id,student_id,stamp)
    out=[]
    pixels=0
    batch=uuid.uuid4().hex
    shared = channel=="student" and not student_id
    if student_id or shared:
        fingerprint=hashlib.sha256()
        for _, data in files:
            fingerprint.update(hashlib.sha256(data).digest())
        batch=("qr:" if shared else "student:")+fingerprint.hexdigest()
    with db.transaction() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT status FROM homework_sets WHERE id=?",(set_id,)).fetchone()[0] != "confirmed":
            raise Conflict("本次发布已撤销或套题尚未确认，不能提交。",code="publication_cancelled")
        if student_id:
            if not conn.execute("""SELECT 1 FROM class_edu_students WHERE id=? AND class_id=? AND deleted_at IS NULL
                                AND (?='' OR id=?)""",(student_id,paper["class_id"],paper["student_id"],paper["student_id"])).fetchone():
                raise BadRequest("学生不在本次作业的班级名单")
            late=check_submission(db,set_id,student_id,stamp)
            prior=conn.execute("""SELECT id FROM homework_receipts WHERE set_id=? AND bound_student=? AND batch_id=?
                                  AND status NOT IN ('returned','discarded','split') ORDER BY rowid""",(set_id,student_id,batch)).fetchall()
            if prior:
                return [{"id":r[0],"duplicate":True} for r in prior]
            _check_attempt(conn,set_id,student_id,{batch})
            conn.execute("INSERT OR IGNORE INTO homework_attempt_claims VALUES (?,?,?)",(set_id,student_id,batch))
        for name,num,page in (p for filename,data in files for p in media.pages(filename,data)):
            pixels+=page.width*page.height
            if len(out)>=media.MAX_PAGES or pixels>120_000_000:
                raise BadRequest("单个文件超过 100 页或总像素过大，请拆分为多个文件")
            found=set() if shared else _match(students,Path(name).stem,is_filename=True)
            candidate=student_id or (next(iter(found)) if len(found)==1 else "")
            digest=hashlib.sha256(f"{page.width}x{page.height}:".encode()+page.tobytes()).hexdigest()
            # 保护无卷头且内容相同的不同学生；可识别的文件名和凭证独立绑定。
            if student_id or shared:
                num=len(out)+1
            hint=f"ticket:{student_id}:{num}" if student_id else (candidate or Path(name).stem)
            if shared:
                hint=f"{batch}:{num}"
            current=conn.execute("SELECT id,status FROM homework_receipts WHERE set_id=? AND digest=? AND identity_hint=?",
                                 (set_id,digest,hint)).fetchone()
            if current:
                if current["status"]=="discarded":
                    conn.execute("UPDATE homework_receipts SET status='queued',received_at=?,student_id=?,bound_student=?,identity_verified=?,batch_id=?,note='',text='',answers='[]',submission_id='',read_key='' WHERE id=?",(stamp,candidate,student_id,int(bool(student_id)),batch,current['id']))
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
            conn.execute("INSERT INTO homework_receipts(id,set_id,channel,filename,page_no,digest,identity_hint,image,received_at,student_id,bound_student,identity_verified,note,batch_id) "
                         "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(receipt_id,set_id,channel,name[:200],num,digest,hint,buffer.getvalue(),stamp,candidate,student_id,int(bool(student_id)),note,batch))
            out.append({"id":receipt_id,"duplicate":False})
        if student_id:
            sid=uuid.uuid4().hex
            conn.execute("""INSERT INTO homework_submissions(id,set_id,student_id,answers,submitted_at,is_late)
                            VALUES(?,?,?,'[]',?,?)""",(sid,set_id,student_id,stamp,int(late)))
            conn.execute("UPDATE homework_receipts SET submission_id=? WHERE set_id=? AND bound_student=? AND batch_id=? AND status='queued'",
                         (sid,set_id,student_id,batch))
            conn.execute("UPDATE homework_student_followup SET returned_at='',return_reason='',reminded_at='' WHERE set_id=? AND student_id=?",
                         (set_id,student_id))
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
    row=db.query_one("SELECT "+fields+" FROM homework_receipts WHERE id=? AND set_id=? AND status NOT IN ('discarded','split','returned')",(receipt_id,set_id))
    if not row:
        raise NotFound("收件")
    return row


_KEY = re.compile(r"(?m)^\s*[【\[(（]?\s*(?:参\s*考\s*答\s*案|标\s*准\s*答\s*案|答\s*案\s*(?:与|及)\s*解\s*析|answer\s+key)(?=\s|[【】\[\]()（）:：及与]|$)",re.I)
_NUMBER = re.compile(r"^\s*(?:第\s*(\d{1,2})\s*题\s*[:：.、]?|(\d{1,2})\s*[.．·、)）:：](?!\d))\s*(.*)$")
_BARE_NUMBER = re.compile(r"^\s*([1-9]\d?)\s+([^\s=＝+×÷].*)$")
_MARK = re.compile(r"(?:作\s*答|回\s*答|答\s*案|答)\s*[:：]\s*")


def _answer_lines(text):
    answers=[]
    for line in text.splitlines():
        numbered=_NUMBER.match(line)
        if numbered:
            answers.append({"no":int(numbered[1] or numbered[2]),"answer":numbered[3].strip()})
        elif bare:=_BARE_NUMBER.match(line):
            answers.append({"no":int(bare[1]),"answer":bare[2].strip()})
        elif answers and (mark:=_MARK.match(line.strip())):
            answers[-1]["answer"]=line.strip()[mark.end():].strip()
        elif answers and re.fullmatch(r"\s*[A-Za-z]\w*\s*[=＝]\s*[+\-−]?\d+(?:[./]\d+)?\s*",line):
            answers[-1]["answer"]=(answers[-1]["answer"]+" "+line.strip()).strip()
    return answers


def _written_answer(value,stem):
    if not isinstance(value,str):
        return ""
    value=value[:4000].strip()
    if value in ("[已涂销]","[未作答]","[待核对]"):
        return value
    # The OCR service may echo a printed stem before the handwritten part.
    # Only strip an exact match followed by a clear answer separator.
    printed=stem.strip()
    if printed and value.startswith(printed):
        tail=value[len(printed):]
        if re.match(r"^(?:\s+|[：:])",tail):
            value=tail.lstrip(" ：:").strip()
    mark=_MARK.search(value)
    if mark:
        value=value[mark.end():].strip()
    elif re.match(r"^[（(]\s*\d+(?:\.\d+)?\s*分\s*[）)]",value):
        return ""
    norm=lambda s: re.sub(r"[\W_]+","",unicodedata.normalize("NFKC",s)).casefold()
    answer,question=norm(value),norm(stem)
    if answer in ("未答","未作答","待核对","空白"):
        return ""
    if (not answer and value not in ("√","✓","✔","×","✗","✘","+","−","-","±")) or re.search(r"_{2,}|[(（]\s*[）)]|[?？]\s*$",value):
        return ""
    if (answer and value==stem.strip()) or (min(len(answer),len(question))>=6 and
        (answer in question or SequenceMatcher(None,answer,question).ratio()>=.84)):
        return ""
    if re.search(r"(?:^|\s)A[.．、].*?B[.．、]",value,re.I):
        return ""
    return value


def _parsed(data):
    text=str(data.get("text") or "").strip()
    obj=data
    if text.lstrip("`").lstrip().startswith(("{","json")):
        try:
            obj=json.loads(re.sub(r"^```(?:json)?\s*|\s*```$","",text,flags=re.I))
        except ValueError:
            return "","",[],{}
    if not isinstance(obj,dict):
        obj={}
    transcript=str(obj.get("text") or (text if obj is data else ""))[:32000]
    key=_KEY.search(transcript)
    if key:
        transcript=transcript[:key.start()]
    header=" ".join(str(obj.get(k) or "") for k in ("student_no","student_name")).strip()
    if not header:
        header_rows=[]
        for ln in transcript.splitlines()[:2]:
            if _NUMBER.match(ln) or _BARE_NUMBER.match(ln):break
            header_rows.append(ln)
        header=" ".join(header_rows)
        header=re.split(r"(?:^|\s)1[.．、)）]",header)[0].strip()
    answers=obj.get("answers")
    if key or not isinstance(answers,list) or not answers:
        answers=_answer_lines(transcript)
    if key:
        obj={**obj,"has_answer_key":True}
    return header, transcript, answers, obj


def numbered_answer_boxes(raw, observed_numbers):
    """Locate a single aligned column of handwritten numbers on the original page."""
    from PIL import Image, ImageChops, ImageFilter, ImageOps
    numbers=list(observed_numbers)
    gaps=[b-a for a,b in zip(numbers,numbers[1:])]
    if len(numbers)<3 or any(d not in (1,2) for d in gaps) or gaps.count(2)>1:
        return {}
    # One interior omission can be located only if an extra physical label row is present.
    # Missing first/last labels and missing answers alone never establish a question number.
    numbers=list(range(numbers[0],numbers[-1]+1))
    with Image.open(BytesIO(raw)) as page:
        page.thumbnail((760,980))
        gray=ImageOps.grayscale(page)
    w,h=gray.size
    ink=ImageChops.subtract(gray.filter(ImageFilter.GaussianBlur(max(2,min(w,h)/185))),gray)
    marks=_marks(ink.point(lambda v:255 if v>42 else 0))
    letters=[b for b in marks if b[3]-b[1]>max(6,h*.009)]
    if not letters:return {}
    # Use ink from a narrow, repeated number column, independent of any answer key.
    # Isolated marks, a missing line or a second column make the alignment ambiguous.
    for left in sorted({b[0] for b in letters if b[0]<w*.42}):
        column=[b for b in letters if left-2<=b[0] and b[2]<=left+w*.077]
        groups=[]
        for x,y,r,bottom in sorted(column,key=lambda b:b[1]):
            if groups and y<=groups[-1][1]+2:
                groups[-1][1]=max(groups[-1][1],bottom)
            else:groups.append([y,bottom])
        # A title/name line can share the left edge of the first digit. Only skip
        # an extra line when it is a wide header above a narrower answer column.
        if len(groups)==len(numbers)+1 and groups[0][1]<h*.12:
            def row_profile(pair):
                top,bottom=pair
                cells=[b for b in letters if top<=(b[1]+b[3])/2<=bottom]
                return len(cells),max((b[2] for b in cells),default=0)
            header_count,header_end=row_profile(groups[0])
            body=[row_profile(pair) for pair in groups[1:]]
            if (header_count>=6 and header_count>=2*median(c for c,_ in body)
                    and header_end>max(end for _,end in body)+w*.08):
                groups=groups[1:]
        if len(groups)!=len(numbers):continue
        centers=[(top+bottom)/2 for top,bottom in groups]
        gaps=[b-a for a,b in zip(centers,centers[1:])]
        gap=median(gaps)
        if min(gaps)<gap*.42 or max(gaps)>gap*3.2:continue
        right=[b for b in letters if b[0]>left+w*.08]
        starts=[]
        for (top,bottom),cy in zip(groups,centers):
            line=[b for b in right if top-gap*.22<=(b[1]+b[3])/2<=bottom+gap*.16]
            starts.append(min([top]+[b[1] for b in line]))
        if sum(any(y0<=cy+gap*.23 and y1>=cy-gap*.35 for _,y0,_,y1 in right) for cy in centers)<len(numbers)*.7:
            continue
        boxes={}
        for i,(no,start) in enumerate(zip(numbers,starts)):
            # End immediately before the next numbered line; include any intervening calculation lines.
            end=starts[i+1]-1 if i+1<len(starts) else h
            content=[b for b in marks if b[0]>=left-w*.02 and start<=(b[1]+b[3])/2<=end]
            if not content:break
            pad=max(4,round(gap*.08))
            rect=(max(0,min(b[0] for b in content)-pad),max(0,min(b[1] for b in content)-pad),
                  min(w,max(b[2] for b in content)+pad),min(h,max(b[3] for b in content)+pad))
            boxes[no]=[round(1000*v/extent) for v,extent in zip(rect,(w,h,w,h))]
        if len(boxes)==len(numbers):return boxes
    return {}


def _align_blue_ink(raw, boxes, answers):
    """Snap approximate OCR positions to distinct blue pen strokes on printed sheets."""
    from PIL import Image, ImageChops
    if len(answers)<2 or set(boxes)!={str(n) for n in answers}:
        return boxes
    with Image.open(BytesIO(raw)) as page:
        page.thumbnail((1400,1800))
        red,green,blue=page.convert("RGB").split()
    w,h=red.size
    mask=ImageChops.darker(ImageChops.subtract(blue,red).point(lambda x:255 if x>51 else 0),
                           ImageChops.subtract(blue,green).point(lambda x:255 if x>24 else 0))
    if not mask.getbbox() or mask.histogram()[255]>w*h*.045:
        return boxes
    parts=[[round(x*1000/w),round(y*1000/h),round(r*1000/w),round(b*1000/h)]
           for x,y,r,b in _marks(mask) if b-y>=h*.004]
    if not parts or len(parts)>500:
        return boxes
    # Join glyphs within a line, then adjacent lines of a single calculation.
    blocks=[]
    for rect in sorted(parts,key=lambda p:p[1]):
        for prev in blocks[:]:
            dx=max(rect[0]-prev[2],prev[0]-rect[2],0)
            dy=max(rect[1]-prev[3],prev[1]-rect[3],0)
            if (dy<=5 and dx<=75) or (dy<=20 and dx==0):
                blocks.remove(prev)
                rect=[min(rect[0],prev[0]),min(rect[1],prev[1]),max(rect[2],prev[2]),max(rect[3],prev[3])]
        blocks.append(rect)
    blocks=[b for b in blocks if b[3]-b[1]>=9]
    if len(blocks)!=len(answers):
        return boxes
    def distance(a,b):
        return (((a[0]+a[2]-b[0]-b[2])/2)**2+((a[1]+a[3]-b[1]-b[3])/2)**2)**.5
    result={}
    for key,box in boxes.items():
        if not all(0<=v<=1000 for v in box):
            return boxes
        ranked=sorted((distance(box,p),p) for p in blocks)
        if ranked[0][0]>285 or ranked[1][0]-ranked[0][0]<30:
            return boxes
        result[key]=ranked[0][1]
    if len(set(map(tuple,result.values())))!=len(answers):
        return boxes
    return {k:[max(0,l-8),max(0,t-8),min(1000,r+8),min(1000,b+8)] for k,(l,t,r,b) in result.items()}




def claim(db,set_id,receipt_id,*,queued_only=False):
    key=uuid.uuid4().hex
    count=db.execute("UPDATE homework_receipts SET status='reading',read_at=?,read_key=? WHERE id=? AND set_id=? "
                     "AND (status='queued' OR (status='review' AND ?=0) OR (status='reading' AND read_at<?))",
                     (now_iso(),key,receipt_id,set_id,int(queued_only),to_iso(now()-timedelta(minutes=4))))
    return key if count else ""


def transcribe(db,settings,set_id,receipt_id,key):
    try:
        from PIL import Image
        row=_receipt(db,set_id,receipt_id,"filename,image,received_at,student_id,bound_student,digest,submission_id,batch_id")
        shared=row["batch_id"].startswith("qr:")
        with Image.open(BytesIO(row["image"])) as im:
            im.thumbnail((2000,2500))
            encoded=BytesIO()
            im.convert("RGB").save(encoded,format="JPEG",quality=90)
        session=state.session(db,settings)
        if not session["valid"]:
            raise AppError(401,"unauthorized","请先登录教师工作台，或按原图人工核对")
        center=Center(replace(settings,token=session["token"]))
        paper=_paper(db,set_id)
        expected=[q["no"] for q in require_upload(paper["questions"])]
        layout=numbered_answer_boxes(row["image"],expected)
        complex_page=not layout and any(q.get("kind")=="subjective" for q in paper["questions"])
        first_wait,retry_wait=(55,25) if complex_page else (35,18)
        stop_at=time.monotonic()+(90 if complex_page else 60)
        def scan(raw,prompt,limit):
            remaining=stop_at-time.monotonic()
            if remaining<=0:
                return CenterResult(False,None,"本页视觉识别等待已结束")
            if prompt!=HEADER_PROMPT:
                prompt+=" 仅识别以下原题号："+"、".join(map(str,expected))+"。跳过其他题号，严禁按顺序重编号或补写未见题。"
            out=center.post("/api/vision/ocr",session["token"],json={
                "image_base64":base64.b64encode(raw).decode(),"prompt":prompt},timeout=min(limit,remaining))
            if prompt!=HEADER_PROMPT and not out.ok and re.search(r"unauthorized|forbidden|缺少教师令牌|权限不足|令牌过期|请先登录|校内中心返回 (?:401|403)",out.error or "",re.I):
                raise AppError(403,"vision_access",out.error)
            return out
        original_frame=not layout
        if layout:
            with Image.open(BytesIO(row["image"])) as image:
                focused=focused_page(image)
            result=scan(focused,TRANSCRIPT_PROMPT,first_wait)
        else:
            result=scan(encoded.getvalue(),PROMPT,first_wait)
        ocr_data=result.data or {}
        used_local=False
        header,text,answers,obj=_parsed(ocr_data)
        if (not answers and not obj.get("has_answer_key") and
                (result.ok or re.search(r"vision_(?:empty|failed)|ReadTimeout|校内中心返回 (?:408|5\d\d)",result.error or ""))):
            if layout:
                result=scan(encoded.getvalue(),PROMPT,retry_wait)
                original_frame=True
            else:
                with Image.open(BytesIO(row["image"])) as im:
                    focused=focused_page(im)
                result=scan(focused,TRANSCRIPT_PROMPT,retry_wait)
                original_frame=False
            ocr_data=result.data or {}
            header,text,answers,obj=_parsed(ocr_data)
        boxes={}
        for a in answers if original_frame and not used_local else ():
            box=a.get("bbox") if isinstance(a,dict) else None
            if (isinstance(box,list) and len(box)==4 and all(type(v) in (int,float) and 0<=v<=1000 for v in box)
                and box[0]<box[2] and box[1]<box[3]):
                boxes[str(a.get("no"))]=box
        if not result.ok or not (text.strip() or answers or obj.get("has_answer_key")):
            fallback=homework_photo.windows_text(row["image"],".png")
            if not fallback:
                raise AppError(502,"vision_unavailable",result.error or "未识别出文字，请按原页核对")
            ocr_data={"text":fallback}
            used_local=True
            header,text,answers,obj=_parsed(ocr_data)
        students=roster(db,paper)
        head,identified=_header_match(students,header,obj)
        notes=[]
        if identified and not head and not used_local:
            with Image.open(BytesIO(row["image"])) as im:
                head_scan=scan(focused_page(im,header_only=True),HEADER_PROMPT,8)
            if head_scan.ok:
                other_header,_,_,other_obj=_parsed(head_scan.data or {})
                other_ids,_=_header_match(students,other_header,other_obj)
                if other_ids and other_header!=header:
                    notes.append("卷头两次识别不一致，请按原图核对："+header[:56]+" / "+other_header[:56])
            else:
                notes.append("卷头复核未完成，请按原图核对姓名和学号")
        named=set() if shared else _match(students,Path(row["filename"]).stem,is_filename=True)
        if row["bound_student"]:
            # 个人凭证不能被 OCR 改绑到其他人。
            match=row["bound_student"]
        else:
            match=next(iter(head)) if len(head)==1 else (next(iter(named)) if not identified and len(named)==1 else "")
        conflict=identified and ((named and not (head & named)) or (row["bound_student"] and row["bound_student"] not in head))
        if conflict:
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
        stems={q["no"]:q["stem"] for q in paper["questions"]}
        valid=set(stems)
        boxes={str(n):boxes[str(n)] for n in valid if str(n) in boxes}
        if used_local and not obj.get("has_answer_key"):
            parsed_answers={a["no"]:a["answer"] for a in answers if a["no"] in valid}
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
                answer=_written_answer(item.get("answer"),stems[number])
                if number in cleaned and answer and cleaned[number]!=answer:
                    notes.append("题号重复，请对照原图")
                    cleaned[number]="[待核对]"
                    boxes.pop(str(number),None)
                    continue
                if answer:
                    cleaned[number]=answer
        observed=list(cleaned)
        row_boxes=layout if observed==expected else numbered_answer_boxes(row["image"],observed)
        for no,box in row_boxes.items():
            if no in valid:
                boxes.setdefault(str(no),box)
                cleaned.setdefault(no,"[待核对]")
        if not row_boxes and boxes:
            boxes=_align_blue_ink(row["image"],boxes,cleaned)
        confidence=obj.get("confidence")
        if shared and (obj.get("has_answer_key") or used_local or (confidence is not None and
                       (type(confidence) not in (int,float) or not .9<=confidence<=1))):
            match=""
            notes.append("请核对学生归属")
        if shared and not match and not identified and not header and not used_local and answers and not obj.get("has_answer_key"):
            notes.append("未署名续页")
        if used_local:
            notes.append("本机文字识别，请对照学生原页核对")
        if obj.get("has_answer_key"):
            notes.append("已排除印刷参考答案区域")
        if not cleaned:
            notes.append("未定位到可确认的学生作答，请核对原页")
        handwritten=obj.get("handwritten") or any(isinstance(a,dict) and a.get("handwritten") for a in answers)
        if type(confidence) not in (int,float) or not 0.9<=confidence<=1 or handwritten or "[待核对]" in text or "[待核对]" in cleaned.values():
            notes.append("手写、模糊或置信度不足，请逐题核对")
        if set(cleaned)!=valid or not all(cleaned.values()): notes.append("答题内容不完整")
        # 相同归属和相同原始像素才在跨来源时去重。
        with db.transaction() as conn:
            duplicate=not row["bound_student"] and match and conn.execute("SELECT id FROM homework_receipts WHERE set_id=? AND student_id=? AND digest=? AND id!=? "
                "AND status IN ('review','submitted') ORDER BY rowid LIMIT 1",(set_id,match,row["digest"],receipt_id)).fetchone()
            if duplicate:
                notes.append("已合并到同一学生的相同答卷")
            elif match and not row["bound_student"] and conn.execute("SELECT 1 FROM homework_submissions WHERE set_id=? AND student_id=?",(set_id,match)).fetchone():
                notes.append("该学生已有提交，请核对原件与学生归属")
            verified=not shared and bool((row["bound_student"] and not conflict) or (match and not notes and head=={match}))
            conn.execute("UPDATE homework_receipts SET status=?,student_id=?,identity_verified=?,text=?,answers=?,note=?,read_key='' WHERE id=? AND read_key=?",
                ("discarded" if duplicate else "review",match,int(verified),text,json.dumps([{"no":k,"answer":v,**({"bbox":boxes[str(k)]} if str(k) in boxes else {})} for k,v in sorted(cleaned.items())],ensure_ascii=False),
                 "；".join(dict.fromkeys(notes)),receipt_id,key))
    except Exception as exc:
        db.execute("UPDATE homework_receipts SET status='review',note=?,read_key='' WHERE id=? AND read_key=?",
                   (exc.message if isinstance(exc,AppError) else "识别未完成，可按原图人工核对或重新识别",receipt_id,key))
    sid=_refresh_student_submission(db,set_id,receipt_id)
    if sid:
        grade_received_homework(db,settings,set_id,sid)


def grade_received_homework(db,settings,set_id,sid):
    pending=db.scalar("""SELECT 1 FROM homework_submissions h JOIN homework_sets s ON s.id=h.set_id
        WHERE h.id=? AND h.set_id=? AND s.document_kind IN ('homework','exam') AND h.grade_status='submitted'
        AND NOT EXISTS (SELECT 1 FROM json_each(h.grade) WHERE json_extract(value,'$.manual')=1)""",(sid,set_id))
    if pending:
        try:
            homework_grading.grade_set(db,Center(settings),settings,set_id,only_submission_ids={sid})
        except AppError:
            db.execute("""UPDATE homework_receipts SET note=trim(note || '；自动初批未完成，可在回收与批改中重试。','；')
                WHERE submission_id=? AND status IN ('review','submitted') AND note NOT LIKE '%自动初批未完成%'""",(sid,))


def _refresh_student_submission(db,set_id,rid):
    with db.transaction() as conn:
        conn.execute("BEGIN IMMEDIATE")
        current=conn.execute("""SELECT h.* FROM homework_submissions h JOIN homework_receipts r ON r.submission_id=h.id
            WHERE r.id=? AND r.set_id=? AND r.bound_student!='' AND r.status='review' AND h.grade_status!='confirmed'""",(rid,set_id)).fetchone()
        if not current:
            return
        pages=conn.execute("SELECT answers,status,identity_verified FROM homework_receipts WHERE submission_id=? AND status NOT IN ('discarded','split','returned') ORDER BY page_no,rowid",
                           (current["id"],)).fetchall()
        if any(p["status"]!="review" for p in pages):
            return
        active = _paper(db,set_id)["questions"]
        allowed = {q["no"] for q in active}
        if not allowed:
            return
        answers={}
        for page in pages:
            for item in json.loads(page["answers"]):
                no=item["no"]
                if no not in allowed:
                    continue
                if no in answers and answers[no]!=item["answer"]:
                    answers[no]=""
                else:
                    answers[no]=item["answer"]
        old_answers=json.loads(current["answers"])
        by_no={k:{"no":k,"answer":v} for k,v in answers.items() if v}
        for a in old_answers:
            if a.get("teacher_modified") and a["no"] in allowed:
                by_no[a["no"]]=a
        values=[by_no[k] for k in sorted(by_no)]
        verified=all(p["identity_verified"] for p in pages)
        old_marks=json.loads(current["grade"])
        if verified and values==old_answers and (values or current["grade_status"]=="graded") and not any(m.get("review_reason")=="identity_conflict" for m in old_marks):
            return
        kept={m["no"]:m for m in old_marks if m.get("manual")}
        missing=[]
        if not values or kept or not verified:
            for q in active:
                mark=_unread_mark(q)
                if q["no"] in by_no:
                    mark.update(review_reason="needs_review" if verified else "identity_conflict",rationale="作答已更新，请核对" if verified else "卷头与提交人不一致，请核对")
                missing.append(kept.get(q["no"]) or mark)
        conn.execute("""UPDATE homework_submissions SET answers=?,grade_status=?,grade=?,max_score=?,total_score=?,graded_at=?
            WHERE id=?""",(json.dumps(values,ensure_ascii=False),"graded" if missing else "submitted",json.dumps(missing,ensure_ascii=False),
            sum(q["max"] for q in missing),sum(q.get("score") or 0 for q in missing),now_iso() if missing else "",current["id"]))
        if not missing:
            return current["id"]


def accept(db,set_id,ids,student_id,answers,*,scan_snapshot=None):
    """同一学生的多个原页与文本提交一次提交事务，复点时返回原提交。"""
    if not isinstance(ids,list) or not 1<=len(ids)<=100 or not all(isinstance(i,str) for i in ids) or len(set(ids))!=len(ids):
        raise BadRequest("请选择同一学生的原页")
    if not isinstance(answers,list) or any(not isinstance(a,dict) for a in answers):
        raise BadRequest("请按原图录入逐题答案")
    with db.transaction() as conn:
        conn.execute("BEGIN IMMEDIATE")
        paper=homework_set.get_set(db,set_id)
        valid={q["no"] for q in require_upload(paper["questions"])}
        offline={q["no"] for q in paper["questions"]}-valid
        answers=[a for a in answers if not (str(a.get("no","")).isdigit() and int(a["no"]) in offline)]
        rows=[_receipt(db,set_id,i) for i in ids]
        if scan_snapshot is not None and any(any(r[k]!=v for k,v in snap.items()) for r,snap in zip(rows,scan_snapshot)):
            raise Conflict("识别记录已变化，请核对原件")
        if any(r["bound_student"] and r["bound_student"]!=student_id for r in rows):
            raise BadRequest("个人提交的答卷须按原提交学生登记")
        if any(r["status"]=="submitted" for r in rows):
            if all(r["status"]=="submitted" and r["student_id"]==student_id and r["submission_id"]==rows[0]["submission_id"] for r in rows):
                existing=db.scalar("SELECT answers FROM homework_submissions WHERE id=? AND set_id=?",(rows[0]["submission_id"],set_id))
                if existing and json.loads(existing)==answers:
                    return {"id":rows[0]["submission_id"], "duplicate":True}
            raise Conflict("含已登记的答卷，请刷新")
        attached={r["submission_id"] for r in rows if r["submission_id"]}
        if attached:
            if len(attached)!=1 or any(not r["submission_id"] or r["bound_student"]!=student_id for r in rows):
                raise Conflict("只能共同登记同一次提交的原页")
            sid=next(iter(attached))
            other=conn.execute("SELECT id FROM homework_receipts WHERE submission_id=? AND status NOT IN ('discarded','returned','split')",(sid,)).fetchall()
            if {p[0] for p in other}!=set(ids):
                raise Conflict("请一起核对这次提交的所有原页")
            if any(not str(a.get("no","")).isdigit() or int(a["no"]) not in valid for a in answers) or len({int(a["no"]) for a in answers})!=len(answers):
                raise BadRequest("请核对答案题号")
            cleaned=[{"no":int(a["no"]),"answer":str(a.get("answer") or "")[:4000]} for a in answers]
            previous=conn.execute("SELECT answers,grade_status FROM homework_submissions WHERE id=?",(sid,)).fetchone()
            if previous and previous["grade_status"] in ("graded","confirmed") and json.loads(previous["answers"])==cleaned and all(r["identity_verified"] for r in rows):
                conn.execute("UPDATE homework_receipts SET status='submitted',read_key='' WHERE submission_id=? AND status='review'",(sid,))
                return {"id":sid,"duplicate":True}
            changed=conn.execute("""UPDATE homework_submissions SET answers=?,grade_status='submitted',grade='[]',
                 total_score=0,max_score=0,graded_at='' WHERE id=? AND set_id=? AND student_id=? AND grade_status!='confirmed'
                 AND NOT EXISTS(SELECT 1 FROM json_each(homework_submissions.grade) WHERE json_extract(value,'$.manual')=1)
                 AND NOT EXISTS(SELECT 1 FROM json_each(homework_submissions.answers) WHERE json_extract(value,'$.teacher_modified')=1)""",
                 (json.dumps(cleaned,ensure_ascii=False),sid,set_id,student_id)).rowcount
            if not changed:
                raise Conflict("教师已复核本份答卷，请刷新")
            _mark_empty(conn,db,set_id,sid,cleaned)
            conn.execute("UPDATE homework_receipts SET status='submitted',read_key='' WHERE submission_id=? AND status NOT IN ('discarded','returned','split')",(sid,))
            return {"id":sid,"duplicate":False}
        _check_attempt(conn,set_id,student_id,{r["batch_id"] for r in rows})
        class ReceiptTransaction:
            def __getattr__(self, name):
                return getattr(db,name)
            def execute(self, sql, params=()):
                return conn.execute(sql,params).rowcount
        submission=homework_grading.save_submission(ReceiptTransaction(),set_id,student_id,answers,from_receipt=True,
                                                     received_at=max(r["received_at"] for r in rows))
        _mark_empty(conn,db,set_id,submission["id"],answers)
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
                conn.execute("INSERT INTO homework_receipts(id,set_id,channel,filename,page_no,digest,identity_hint,image,received_at,student_id,bound_student,identity_verified,batch_id) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",(pk,set_id,row["channel"],row["filename"],row["page_no"],digest,rid+"-"+str(n),buffer.getvalue(),
                    row["received_at"],row["bound_student"],row["bound_student"],int(bool(row["bound_student"])),row["batch_id"]))
                ids.append(pk)
        conn.execute("UPDATE homework_receipts SET status='split',read_key='' WHERE id=?",(rid,))
    return {"ids":ids}


