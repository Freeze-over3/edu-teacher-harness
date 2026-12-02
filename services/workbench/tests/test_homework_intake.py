from base64 import b64encode
from io import BytesIO
import json
import hashlib
from types import SimpleNamespace
from zipfile import ZipFile

import pymupdf
from PIL import Image, ImageDraw, ImageFont
import pytest

from app.core.errors import BadRequest, Conflict
from app.domain.teaching import homework_intake as intake, homework_intake_media as media, homework_photo


def png(mark=1):
    image=Image.new("RGB",(320,180),"white")
    ImageDraw.Draw(image).text((12,12),str(mark),fill="black")
    out=BytesIO();image.save(out,"PNG")
    return out.getvalue()


def fixture(client):
    klass=client.post("/api/class-edu/classes",json={"name":"模拟班"}).json()["id"]
    students=[client.post("/api/class-edu/classes/"+klass+"/students",json={"name":s,"student_no":str(3401+i)}).json()["id"]
              for i,s in enumerate(("甲甲","乙乙","丙丙","丁丁","戊戊","己己"))]
    paper=client.post("/api/homework/sets",json={"class_id":klass,"subject":"数学","scope":"模拟收卷","questions":[{"stem":"1+1","answer":"2"}]}).json()["id"]
    assert client.post("/api/homework/sets/"+paper+"/confirm").is_success
    return client.app.state.db,paper,students


def test_all_receipt_channels_and_recovery(client,settings,monkeypatch):
    db,paper,students=fixture(client)
    # 两次文件夹上传、一个手机收件、整叠扫描两页、群文件一新一重复。
    docs=[intake.receive(db,paper,f"{3401+i}.png",png(i),"folder")[0] for i in range(2)]
    assert not any(r["duplicate"] for r in docs)
    phone=intake.receive_student(db,settings,paper,students[2],"camera.png",b64encode(png(2)).decode())
    with pymupdf.open() as pdf:
        for i in (3,5):
            page=pdf.new_page(width=320,height=180); page.insert_image(page.rect,stream=png(i))
        scans=intake.receive(db,paper,"scanner.pdf",pdf.tobytes(),"scanner")
    assert len(scans)==2 and not any(r["duplicate"] for r in scans)
    packed=BytesIO()
    with ZipFile(packed,"w") as z:
        z.writestr("group/3405.png",png(4));z.writestr("3402.png",png(1))
    group=intake.receive(db,paper,"群.zip",packed.getvalue(),"group")
    assert [r["duplicate"] for r in group]==[False,True]
    assert len(intake.list_receipts(db,paper))==6
    # 文件名只能预填归属；个人凭证已经证实，才从缺交名单扣除。
    assert intake.received_student_ids(db,paper)=={students[2]}
    monkeypatch.setattr(intake.state,"session",lambda *a:{"token":"test","valid":True})
    def ocr(reply):
        monkeypatch.setattr(intake.Center,"post",lambda *a,**kw:SimpleNamespace(ok=True,data={"text":json.dumps(reply,ensure_ascii=False)},error=""))
    ocr({"student_no":"3404","answers":[{"no":1,"answer":"2"}],"text":"1. 2","confidence":0.98})
    scan=scans[0]["id"]
    key=intake.claim(db,paper,scan)
    assert key and not intake.claim(db,paper,scan)
    intake.transcribe(db,settings,paper,scan,key)
    row=intake._receipt(db,paper,scan)
    assert row["student_id"]==students[3] and row["status"]=="review" and not row["note"]
    ocr({"student_no":"","text":"1. 2","confidence":0,"answers":[{"no":1,"answer":"2"}]})
    unknown=scans[1]["id"];intake.transcribe(db,settings,paper,unknown,intake.claim(db,paper,unknown))
    assert not intake._receipt(db,paper,unknown)["student_id"] and "置信度不足" in intake._receipt(db,paper,unknown)["note"]
    assert intake.received_student_ids(db,paper)=={students[2],students[3]}
    assert intake._receipt(db,paper,unknown,"image")["image"].startswith(b"\x89PNG")
    with pytest.raises(BadRequest):
        intake.accept(db,paper,[phone["id"]],students[4],[{"no":1,"answer":"2"}])
    ids=[docs[0]["id"],docs[1]["id"],phone["id"],scan,group[0]["id"],unknown]
    for rid,sid in zip(ids,students):
        result=intake.accept(db,paper,[rid],sid,[{"no":1,"answer":"2"}])
        assert not result["duplicate"]
        assert intake.accept(db,paper,[rid],sid,[{"no":1,"answer":"2"}])=={**result,"duplicate":True}
    assert intake.received_student_ids(db,paper)==set(students)
    assert client.post("/api/homework/sets/"+paper+"/grade").json()["graded"]==6
    assert all(row["total_score"]==1 for row in client.get("/api/homework/sets/"+paper+"/submissions").json()["items"])


def test_multiple_pages_and_conflicting_identifiers(client,settings,monkeypatch):
    db,paper,students=fixture(client)
    row=intake.receive(db,paper,"3401.png",png(1),"files")[0]["id"]
    monkeypatch.setattr(intake.state,"session",lambda *a:{"token":"t","valid":True})
    monkeypatch.setattr(intake.Center,"post",lambda *a,**kw:SimpleNamespace(ok=True,data={"text":"考号 3402\n1. 2"},error=""))
    intake.transcribe(db,settings,paper,row,intake.claim(db,paper,row))
    assert not intake._receipt(db,paper,row)["student_id"] and "不一致" in intake._receipt(db,paper,row)["note"]
    other=intake.receive(db,paper,"另页.png",png(2),"files")[0]["id"]
    sub=intake.accept(db,paper,[row,other],students[0],[{"no":1,"answer":"2"}])
    assert {r["submission_id"] for r in intake.list_receipts(db,paper)}=={sub["id"]}
    extra=intake.receive(db,paper,"补交.png",png(3),"files")[0]["id"]
    with pytest.raises(Conflict):
        intake.accept(db,paper,[extra],students[0],[{"no":1,"answer":"1"}])
    assert intake._receipt(db,paper,extra)["status"]=="queued"


def test_long_image_and_atomic_bad_archive(client):
    db,paper,_=fixture(client)
    with Image.open(BytesIO(png(1))) as a,Image.open(BytesIO(png(2))) as b:
        tall=Image.new("RGB",(320,380),"gray");tall.paste(a,(0,0));tall.paste(b,(0,200))
        stream=BytesIO();tall.save(stream,"PNG")
        pages=list(media.pages("整卷.png",stream.getvalue()))
        assert len(pages)==2 and pages[0][2].tobytes()==a.tobytes() and pages[1][2].tobytes()==b.tobytes()
    stream=BytesIO()
    with ZipFile(stream,"w") as z:
        z.writestr("good.png",png(1));z.writestr("broken.pdf",b"not a PDF")
    with pytest.raises(BadRequest):
        intake.receive(db,paper,"broken.zip",stream.getvalue(),"group")
    assert not intake.list_receipts(db,paper)


def test_background_scan_and_manual_split(client,settings,monkeypatch):
    from app.domain.teaching import homework_scanner as scanner
    db,paper,_=fixture(client)
    config=scanner.configure(db,settings,paper,True)
    from pathlib import Path
    f=Path(config["path"])/"扫描仪输出.pdf"
    with pymupdf.open() as pdf:
        pg=pdf.new_page(width=200,height=200)
        pg.insert_text((20,20),"scan")
        f.write_bytes(pdf.tobytes())
    scanner.scan_once(db,settings)
    assert not intake.list_receipts(db,paper)
    scanner.scan_once(db,settings)
    assert len(intake.list_receipts(db,paper))==1
    scanner.scan_once(db,settings)
    assert len(intake.list_receipts(db,paper))==1
    scanner.configure(db,settings,paper,False)
    (f.parent/"later.pdf").write_bytes(f.read_bytes())
    scanner.scan_once(db,settings)
    assert len(intake.list_receipts(db,paper))==1
    scanner.configure(db,settings,paper,True)
    scanner.scan_once(db,settings)
    rid=intake.list_receipts(db,paper)[0]["id"]
    split=intake.split_page(db,paper,rid,59)["ids"]
    assert len(split)==2 and len(intake.list_receipts(db,paper))==2
    assert all(intake._receipt(db,paper,i)["received_at"]==db.scalar("SELECT received_at FROM homework_receipts WHERE id=?",(rid,)) for i in split)
    with pytest.raises(BadRequest): intake.split_page(db,paper,split[0],0)


def test_paper_arrival_time_survives_review_after_deadline(client,settings):
    db,paper,students=fixture(client)
    deadline="2020-06-01T12:00:00+00:00"
    before="2020-06-01T11:59:58+00:00"
    after="2020-06-01T12:00:03+00:00"
    db.execute("UPDATE homework_sets SET due_at=?,allow_late=0 WHERE id=?",(deadline,paper))
    page=intake.receive(db,paper,"3401.png",png(1),"scanner",received_at=before)[0]["id"]
    result=intake.accept(db,paper,[page],students[0],[{"no":1,"answer":"2"}])
    assert db.scalar("SELECT submitted_at FROM homework_submissions WHERE id=?",(result["id"],))==before
    late=intake.receive(db,paper,"3402.png",png(2),"scanner",received_at=after)[0]["id"]
    assert students[1] not in intake.received_student_ids(db,paper)
    with pytest.raises(Conflict) as error:
        intake.accept(db,paper,[late],students[1],[{"no":1,"answer":"2"}])
    assert error.value.code=="deadline_passed" and intake._receipt(db,paper,late)["status"]=="queued"
    db.execute("UPDATE homework_sets SET allow_late=1 WHERE id=?",(paper,))
    accepted=intake.accept(db,paper,[late],students[1],[{"no":1,"answer":"2"}])
    assert db.scalar("SELECT is_late FROM homework_submissions WHERE id=?",(accepted["id"],))==1


def test_superscript_geometry_keeps_baseline_digits():
    # 人工合成的非相同字号、不同公式。像素位置决定是否是上标。
    results=[]
    for raised in (True,False):
        image=Image.new("L",(180,80),"white")
        d=ImageDraw.Draw(image)
        font=ImageFont.load_default(size=34)
        small=ImageFont.load_default(size=23 if raised else 34)
        d.text((4,24),"y",font=font,fill=0)
        d.text((23,9 if raised else 24),"3",font=small,fill=0)
        d.text((60,24),"+4",font=font,fill=0)
        buf=BytesIO();image.save(buf,"PNG")
        r=homework_photo.review_text(buf.getvalue(),{"engine":"offline"},"y3 +4")
        assert r["requires_review"]
        results.append(r["text"])
    assert results==["y³ +4","y3 +4"]


def test_deployed_teacher_routes_without_external_messages(client, settings, monkeypatch):
    from app.domain.teaching import routes
    db,paper,students=fixture(client)
    monkeypatch.setattr(routes,"teacher_profile",lambda *a:{"assignments":[{"role":"subject_teacher","class_name":"模拟班","subject":"数学"}]})
    raw=png(4)
    uploads="/api/homework/uploads"
    new=client.post(uploads,json={"name":"3405.png","size":len(raw),"sha256":hashlib.sha256(raw).hexdigest()})
    assert new.is_success
    uid=new.json()["upload_id"]
    assert client.put(uploads+"/"+uid+"/chunks/0",json={"content_base64":b64encode(raw).decode()}).is_success
    base="/api/homework/sets/"+paper+"/receipts"
    rid=client.post(base,json={"upload_id":uid,"channel":"files"}).json()["items"][0]["id"]
    assert client.get(base).json()["items"][0]["student_id"]==students[4]
    assert client.get(base+"/"+rid+"/image").headers["content-type"]=="image/png"
    monkeypatch.setattr(intake.state,"session",lambda *a:{"valid":True,"token":"simulated"})
    monkeypatch.setattr(intake.Center,"post",lambda *a,**kw:SimpleNamespace(ok=True,data={"text":"考号 3405\n1. 2"},error=""))
    assert client.post(base+"/read",json={"ids":[rid]}).json()["started"]==1
    item=client.get(base).json()["items"][0]
    assert item["status"]=="review" and item["answers"]==[{"no":1,"answer":"2"}]
    result=client.post(base+"/accept",json={"ids":[rid],"student_id":students[4],"answers":item["answers"]})
    assert result.is_success,result.text
    assert client.get(base).json()["items"][0]["status"]=="submitted"

