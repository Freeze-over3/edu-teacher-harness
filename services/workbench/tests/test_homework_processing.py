from base64 import b64encode
import hashlib
from io import BytesIO
from threading import Event
import time

from docx import Document
from openpyxl import Workbook
from pptx import Presentation

from app.domain.teaching import homework_grading, routes
from app.domain.teaching.homework_uploads import CHUNK


def classroom(client, monkeypatch):
    cl = client.post("/api/class-edu/classes",json={"name":"验收班"}).json()["id"]
    ids = [client.post(f"/api/class-edu/classes/{cl}/students",json={"name":n}).json()["id"] for n in ("样例甲","样例乙")]
    monkeypatch.setattr(routes,"teacher_profile",lambda *args: {"assignments":[{"role":"head_teacher","class_name":"验收班","subject":""}]})
    questions = [{"stem":"第一题","answer":"1","score":2},{"stem":"第二题","answer":"2","score":3}]
    paper = client.post("/api/homework/sets",json={"scope":"两题卷","class_id":cl,"subject":"数学","questions":questions}).json()
    path = "/api/homework/sets/"+paper["id"]
    assert client.post(path+"/confirm").is_success
    return cl,ids,path,questions


def test_parts_resume_and_import(client):
    book=Workbook()
    book.active.append(["题干","答案","分值"])
    book.active.append(["1+1","2",5])
    buf=BytesIO()
    book.save(buf)
    book.close()
    # A legal ZIP comment does not provide 256 KiB. Use an uncompressed OOXML custom part.
    from zipfile import ZipFile, ZIP_STORED
    with ZipFile(buf,"a",ZIP_STORED) as z:
        z.writestr("customXml/padding.xml", b"<p>"+b"x"*CHUNK+b"</p>")
    data=buf.getvalue()
    base="/api/homework/uploads"
    desc={"size":len(data),"name":"带分值题.xlsx","sha256":hashlib.sha256(data).hexdigest()}
    start=client.post(base,json=desc).json()
    uid=start["upload_id"]
    part=lambda i,body: client.put(f"{base}/{uid}/chunks/{i}",json={"content_base64":b64encode(body).decode()})
    assert part(1,data[CHUNK:]).is_success
    assert client.post(f"{base}/{uid}/import-table").status_code==409
    resume=client.post(base,json=desc).json()
    assert resume["upload_id"]==uid and resume["received"]==[1]
    assert part(1,data[CHUNK:]).is_success
    assert part(0,data[:CHUNK]).is_success
    assert client.post(f"{base}/{uid}/import-table").json()["questions"][0]["score"]==5


def test_grade_job_progress_history_and_reports(client, monkeypatch):
    cl, students, path, questions=classroom(client,monkeypatch)
    for who, last in zip(students,["2","0"]):
        assert client.post(path+"/submissions",json={"student_id":who,"answers":[{"no":1,"answer":"1"},{"no":2,"answer":last}],"create_only":True}).is_success
    gate,entered=Event(),Event()
    grade=homework_grading.grade_set

    def held(*args,**kwargs):
        entered.set()
        assert gate.wait(8)
        return grade(*args,**kwargs)

    monkeypatch.setattr(homework_grading,"grade_set",held)
    try:
        job=client.post(path+"/grade-job").json()
        assert entered.wait(2)
        assert job["total"]==2 and client.get(path+"/grade-job").json()["status"]=="running"
        assert client.post(path+"/grade-job").json()["id"]==job["id"]
        from app.domain.teaching.homework_jobs import GradeJobs
        other=GradeJobs(client.app.state.db,client.app.state.center,client.app.state.settings)
        try:
            other.recover()
            assert other.start(path.rsplit("/",1)[-1])["id"]==job["id"]
            assert client.get(path+"/grade-job").json()["status"]=="running"
        finally:
            other.close()
    finally:
        gate.set()
    for _ in range(100):
        status=client.get(path+"/grade-job").json()
        if status["status"]=="completed": break
        time.sleep(.03)
    assert (status["done"],status["written"])==(2,2)
    rows=client.get(path+"/submissions").json()["items"]
    assert sorted((r["total_score"],r["max_score"]) for r in rows)==[(2,5),(5,5)]
    lower=next(r for r in rows if r["total_score"]==2)
    adj=client.patch(path+f"/submissions/{lower['id']}/scores",json={"review_version":lower["review_version"],"scores":[{"no":2,"score":1,"comment":"保留步骤分"}]})
    assert adj.is_success
    assert client.post(path+"/grades/confirm").json()["confirmed"]==2
    assert client.get(path+"/review-insights?published_only=true").json()["confirmed"]==0
    prev=client.get(path+"/review-insights").json()
    assert (prev["confirmed"],prev["mean"],prev["min"],prev["max"])==(2,4,3,5)
    assert prev["pass_rate"]==1 and prev["excellent_rate"]==0.5
    slides=client.post(path+"/review-slides",json={"question_nos":[1,2]})
    assert len(Presentation(BytesIO(slides.content)).slides)==4
    word=client.get(path+f"/submissions/{lower['id']}/grade-document")
    contents=" ".join(p.text for p in Document(BytesIO(word.content)).paragraphs)
    assert "批改与复核记录" in contents and "保留步骤分" in contents and "3 / 5" in contents
    assert client.post(path+"/grades/publish",json={}).is_success
    assert client.get(path+"/review-insights?published_only=true").json()["confirmed"]==2
    assert len(client.get(path+"/students/"+lower["student_id"]+"/history").json()["missed"])==1
    db=client.app.state.db
    db.execute("UPDATE homework_sets SET created_at='2020-01-01T00:00:00Z'")
    for i in range(100):
        assert client.post("/api/homework/sets",json={"scope":"更新草稿","class_id":cl,"subject":"数学","questions":questions}).is_success
    desk=client.get("/api/homework/desk").json()
    assert len(desk["items"])==100 and desk["classes"][0]["month_graded"]==2
    db.execute("UPDATE homework_sets SET due_at=strftime('%Y-%m-%dT%H:%M:%fZ','now','+2 hours') WHERE status='draft'")
    assert client.get("/api/homework/desk").json()["classes"][0]["approaching"]==0
