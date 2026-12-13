import asyncio
import base64
import hashlib
import io
import json
from types import SimpleNamespace

import pymupdf
import pytest
from PIL import Image, ImageDraw
from docx import Document
from app.domain.teaching import homework_exam_imports as imports

URL = "/api/homework/exam-imports"


def question(stem,answer,box):
    return dict(stem=stem,answer=answer,type="填空题",difficulty="easy",score=2,box=box,knowledge_point="加法")


def test_source_number_normalization():
    for label in ["12", "12.", "12．", "12、"]:
        assert imports._recognition_info(dict(source_no=label))["source_no"]=="12"
    assert imports._recognition_info(dict(source_no="12.3"))["source_no"]==""


def image_data(fmt):
    image=Image.new("RGB",(400,400),"white")
    draw=ImageDraw.Draw(image)
    draw.rectangle((20,30,200,55),fill="red")
    draw.rectangle((20,100,200,120),fill="red")
    draw.rectangle((20,210,200,230),fill="blue")
    draw.rectangle((20,290,200,315),fill="blue")
    buf=io.BytesIO()
    image.save(buf,fmt)
    return buf.getvalue()


def pdf_data(np=1):
    with pymupdf.open() as doc:
        for _ in range(np):
            page=doc.new_page(width=400,height=400)
            page.insert_image(page.rect,stream=image_data("PNG"))
        return doc.tobytes()


@pytest.mark.parametrize("fault",["vision_empty","校内中心返回 502","bad_json","unauthorized","vision_failed","readtimeout"])
def test_exam_image_recovery_uses_same_school_only(client,monkeypatch,fault):
    center = client.app.state.center
    monkeypatch.setattr(center,"settings",SimpleNamespace(center_url="https://school.invalid"))
    monkeypatch.setattr(center,"post",lambda *a,**kw: SimpleNamespace(ok=fault=="bad_json",error=fault,data={"text":"bad"}))
    monkeypatch.setattr(imports.homework_exam_vision,"transcribe",lambda *a,**kw: [])
    image = Image.open(io.BytesIO(image_data("PNG")))
    calls = []
    def recover(cfg,token,body,**kwargs):
        assert cfg is center.settings and token=="qa"
        assert body["thinking"]["type"]=="disabled"
        picture,prompt=body["messages"][0]["content"]
        assert picture["source"]["data"]==imports._encoded(image)
        assert prompt["text"]==imports.PAGE_PROMPT
        calls.append(1)
        return [question("3+2=____","",[1,1,400,400])]
    monkeypatch.setattr(imports.homework_generation,"_model_json",recover)
    args=(SimpleNamespace(app=client.app),"qa",image,imports.PAGE_PROMPT)
    if fault in ("vision_empty","校内中心返回 502","bad_json"):
        assert imports._ocr(*args)[0]["stem"]=="3+2=____"
        assert calls==[1]
    else:
        with pytest.raises(imports.AppError):
            imports._ocr(*args)
        assert not calls


def upload(client,data,name):
    uid=client.post("/api/homework/uploads",json=dict(name=name,size=len(data),sha256=hashlib.sha256(data).hexdigest())).json()["upload_id"]
    for i,start in enumerate(range(0,len(data),256*1024)):
        assert client.put(f"/api/homework/uploads/{uid}/chunks/{i}",json={"content_base64":base64.b64encode(data[start:start+256*1024]).decode()}).status_code==200
    response=client.post(URL,json=dict(upload_id=uid,subject="数学",grade="七年级"))
    assert response.status_code==200,response.text
    return response.json()


def math_text_pdf(layout="plain"):
    with pymupdf.open() as doc:
        page=doc.new_page()
        page.insert_text((50,40),"共 3 题" if layout=="missing_last" else "2 questions",fontname="china-s" if layout=="missing_last" else "helv")
        page.insert_text((50,80),"1. 2 + 3 = ____")
        page.insert_text((310 if layout=="column" else 50,130),
                         "3. 6 + 2 = ____" if layout=="gap" else "2. 6 + 2 = ____")
        if layout=="diagram":
            page.draw_circle((140,110),10)
        if layout=="image":
            page.insert_image(pymupdf.Rect(190,160,240,210),stream=image_data("PNG"))
        if layout=="multiline":
            page.insert_text((55,150),"Explain your answer.")
        if layout=="hidden":
            page.insert_text((55,170),"secret",render_mode=3)
        if layout=="clipped":
            page.insert_text((50,page.rect.height+15),"3. 7 + 2 = ____")
        return doc.tobytes()


@pytest.mark.parametrize("mode",["vision_empty","invalid_json","empty_list","partial","success","unauthorized"])
def test_math_text_fallback_preserves_model_and_auth_errors(client,monkeypatch,mode):
    monkeypatch.setattr(imports.state,"session",lambda *args: {"valid":True,"token":"session"})
    supplied=[question("2 + 3 = ____","5",[60,70,450,120]),question("6 + 2 = ____","8",[60,145,450,180])]
    raw={"invalid_json":"invalid","empty_list":"[]","partial":json.dumps(supplied[:1]),"success":json.dumps(supplied)}
    response=SimpleNamespace(ok=mode in raw,error=mode,data={"text":raw.get(mode)})
    monkeypatch.setattr(client.app.state.center,"post",lambda *a,**kw: response)
    monkeypatch.setattr(imports.homework_exam_vision,"transcribe",lambda *a,**kw: [])
    p=URL+"/"+upload(client,math_text_pdf(),"练习.pdf")["id"]
    res=client.post(p+"/recognize",json={"page":1})
    if mode=="unauthorized":
        assert res.status_code>=400 and client.get(p).json()["processed_pages"]==0
        return
    assert res.status_code==200,res.text
    questions=res.json()["questions"]
    if mode=="success":
        assert [q["answer"] for q in questions]==["5","8"]
        assert all(q["recognition"]=="school_model" for q in questions)
        return
    assert [(q["source_no"],q["stem"]) for q in questions]==[("1","2 + 3 = ____"),("2","6 + 2 = ____")]
    assert all(q["recognition"]=="pdf_text" and not q["answer"] and q["score_status"]=="unconfirmed" for q in questions)


@pytest.mark.parametrize("layout",["column","gap","diagram","image","multiline","hidden","clipped","missing_last"])
def test_math_text_complex_layouts_still_require_ocr(layout):
    with pymupdf.open(stream=math_text_pdf(layout),filetype="pdf") as doc:
        assert imports.homework_exam_pdf_text.math_page_items(doc[0],[]) is None


@pytest.fixture
def authorized(client,monkeypatch):
    if not any(r.path==URL for r in client.app.routes if hasattr(r,"path")):
        client.app.include_router(imports.router,prefix="/api")
    monkeypatch.setattr(imports.state,"session",lambda *args: {"valid":True,"token":"session"})
    calls=[]
    def read(request,token,img,prompt):
        calls.append(img.copy())
        if prompt==imports.PAGE_PROMPT:
            return [question("2 + 3 = ____","5",[40,75,460,142]),question("4 + 5 = ____","9",[40,525,460,610])]
        return [question("核对 4 + 5 = ____","9",[0,0,1000,1000])]
    monkeypatch.setattr(imports,"_ocr",read)
    return client,calls


@pytest.mark.parametrize("ext",["pdf","jpg","png"])
def test_normal_entry_preserves_exact_source(authorized,ext):
    client,calls=authorized
    data=pdf_data() if ext=="pdf" else image_data("PNG" if ext=="png" else "JPEG")
    record=upload(client,data,"期中."+ext)
    path=URL+"/"+record["id"]
    assert upload(client,data,"期中."+ext)["id"]==record["id"]
    res=client.post(path+"/recognize",json={"page":1})
    assert res.status_code==200,res.text
    current=res.json()
    assert len(current["questions"])==2 and current["processed_pages"]==1
    assert client.post(path+"/recognize",json={"page":1}).json()==current and len(calls)==1
    first,second=current["questions"]
    source=path+"/questions/"+second["id"]
    raw=base64.b64decode(client.get(source+"/source").json()["images"][0].split(",")[1])
    img=Image.open(io.BytesIO(raw))
    assert img.height<calls[0].height
    pixels=list(img.getdata())
    assert sum(b>180 and r<60 for r,g,b in pixels)>100 and not any(r>180 and b<50 for r,g,b in pixels)
    current=client.post(source+"/recognize",json={"revision":current["revision"]}).json()
    assert current["questions"][0]==first and len(calls)==2
    assert calls[-1].size==img.size
    rev=current["revision"]
    edited=client.put(source,json={"revision":rev,"stem":"4 + 5 ?","score":3.5}).json()
    assert edited["questions"][1]["score"]==3.5 and edited["questions"][1]["stem"]=="4 + 5 ?"
    assert client.put(source,json={"revision":rev,"stem":"旧修改"}).status_code==409
    assert client.get(path).json()==edited
    assert client.get(URL).json()["items"][0]["question_count"]==2
    result=client.post(path+"/save",json={"pool":"private","revision":edited["revision"]})
    assert result.status_code==200,result.text
    assert result.json()["saved"]==2
    again=client.post(path+"/save",json={"pool":"private","revision":result.json()["import"]["revision"]}).json()
    assert again["duplicates"]==2 and again["saved"]==0
    assert len(client.get("/api/homework/bank").json()["items"])==2


def test_word_preserves_printed_layout(authorized,monkeypatch):
    client,_=authorized
    doc=Document()
    doc.add_paragraph("1. 2 + 3 = ____")
    buf=io.BytesIO()
    doc.save(buf)
    converted=[]
    def render(settings,*,filename,body):
        converted.append((filename,body))
        return pdf_data(2)
    monkeypatch.setattr(imports,"render_pdf",render)
    result=upload(client,buf.getvalue(),"作业.docx")
    assert result["page_count"]==2 and converted==[("作业.docx",buf.getvalue())]


def test_owner_isolation_and_failed_read_preserves_draft(authorized,monkeypatch):
    client,_=authorized
    r=upload(client,pdf_data(2),"两页.pdf")
    p=URL+"/"+r["id"]
    assert client.post(p+"/recognize",json={"page":2}).status_code==409
    one=client.post(p+"/recognize",json={"page":1}).json()
    assert client.post(p+"/save",json={"revision":one["revision"],"pool":"private"}).status_code==400
    monkeypatch.setattr(imports,"_ocr",lambda *a:[question("x","y",[0,5,0,100])])
    assert client.post(p+"/recognize",json={"page":2}).status_code==400
    assert client.get(p).json()==one
    client.app.dependency_overrides[imports._account]=lambda:("demo","another-teacher")
    assert client.get(p).status_code==404 and client.get(URL).json()["total"]==0
    assert client.get(p+"/questions/"+one["questions"][0]["id"]+"/source").status_code==404


@pytest.mark.parametrize("other", ["edit", "recognize", "same"])
def test_reread_preserves_concurrent_changes(authorized, monkeypatch, other):
    client, calls = authorized
    path = URL+"/"+upload(client,image_data("PNG"),"并发校对.png")["id"]
    paper = client.post(path+"/recognize",json={"page":1}).json()
    first, second = [path+"/questions/"+q["id"] for q in paper["questions"]]
    rev = {"revision":paper["revision"]}
    original = imports._ocr
    def concurrent(*args):
        monkeypatch.setattr(imports,"_ocr",original)
        if other=="recognize":
            result = client.post(second+"/recognize",json=rev)
        else:
            result = client.put(first if other=="same" else second,json={**rev,"stem":"教师已修改"})
        assert result.status_code==200
        return [question("识别第1题","5",[0,0,1000,1000])]
    monkeypatch.setattr(imports,"_ocr",concurrent)
    response = client.post(first+"/recognize",json=rev)
    assert response.status_code==(409 if other=="same" else 200)
    questions = client.get(path).json()["questions"]
    assert questions[0]["stem"]==("教师已修改" if other=="same" else "识别第1题")
    assert questions[1]["stem"]=={"edit":"教师已修改","recognize":"核对 4 + 5 = ____","same":"4 + 5 = ____"}[other]


def test_disconnected_recognition_does_not_change_completed_pages(authorized):
    client,_=authorized
    path=URL+"/"+upload(client,pdf_data(2),"中断续识别.pdf")["id"]
    first=client.post(path+"/recognize",json={"page":1}).json()
    before=client.get(path).json()
    def disconnect(url,payload,late=False):
        scope={"type":"http","method":"POST","path":url,"query_string":b"",
               "headers":[(b"content-type",b"application/json")]}
        events=iter([{"type":"http.request","body":json.dumps(payload).encode()},*([None] if late else []),
                     {"type":"http.disconnect"}])
        responses=[]
        async def receive():
            event=next(events)
            if event is None:
                await asyncio.sleep(0)  # 第一次查询时尚未断开，提交前才收到断开事件。
            return event
        async def send(event):
            responses.append(event)
        client.portal.call(client.app,scope,receive,send)
        assert responses[0]["status"]==499
    disconnect(path+"/recognize",{"page":2})
    disconnect(path+"/recognize",{"page":2},late=True)
    disconnect(path+"/questions/"+first["questions"][0]["id"]+"/recognize",{"revision":first["revision"]})
    assert client.get(path).json()==before
    resumed=client.post(path+"/recognize",json={"page":2}).json()
    assert resumed["processed_pages"]==2 and resumed["questions"][:2]==first["questions"]
    assert len(resumed["questions"])==4


def test_continued_question_refresh_stitches_just_its_two_fragments(authorized,monkeypatch):
    client,calls=authorized
    p=URL+"/"+upload(client,pdf_data(2),"跨页.pdf")["id"]
    one=client.post(p+"/recognize",json={"page":1}).json()
    qid=one["questions"][1]["id"]
    def next_page(request,token,image,prompt):
        if prompt==imports.PAGE_PROMPT:
            return [{**question("请写出步骤。","",[40,75,460,142]),"continuation":True},question("6+7","13",[40,525,460,610])]
        calls.append(image)
        return [question("核对过的跨页题","9",[0,0,1000,1000])]
    monkeypatch.setattr(imports,"_ocr",next_page)
    current=client.post(p+"/recognize",json={"page":2}).json()
    assert current["question_count"]==3 and "步骤" in current["questions"][1]["stem"]
    source=p+"/questions/"+qid
    assert len(client.get(source+"/source").json()["images"])==2
    updated=client.post(source+"/recognize",json={"revision":current["revision"]}).json()
    assert updated["questions"][1]["stem"]=="核对过的跨页题"
    assert current["questions"][::2]==updated["questions"][::2]


def test_two_column_regions_do_not_include_other_column_or_next_row():
    image=Image.new("RGB",(500,400),"white")
    boxes=[[20,40,400,140],[20,360,400,460],[550,40,900,140],[550,360,900,460]]
    regions=imports._regions(image,[{"box":b} for b in boxes])
    for region in regions:
        hits=[b for b in boxes if region[0]<(b[0]+b[2])/2<region[2] and region[1]<(b[1]+b[3])/2<region[3]]
        assert len(hits)==1
    assert regions[0][2]==regions[2][0] and regions[0][3]==regions[1][1]


def test_missing_answer_can_be_corrected_before_saving(authorized,monkeypatch):
    client,_=authorized
    p=URL+"/"+upload(client,image_data("PNG"),"无答案.png")["id"]
    monkeypatch.setattr(imports,"_ocr",lambda *a:[question("6＋7","",[0,5,900,500])])
    record=client.post(p+"/recognize",json={"page":1}).json()
    res=client.post(p+"/save",json={"pool":"private","revision":record["revision"]})
    assert res.status_code==400 and "参考答案" in res.text
    q=record["questions"][0]
    fixed=client.put(p+"/questions/"+q["id"],json={"answer":"13","revision":record["revision"]}).json()
    assert client.post(p+"/save",json={"pool":"private","revision":fixed["revision"]}).json()["saved"]==1


@pytest.fixture
def history_set(authorized,monkeypatch):
    from app.domain.teaching import homework_set, routes
    client,_=authorized
    db=client.app.state.db
    db.execute("INSERT INTO org_classes(id,name,grade,created_at,updated_at) VALUES ('c','七（1）','七年级','','')")
    roles=[{"class_name":"七（1）","role":"subject_teacher","subject":"数学"}]
    monkeypatch.setattr(routes,"_homework_roles",lambda *args:roles)
    spec={"class_id":"c","subject":"数学","scope":"七年级绝对值与数轴","questions":[
        {"stem":"计算 |-5|","answer":"5","difficulty":"基础","type":"基础","source":"教辅","score":2},
        {"stem":"-5 的绝对值是 ____。","answer":"5","difficulty":"中等","type":"易错","score":3}]}
    def create(**changes):
        return homework_set.save_set(db,{**spec,**changes})["id"]
    return client,db,roles,create


def test_history_import_is_scoped_deduplicated_and_preserves_original_metadata(history_set):
    client,db,roles,create=history_set
    hid=create()
    hidden=create(subject="语文")
    draft=create(document_kind="exam")
    reply=client.get(URL+"/history",params={"class_id":"c","subject":"数学"})
    assert reply.status_code==200,reply.text
    assert [q["id"] for q in reply.json()["items"]]==[hid]
    assert "questions" not in reply.json()["items"][0]
    def save(i):
        return client.post(URL+"/history/"+i+"/save",json={"pool":"school","subject":"英语","owner":"other"})
    assert save(hidden).status_code==403 and save(draft).status_code==400
    assert save(hid).json()=={"saved":2,"duplicates":0}
    assert save(hid).json()=={"saved":0,"duplicates":2}
    questions=client.get("/api/homework/bank").json()["items"]
    q=next(q for q in questions if q["stem"]=="计算 |-5|")
    assert (q["grade"],q["subject"],q["source_scope"],q["source"],q["type"],q["difficulty"],q["score"])==(
        "七年级","数学","七年级绝对值与数轴","教辅","基础","基础",2)
    client.app.dependency_overrides[imports._account]=lambda:("another-school","teacher01")
    assert save(hid).status_code==403
    client.app.dependency_overrides.pop(imports._account)
    roles.clear()
    assert save(hid).status_code==403
    assert client.get(URL+"/history",params={"class_id":"c","subject":"数学"}).status_code==403


def test_history_import_requires_complete_answers_and_accepts_confirmed_exam(history_set):
    from app.domain.teaching import homework_set
    client,db,_,create=history_set
    missing=create(manual_entry=True,questions=[{"stem":"原题","answer":"原答案"},{"stem":"待补题","answer":""}])
    failed=client.post(URL+"/history/"+missing+"/save")
    assert failed.status_code==400 and "第 2 题缺少题干或答案" in failed.text
    assert not client.get("/api/homework/bank").json()["items"]
    exam=create(document_kind="exam")
    homework_set.confirm_set(db,exam)
    assert client.post(URL+"/history/"+exam+"/save").json()=={"saved":2,"duplicates":0}
