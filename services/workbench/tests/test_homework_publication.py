"""发布、回执、截止、成绩发布与个人票据的正常路径回归。"""
import base64
import json
import multiprocessing
import sys
import time
import uuid
import urllib.request
from dataclasses import replace
from io import BytesIO
from unittest.mock import patch

import pytest
from docx import Document
from PIL import Image
from fastapi.testclient import TestClient
from app.domain.teaching import homework_delivery_portal, homework_delivery_routes, routes


@pytest.fixture
def sample(client, monkeypatch):
    client.app.state.settings=replace(client.app.state.settings,center_url="https://school.example.invalid",token="synthetic-teacher-session")
    monkeypatch.setattr(routes,"_center_profile",lambda *_:{})
    post=lambda path,data: client.post("/api"+path,json=data).json()
    cid=post("/class-edu/classes",{"name":"模拟六班"})["id"]
    kids=[post(f"/class-edu/classes/{cid}/students",{"name":"模拟"+tag})["id"] for tag in ("甲","乙")]
    for i,sid in enumerate(kids):
        client.app.state.db.execute("INSERT INTO student_parent_map(id,student_id,class_id,parent_userid,created_at,is_subscribe) VALUES(?,?,?,?,?,1)",(str(i),sid,cid,"family"+str(i),"2025-01-01"))
    monkeypatch.setattr(routes,"teacher_profile",lambda *_:{"assignments":[{"class_name":"模拟六班","subject":"数学","role":"subject_teacher"}]})
    def create(size=2, **kwargs):
        data=post("/homework/sets",{"class_id":cid,"scope":"样卷","subject":"数学",
                   "questions":[{"stem":f"练习第{i}题","answer":"1"} for i in range(1,size+1)],**kwargs})
        path="/api/homework/sets/"+data["id"]
        assert client.post(path+"/confirm",json={}).is_success
        return path
    return create,kids


class Reply(BytesIO):
    def __init__(self, **fields):
        super().__init__(json.dumps(dict(sent=True,**fields)).encode())


@pytest.mark.parametrize("kind", ["homework", "exam"])
def test_student_publication_and_optional_parent_notice(client, sample, kind):
    create, kids = sample
    path = create(document_kind=kind)
    db = client.app.state.db
    db.execute("DELETE FROM student_parent_map")
    with patch("urllib.request.urlopen", side_effect=AssertionError("unexpected external call")):
        for _ in range(2):
            result = client.post(path+"/publish", json={"notify_parents":False}).json()
            assert (result["status"],result["parent_status"]) == ("sent","off")
        status = client.get(path+"/delivery-status").json()
        assert [r["channel"] for r in status["deliveries"]] == ["student_portal"]
        assert {s["id"] for s in status["students"]} == set(kids)
    with patch("app.domain.teaching.parent_mapping.sync", return_value={}) as sync:
        notice = client.post(path+"/publish",json={"notify_parents":True}).json()
        assert notice["status"]=="sent" and notice["parent_status"]=="missing_parent_mapping"
        sync.assert_called_once()
    paper = client.get(path).json()
    db.execute("INSERT INTO student_parent_map(id,student_id,class_id,parent_userid,created_at,is_subscribe) VALUES(?,?,?,?,?,1)",
               ("new",kids[0],paper["class_id"],"test-parent","2026-01-01"))
    with patch("urllib.request.urlopen",return_value=Reply()) as relay:
        for _ in range(2):
            notice = client.post(path+"/publish",json={"notify_parents":True}).json()
            assert notice["parent_status"]=="sent"
        relay.assert_called_once()
    desk = client.get("/api/homework/desk").json()
    assert any(s["id"]==paper["id"] and s["delivery_state"]=="sent" for s in desk["exams" if kind=="exam" else "items"])


def test_portal_requires_existing_teacher_database(settings):
    with pytest.raises(RuntimeError,match="找不到教师数据库"):
        with TestClient(homework_delivery_portal.create_portal(settings)):
            pass
    assert not settings.db_path.exists()


def _deliver_from_process(path, set_id, barrier, events):
    from app.core.db import Database
    from app.domain.teaching import homework_delivery, homework_set
    db=Database(path)
    class DemoChannel:
        name="test-receiver"
        def publish(self, *, delivery):
            events.put("arrived")
            time.sleep(.15)
            return {"status":"sent","note":"模拟收件端已收到"}
    try:
        paper=homework_set.get_set(db,set_id)
        barrier.wait(timeout=15)
        info=homework_delivery.dispatch(db,paper,{"id":uuid.uuid4().hex,"mode":"class_parents"},DemoChannel())
        events.put(info["status"])
    finally:
        db.close()


def test_same_delivery_from_two_processes(client,sample,settings):
    create,_=sample
    set_id=create().split("/")[-1]
    ctx=multiprocessing.get_context("spawn")
    events,barrier=ctx.Queue(),ctx.Barrier(2)
    workers=[ctx.Process(target=_deliver_from_process,args=(settings.db_path,set_id,barrier,events)) for _ in range(2)]
    try:
        for w in workers: w.start()
        for w in workers:
            w.join(25)
            assert w.exitcode==0
        results=[events.get(timeout=2) for _ in range(3)]
        assert results.count("arrived")==1 and "sent" in results
        assert client.app.state.db.scalar("SELECT COUNT(*) FROM homework_deliveries WHERE set_id=?", (set_id,))==1
    finally:
        for w in workers:
            if w.is_alive(): w.terminate();w.join()
        events.close()


def _student_process(settings, authorization, pipe):
    with TestClient(homework_delivery_portal.create_portal(settings)) as student:
        for _ in range(2):
            if pipe.recv()!="read":
                break
            doc=student.get("/record",headers={"Authorization":authorization}).json()
            pipe.send(doc.get("grade"))
    pipe.close()


def test_class_ticket_student_upload_and_grade_privacy(client,sample,settings,monkeypatch):
    create,kids=sample
    path=create(size=1)
    db=client.app.state.db
    for i,sid in enumerate(kids,1):
        db.execute("UPDATE class_edu_students SET student_no=? WHERE id=?", (f"00{i}",sid))
    class_id=db.scalar("SELECT class_id FROM class_edu_students WHERE id=?", (kids[0],))
    monkeypatch.setenv("EDU_HOMEWORK_PUBLIC_URL","https://school.example.invalid/student/")
    def make_code():
        r=client.post(path+"/class-ticket")
        assert r.is_success,r.text
        data=r.json()
        assert data["url"].startswith("https://school.example.invalid/student/#class.") and not data["local_only"]
        assert data["qr"].startswith("data:image/png;base64,")
        return {"Authorization":"Bearer "+data["url"].split("#")[1]}
    first=make_code()
    individual=client.post(path+"/student-ticket",json={"student_id":kids[0]}).json()["url"].split("#")[1]
    image=BytesIO()
    Image.new("RGB",(80,60),"white").save(image,format="PNG")
    with TestClient(homework_delivery_portal.create_portal(settings,db)) as portal:
        def claim(shared,name,number):
            return portal.post("/class-claim",headers=shared,json={"name":name,"student_no":number})
        def photo(headers):
            return portal.post("/photo",headers={**headers,"Content-Type":"image/png"},content=image.getvalue())
        public=portal.get("/record",headers=first).json()
        assert public["mode"]=="class" and set(public)=={"mode","scope","due_at","allow_late","questions"}
        assert set(public["questions"][0])=={"no","stem"}
        assert photo(first).status_code==401
        assert claim(first,"模拟乙","001").status_code==401
        # 学号可以留空（按姓名核对），但姓名必须对得上本班学生
        assert claim(first,"查无此人","").status_code==401
        latekid=client.post(f"/api/class-edu/classes/{class_id}/students",json={"name":"后来加入","student_no":"003"})
        assert latekid.is_success and claim(first,"后来加入","003").status_code==401
        other=client.post("/api/class-edu/classes",json={"name":"其他验收班"}).json()["id"]
        client.post(f"/api/class-edu/classes/{other}/students",json={"name":"班外学生","student_no":"001"})
        assert claim(first,"班外学生","001").status_code==401
        a={"Authorization":"Bearer "+claim(first,"模拟甲","001").json()["token"]}
        b={"Authorization":"Bearer "+claim(first,"模拟乙","002").json()["token"]}
        assert portal.get("/record",headers=b).json()["mode"]=="submit"
        a1,b1=photo(a).json(),photo(b).json()
        assert a1["id"]!=b1["id"] and not a1["duplicate"] and not b1["duplicate"]
        for _ in range(100):
            if len(client.get(path+"/submissions").json()["items"])>=2:
                break
            time.sleep(0.05)
        assert photo(a).json()=={**a1,"duplicate":True}
        assert client.get(path+"/delivery-status").json()["missing"]==[]
        def accept(rid,sid):
            return client.post(path+"/receipts/accept",json={"ids":[rid],"student_id":sid,"answers":[{"no":1,"answer":"1"}]})
        assert accept(a1["id"],kids[1]).status_code==400
        assert accept(a1["id"],kids[0]).is_success and accept(b1["id"],kids[1]).is_success
        # 回执可能已自动判分（老师核对走 duplicate 分支），此时没有待批改的提交
        assert client.post(path+"/grade").json()["graded"] in (0, 2)
        assert client.post(path+"/grades/confirm").json()["confirmed"]==2
        assert client.post(path+"/grades/publish").json()["published"]==2
        assert "grade" not in portal.get("/record",headers=a).json()
        assert "grade" not in portal.get("/record",headers=first).json()
        assert portal.get("/record",headers={"Authorization":"Bearer "+individual}).json()["grade"]["total_score"]==1
        assert client.patch(path+"/deadline",json={"due_at":"2000-01-01T00:00:00Z","allow_late":False}).is_success
        assert photo(b).status_code==409 and claim(first,"模拟甲","001").status_code==409
        assert client.patch(path+"/deadline",json={"allow_late":True}).is_success
        second=make_code()
        assert portal.get("/record",headers=first).status_code==401 and photo(a).status_code==401
        latest={"Authorization":"Bearer "+claim(second,"模拟甲","001").json()["token"]}
        assert client.delete(path+"/class-ticket").json()["revoked"]==1
        assert claim(second,"模拟甲","001").status_code==401 and photo(latest).status_code==401
        assert portal.get("/record",headers={"Authorization":"Bearer "+individual}).is_success
    for params in ({"layer":"top"},{"layer":"middle"},{"layer":"bottom"},{"student_id":kids[0]}):
        assert client.post(create(**params)+"/class-ticket").status_code==400


def test_separate_student_process_observes_only_released_grade(client,sample,settings,monkeypatch):
    create,kids=sample
    p=create()
    client.post(p+"/submissions",json={"student_id":kids[0],"answers":[{"no":1,"answer":"1"},{"no":2,"answer":"1"}]})
    assert client.post(p+"/grade").is_success and client.post(p+"/grades/confirm").is_success
    monkeypatch.setenv("EDU_HOMEWORK_PUBLIC_URL","https://school.example.invalid/portal/")
    token=client.post(p+"/student-ticket",json={"student_id":kids[0]}).json()["url"].split("#")[-1]
    ctx=multiprocessing.get_context("spawn")
    local,remote=ctx.Pipe()
    process=ctx.Process(target=_student_process,args=(settings,"Bearer "+token,remote))
    process.start();remote.close()
    try:
        local.send("read")
        assert local.poll(20) and local.recv() is None
        assert client.post(p+"/grades/publish").json()["published"]==1
        local.send("read")
        assert local.poll(20) and local.recv()["total_score"]==2
        process.join(10)
        assert process.exitcode==0
    finally:
        local.close()
        if process.is_alive(): process.terminate();process.join()


@pytest.mark.parametrize("mode", ["class_parents","school_file"])
def test_delivery_whole_paper_partial_and_retry_only_failed(client,sample,mode):
    create,kids=sample
    p=create(22)
    calls=[]
    def receiver(req,timeout):
        payload=json.loads(req.data)
        calls.append(payload)
        return Reply(invalid_parent_userid=["family1"] if len(calls)==1 else [])
    opts={"mode":mode,"channel":"wecom_parent_app"}
    with patch("urllib.request.urlopen",side_effect=receiver):
        resp=client.post(p+"/publish",json=opts)
        assert resp.is_success,resp.text
        first=resp.json()
        assert first["status"]=="partial" and first["sent_count"]==1 and first["invalid_parent_userid"]==["family1"]
        assert client.post(p+"/publish",json=opts).json()["id"]==first["id"] and len(calls)==1
        if mode=="class_parents":
            assert "练习第22题" in calls[0]["content"]
        else:
            paragraphs=Document(BytesIO(base64.b64decode(calls[0]["content_base64"]))).paragraphs
            assert any("练习第22题" in par.text for par in paragraphs)
        done=client.post(p+"/publish",json={**opts,"request_id":first["id"]}).json()
    assert done["status"]=="sent" and done["sent_count"]==2 and calls[1]["parent_userid"]==["family1"]


def test_lost_receipt_hold_until_teacher_reconciles(client,sample):
    create,_=sample
    p=create()
    opts={"channel":"wecom_parent_app"}
    with patch("urllib.request.urlopen",side_effect=TimeoutError()) as external:
        assert client.post(p+"/publish",json=opts).status_code==502
        retry=client.post(p+"/publish",json=opts).json()
        assert retry["status"]=="unknown" and external.call_count==1
        reconciled=client.post(p+"/deliveries/"+retry["id"]+"/reconcile",json={"received":True})
        assert reconciled.json()["status"]=="sent"
        assert client.post(p+"/publish",json=opts).json()["status"]=="sent" and external.call_count==1


def test_deadlines_roster_release_and_private_portal(client,sample,settings,monkeypatch):
    create,kids=sample
    p=create()
    options={"due_at":"2000-01-01T12:00:00+08:00","allow_late":False,"channel":"manual"}
    assert client.post(p+"/publish",json=options).is_success
    answers=lambda sid,answer:{"student_id":sid,"create_only":True,"answers":[{"no":1,"answer":"1"},{"no":2,"answer":answer}]}
    assert client.post(p+"/submissions",json=answers(kids[0],"1")).status_code==409
    status=client.get(p+"/delivery-status").json()
    assert {s["id"] for s in status["missing"]}==set(kids)
    assert client.patch(p+"/deadline",json={"allow_late":True}).is_success
    for sid,ans in zip(kids,["1","2"]):
        rec=client.post(p+"/submissions",json=answers(sid,ans))
        assert rec.is_success and rec.json()["is_late"]
    assert client.get(p+"/delivery-status").json()["late"]==2
    assert client.post(p+"/grade",json={}).json()["graded"]==2
    assert client.post(p+"/grades/confirm",json={}).json()["confirmed"]==2
    assert client.get(p+"/delivery-status").json()["ready"]==2
    monkeypatch.setenv("EDU_HOMEWORK_PUBLIC_URL","https://school.example.invalid/homework/")
    def ticket(s):
        resp=client.post(p+"/student-ticket",json={"student_id":s})
        assert resp.is_success,resp.text
        info=resp.json()
        assert info["qr"].startswith("data:image/png;base64,") and not info["local_only"]
        return {"Authorization":"Bearer "+info["url"].split("#")[1]}
    headers=[ticket(k) for k in kids]
    app=homework_delivery_portal.create_portal(settings,client.app.state.db)
    with TestClient(app) as public:
        assert public.get("/").is_success
        assert public.get("/record").status_code==401
        assert public.get("/api/homework/desk").status_code==404
        assert all(public.get("/record",headers=h).json()["grade"] is None for h in headers)
        assert client.post(p+"/grades/publish",json={}).json()["published"]==2
        assert client.post(p+"/grades/publish",json={}).json()["published"]==0
        for h,score in zip(headers,[2,1]):
            rec=public.get("/record",headers=h).json()
            assert rec["grade"]["total_score"]==score and set(rec["questions"][0])=={"no","stem"}
        # 两名学生都已交过卷，换一名未提交的学生验证「首次上传成功、重复上传标记重复」
        fresh_class = client.app.state.db.scalar("SELECT class_id FROM class_edu_students WHERE id=?", (kids[0],))
        fresh = client.post(f"/api/class-edu/classes/{fresh_class}/students", json={"name":"模拟丙"}).json()["id"]
        client.app.state.db.execute("INSERT OR IGNORE INTO homework_assigned_students(set_id,student_id,name) VALUES(?,?,?)", (p.rsplit("/",1)[-1], fresh, "模拟丙"))
        fresh_header = ticket(fresh)
        assert public.post("/photo",headers={**fresh_header,"content-type":"image/jpeg"},content=b"a"*(3*1024*1024+1)).status_code==400
        image = BytesIO()
        Image.new("RGB",(400,300),"white").save(image,format="PNG")
        for duplicate in (False,True):
            receipt=public.post("/photo",headers={**fresh_header,"content-type":"image/png"},content=image.getvalue())
            assert receipt.is_success,receipt.text
            assert receipt.json()["duplicate"] is duplicate
        ticket(kids[0])
        assert public.get("/record",headers=headers[0]).status_code==401
        assert client.delete(p+"/student-ticket/"+kids[1]).is_success
        assert public.get("/record",headers=headers[1]).status_code==401


def test_long_text_sends_complete_file(client,sample):
    create,_=sample
    p=create(22)
    with patch("app.domain.teaching.homework_channel.build_message",return_value={"markdown":"试"*1000}),patch("urllib.request.urlopen",return_value=Reply()) as relay:
        r=client.post(p+"/publish",json={"channel":"wecom_parent_app"})
    assert r.is_success and r.json()["channel"]=="wecom_parent_file"
    request=relay.call_args.args[0]
    assert request.full_url.endswith("send-parent-file")


def test_selected_question_multi_class_retry(client,sample,monkeypatch):
    create,kids=sample
    p=create()
    a=client.get(p).json()["class_id"]
    b=client.post("/api/class-edu/classes",json={"name":"模拟七班"}).json()["id"]
    child=client.post("/api/class-edu/classes/"+b+"/students",json={"name":"模拟丙"}).json()["id"]
    monkeypatch.setattr(routes,"teacher_profile",lambda *_:{"assignments":[{"class_name":name,"subject":"数学","role":"subject_teacher"} for name in ("模拟六班","模拟七班")]})
    payload={"channel":"wecom_parent_app","class_ids":[a,b],"question_nos":[2]}
    with patch("urllib.request.urlopen",side_effect=lambda *a,**k:Reply()) as sender:
        first=client.post(p+"/publish-selection",json=payload).json()["items"]
        assert [s["status"] for s in first]==["sent","error"] and sender.call_count==1
        client.app.state.db.execute("INSERT INTO student_parent_map(id,student_id,class_id,parent_userid,created_at,is_subscribe) VALUES(?,?,?,?,?,1)",("other",child,b,"family2","2025-01-01"))
        second=client.post(p+"/publish-selection",json=payload).json()["items"]
        assert [s["status"] for s in second]==["sent","sent"] and sender.call_count==2
        third=client.post(p+"/publish-selection",json=payload).json()["items"]
        assert sender.call_count==2 and [s["set_id"] for s in first]==[s["set_id"] for s in third]
        for row in second:
            selected=client.get("/api/homework/sets/"+row["set_id"]).json()
            assert [(q["no"],q["stem"]) for q in selected["questions"]]==[(1,"练习第2题")]
    assert first[0]["set_id"]!=first[1]["set_id"] and len(client.get(p).json()["questions"])==2


def test_local_qr_opens_real_student_listener(client,sample,monkeypatch):
    create,kids=sample
    monkeypatch.delenv("EDU_HOMEWORK_PUBLIC_URL",raising=False)
    monkeypatch.setenv("EDU_HOMEWORK_LOCAL_PORT","0")
    p=create()
    t=client.post(p+"/student-ticket",json={"student_id":kids[0]}).json()
    base,key=t["url"].split("#")
    assert t["local_only"] and base.startswith("http://127.0.0.1:")
    import zxingcpp
    image = Image.open(BytesIO(base64.b64decode(t["qr"].split(",")[1])))
    assert zxingcpp.read_barcode(image).text == t["url"]
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(base,timeout=5) as response:
        assert "我的作业" in response.read().decode("utf8")
    with opener.open(urllib.request.Request(base+"record",headers={"Authorization":"Bearer "+key}),timeout=5) as response:
        assert json.loads(response.read())["scope"]=="样卷"


@pytest.mark.parametrize("backend", ["qrcode", "opencv", "qrcode-only"])
def test_qr_png_at_native_and_narrow_widths(backend, monkeypatch):
    import hashlib
    import zxingcpp
    if backend == "opencv":
        monkeypatch.setitem(sys.modules, "qrcode", None)
    if backend == "qrcode-only":
        monkeypatch.setitem(sys.modules, "cv2", None)
    # These deterministic, unissued fixtures include finder failures from both old encoders.
    for fixture in (7, 21, 31, 92, 93):
        data = hashlib.sha256(f"unissued-example-{fixture}".encode()).digest()
        base = "https://homework.example.invalid/student/#" if fixture % 2 else "http://127.0.0.1:49165/#"
        url = base + base64.urlsafe_b64encode(data).decode().rstrip("=")
        image = Image.open(BytesIO(homework_delivery_routes._qr(url)))
        assert image.format == "PNG" and image.width == image.height
        for size in (image.width, 180):
            rendered = image.resize((size, size), Image.Resampling.NEAREST)
            assert zxingcpp.read_barcode(rendered).text == url
        if backend != "qrcode-only":
            import cv2
            import numpy as np
            assert cv2.QRCodeDetector().detectAndDecode(np.asarray(image))[0] == url

