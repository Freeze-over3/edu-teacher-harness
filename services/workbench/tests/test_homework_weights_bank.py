"""加权评分、教师复核、题库存取与模板历史的回归用例。"""
from base64 import b64encode
from io import BytesIO
import json

from openpyxl import Workbook

from app.domain.teaching import homework_grading


def test_grading_gateway_auth_and_objective_answers(monkeypatch):
    from app.core.config import Settings
    from app.domain.center import Center
    import httpx
    def respond(url, *, json, headers, timeout):
        assert url=="https://school.invalid/api/llm/v1/messages"
        assert headers=={"x-api-key":"sample", "anthropic-version":"2023-06-01", "x-edu-data-class":"private"}
        return httpx.Response(200,request=httpx.Request("POST",url),json={"content":[]})
    monkeypatch.setattr(homework_grading.httpx,"post",respond)
    assert homework_grading._score_response(Center(Settings(center_url="https://school.invalid")),"sample",{})=={"content":[]}
    grade=homework_grading._rule_grade
    assert grade("AC","c,a","多选","数学")
    assert not grade("m","M","填空","数学")
    assert not grade("now here","nowhere","填空","英语")
    assert grade("Monday","monday","填空","英语") is None
    assert grade("1米","100厘米","填空","数学") is None
    assert grade("2(x+1)","2x+2","填空","数学") is None
    assert grade("1/3","0.3333333") and not grade("0","0.0000001")
    result=[{"no":2,"points":1,"confidence":0.99,"steps":[{"label":"移项","points":1},{"label":"计算","points":0}]}]
    monkeypatch.setattr(homework_grading,"_score_response",lambda *args:{"content":[{"type":"text","text":json.dumps(result)}]})
    proposal=homework_grading._llm_grade(Center(Settings()),"",[{"no":2,"stem":"解方程","answer":"3","score":2}],{2:"只移项"},[])[2]
    assert proposal["score"]==.5 and [s["score"] for s in proposal["steps"]]==[.5,0]


def table():
    book = Workbook()
    book.active.append(["题干", "答案", "题型", "分值", "标签", "来源"])
    for i, score in enumerate([1, 1, 2, 2, 3, 3, 4, 4]):
        book.active.append([f"计算 {i}+1", str(i + 1), "填空", score, "整数、加法", "自编"])
    output = BytesIO()
    book.save(output)
    book.close()
    return output.getvalue()


def weighted_case(client, excel):
    base = "/api/homework"
    parsed = client.post(base + "/import-table", json={"name": "复测.xlsx", "content_base64": b64encode(excel).decode()})
    assert parsed.status_code == 200, parsed.text
    qs = parsed.json()["questions"]
    assert [q["score"] for q in qs] == [1, 1, 2, 2, 3, 3, 4, 4]
    assert all(q["source"] and q["tags"] for q in qs)
    class_id = client.post("/api/class-edu/classes", json={"name":"加权验收班"}).json()["id"]
    kids=[client.post(f"/api/class-edu/classes/{class_id}/students", json={"name":f"学生{n}"}).json()["id"] for n in ("8","4")]
    saved = client.post(base + "/sets", json={"class_id": class_id, "subject":"数学", "scope":"验收", "questions":qs}).json()
    path = base + "/sets/" + saved["id"]
    restored = client.get(path).json()["questions"]
    assert [(q["score"],q["tags"],q["source"]) for q in restored] == [(q["score"],q["tags"],q["source"]) for q in qs]
    assert client.post(path + "/confirm").is_success
    for kid, count in zip(kids, [8,4]):
        answers = [{"no": i, "answer": q["answer"] if i <= count else "错"} for i, q in enumerate(qs, 1)]
        assert client.post(path + "/submissions", json={"student_id": kid, "answers": answers}).is_success
    assert client.post(path + "/grade").json()["graded"] == 2
    subs = client.get(path + "/submissions").json()["items"]
    assert sorted((s["total_score"], s["max_score"]) for s in subs) == [(6,20), (20,20)]


def test_weighted_import_round_trip(client):
    weighted_case(client, table())


def test_structured_formula_export():
    from zipfile import ZipFile
    from lxml import etree
    from app.domain.teaching.homework_file import build_docx
    stem=r"计算 $\frac{x^{2}}{\sqrt{y_{1}}}$。"
    body,_=build_docx({"questions":[{"no":1,"score":4,"stem":stem}]})
    with ZipFile(BytesIO(body)) as doc:
        root=etree.fromstring(doc.read("word/document.xml"))
    ns={"m":"http://schemas.openxmlformats.org/officeDocument/2006/math"}
    for node in ["f","sSup","rad","sSub"]:
        assert len(root.xpath(f"//m:oMath//m:{node}",namespaces=ns))==1


def test_subjective_steps_and_incomplete_answers(client, monkeypatch):
    class_id = client.post("/api/class-edu/classes", json={"name":"主观验收班"}).json()["id"]
    student_id = client.post(f"/api/class-edu/classes/{class_id}/students", json={"name":"学生例"}).json()["id"]
    paper = client.post("/api/homework/sets", json={"class_id":class_id, "subject":"数学", "scope":"主观验收", "questions":[
        {"stem":"写出步骤","kind":"subjective","answer":"第一步；第二步","score":4},
        {"stem":"换算","answer":"1/2"},{"stem":"补充","answer":"A"}]}).json()
    path = "/api/homework/sets/" + paper["id"]
    assert client.post(path+"/confirm").is_success
    assert client.post(path+"/submissions",json={"student_id":student_id,"answers":[{"no":1,"answer":"第一步"},{"no":2,"answer":"0.5"}]}).is_success
    result = [{"no":1,"score":0.5,"confidence":0,"steps":[0.5,0.0],"rationale":"完成第一步"}]
    monkeypatch.setattr(homework_grading,"_score_response",lambda *a: {"content":[{"type":"text","text":json.dumps(result)}]})
    assert client.post(path+"/grade").json()["graded"]==1
    sub = client.get(path+"/submissions").json()["items"][0]
    q1,q2,q3 = sub["grade"]
    assert (q1["score"],q1["max"],q1["confidence"],q1["verdict"])==(2,4,0,"manual")
    assert [step["score"] for step in q1["steps"]]==[2,0]
    assert q2["verdict"]=="correct" and q3["verdict"]=="manual"
    assert client.post(path+"/grades/confirm").status_code==409
    adjusted=client.patch(path+f"/submissions/{sub['id']}/scores",json={"review_version":sub["review_version"],"scores":[
        {"no":1,"score":2.5,"comment":"按步骤核定"},{"no":3,"score":0}]}).json()
    assert adjusted["grade"][0]["teacher_comment"]=="按步骤核定"
    assert adjusted["total_score"]==3.5 and adjusted["max_score"]==6
    assert client.post(path+"/grades/confirm").is_success
    assert client.get(path+"/stats").json()["per_question"][0]["correct_rate"]==0


def test_bank_and_version_history(client):
    base="/api/homework"
    q={"stem":"运算","answer":"2","score":3,"tags":["加法"],"source":"自编","difficulty":"easy","type":"填空"}
    payload={"subject":"数学","grade":"六年级","questions":[q]}
    assert client.post(base+"/bank",json=payload).json()["saved"]==1
    assert client.post(base+"/bank",json=payload).json()["saved"]==1
    items=client.get(base+"/bank").json()["items"]
    assert len(items)==1 and (items[0]["pool"],items[0]["grade"],items[0]["score"])==("private","六年级",3)
    body={**payload,"title":"计算练习"}
    assert client.post(base+"/templates",json=body).json()["version"]==1
    assert client.post(base+"/templates",json=body).status_code==409
    body.update(expected_version=1,questions=[{**q,"score":5}])
    assert client.post(base+"/templates",json=body).json()["version"]==2
    snapshots=client.get(base+"/templates").json()["items"]
    assert [(r["version"],r["questions"][0]["score"]) for r in snapshots]==[(2,5),(1,3)]

    edit={**payload,"previous":items[0],"questions":[{**q,"stem":"编辑后","score":4}]}
    assert client.post(base+"/bank",json=edit).is_success
    assert client.post(base+"/bank",json=edit).status_code==409
    assert [(r["stem"],r["score"]) for r in client.get(base+"/bank").json()["items"]]==[("编辑后",4)]


def test_recover_completed_paper_only(client,monkeypatch):
    from app.domain.teaching import routes
    base="/api/homework"
    name="回收测试班"
    monkeypatch.setattr(routes,"teacher_profile",lambda *a: {"assignments":[{"class_name":name,"role":"subject_teacher","subject":"数学"}]})
    klass=client.post("/api/class-edu/classes",json={"name":name,"grade":"六年级"}).json()["id"]
    sid=client.post(f"/api/class-edu/classes/{klass}/students",json={"name":"模拟学生"}).json()["id"]
    item=client.post(base+"/sets",json={"class_id":klass,"scope":"套题历史","subject":"数学","questions":[{"stem":"写成小数","answer":"$\\frac{1}{2}$","score":2}]}).json()
    path=base+"/sets/"+item["id"]
    assert client.post(path+"/confirm").is_success
    assert client.get(base+"/bank/completed-sets").json()["items"]==[]
    assert client.post(path+"/submissions",json={"student_id":sid,"answers":[{"no":1,"answer":"0.5"}]}).is_success
    assert client.post(path+"/grade").is_success
    assert client.get(path+"/submissions").json()["items"][0]["total_score"]==2
    assert client.post(path+"/grades/confirm").is_success
    assert [r["id"] for r in client.get(base+"/bank/completed-sets").json()["items"]]==[item["id"]]
    for _ in range(2):
        assert client.post(base+"/bank/completed-sets/"+item["id"]).is_success
    rows=client.get(base+"/bank").json()["items"]
    assert len(rows)==1 and rows[0]["source"]=="套题历史" and rows[0]["score"]==2
