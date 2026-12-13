from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
import json
from fastapi.testclient import TestClient
import pytest

from app.core.db import Database
from app.domain.teaching import homework_bank, homework_channel, homework_delivery_portal


URL = "/api/homework/exam-bank/draw"


def question(label, stem, **values):
    return {"stem": stem, "type": label, "score": 5, "answer": "答案", "difficulty": "简单",
            "knowledge_point": "绝对值", **values}


def test_import_dedup_draw_and_replace(client, settings):
    payload = {"import_only": True, "subject": "数学", "grade": "七年级", "questions": [
        question("选择题", "数轴题 A. 甲 B. 乙"), question("选择题", "数轴题 A. 乙 B. 甲"),
        question("填空题", "|-3| = ____"), question("解答题", "请说明作答依据", score=8),
        question("选择题", "数轴题 A. 甲 B. 乙", answer="另一版本"),
        question("选择题", "高难练习", difficulty="难")]}
    base = "/api/homework/bank"
    assert client.post(base, json=payload).json() == {"saved": 5, "duplicates": 1}
    assert client.post(base, json=payload).json() == {"saved": 0, "duplicates": 6}
    form = {"pool":"private","grade":"七年级","subject":"数学","scope":"绝对值","difficulty":"easy",
            "counts":{"choice":1,"fill":1,"solution":1}}
    paper = client.post(URL, json=form).json()["questions"]
    assert [q["no"] for q in paper] == [1,2,3]
    assert [q["type"] for q in paper] == ["选择题","填空题","解答题"]
    assert [q["score"] for q in paper] == [5,5,8]
    used = [q["stem"] for q in paper]
    replacement = client.post(URL, json={**form,"counts":{"choice":1},"exclude_stems":used}).json()["questions"][0]
    assert replacement["type"]=="选择题" and replacement["stem"] not in used
    too_few = client.post(URL, json={**form,"exclude_stems":[*used,replacement["stem"]]})
    assert too_few.status_code==400 and "可用 0" in too_few.text
    for key, value in (("scope","古诗"),("grade","高二"),("subject","语文"),("pool","nonsense")):
        assert client.post(URL,json={**form,key:value}).status_code==400
    for actor in (("another-school","teacher01"),("demo","teacher02")):
        client.app.dependency_overrides[homework_bank.identity] = lambda: actor
        assert client.get(base).json()["items"]==[]
        assert client.post(URL,json=form).status_code==400
        assert client.post(base,json=payload).json()["saved"]==5


def test_draw_keeps_ungraded_legacy_questions(client):
    for grade in ("", "未知", "未标注", "七年级", "五年级"):
        payload = {"subject": "数学", "grade": grade, "questions": [question("填空题", f"{grade}的练习")]}
        assert client.post("/api/homework/bank", json=payload).is_success
    form = {"subject": "数学", "grade": "七年级", "counts": {"fill": 4}}
    paper = client.post(URL, json=form).json()["questions"]
    assert {q["grade"] for q in paper} == {"", "未知", "未标注", "七年级"}
    assert client.post(URL, json={**form, "counts": {"fill": 5}}).status_code == 400


def test_homework_all_sources_dedup_search_and_paging(client, monkeypatch):
    from app.domain.homework_bank_queries import browse_page, candidate_batch
    from app.domain.teaching.homework_exam_bank import TYPES

    local = [question("选择题", f"数轴练习{i:02d}") for i in range(9)]
    school = [*local[5:], question("判断题", "数轴练习10"), question("选择题", "三角形", knowledge_point="几何")]
    assert client.post("/api/homework/bank", json={"subject":"数学", "grade":"七年级", "questions":local}).is_success
    db = client.app.state.db
    db.execute("CREATE TABLE shared(subject TEXT, grade TEXT, stem TEXT, answer TEXT, question TEXT)")
    db.execute_many("INSERT INTO shared VALUES(?,?,?,?,?)", [
        ("数学", "七年级", q["stem"], q["answer"], json.dumps(q,ensure_ascii=False)) for q in school])

    def shared(_request, _db, _settings, *, query, suffix):
        if suffix == "/browse":
            return browse_page(db, "shared", "1=1", (), **query)
        assert suffix == "/candidates"
        return candidate_batch(db, "shared", "1=1", (), **query)
    monkeypatch.setattr(homework_bank, "school_call", shared)
    params = {"pool":"all", "subject":"数学", "grade":"七年级", "scope":"绝对值", "keyword":"数轴"}
    url = "/api/homework/exam-bank/browse"
    pages = [client.get(url, params={**params, "page":page}).json() for page in (1,2,9)]
    assert (pages[0]["total"], pages[0]["pages"], len(pages[0]["items"])) == (10,2,8)
    assert pages[1] == pages[2]
    assert [q["pool"] for q in pages[1]["items"]] == ["private","school"]
    assert client.get(url, params={**params, "keyword":"三角形"}).json()["total"] == 0
    drawn = client.post(URL, json={**params, "count":10}).json()["questions"]
    assert len({q["stem"] for q in drawn}) == 10 and any(q["type"] == "判断题" for q in drawn)
    chosen = client.post(URL, json={**params, "count":8, "question_type":"choice","exclude_stems":[local[0]["stem"]]}).json()["questions"]
    assert len(chosen) == 8 and all(q["type"] == TYPES["choice"] and q["stem"] != local[0]["stem"] for q in chosen)
    assert client.post(URL, json={**params,"count":11}).status_code == 400


def test_homework_all_sources_can_use_private_when_school_is_offline(client):
    assert client.post("/api/homework/bank",json={"subject":"数学","questions":[question("填空题","数轴")] }).is_success
    data = client.post(URL,json={"subject":"数学","count":1}).json()
    assert len(data["questions"]) == 1 and "共享" in data["warning"]
    data = client.get("/api/homework/exam-bank/browse?pool=all").json()
    assert data["total"] == 1 and "共享" in data["warning"]


def test_draw_can_match_original_scope_after_history_import(client):
    payload = {"import_only": True, "subject": "数学", "source_scope": "旧" * 496 + "单元复习",
               "questions": [question("填空题", "3 + 1 = ____", source="原出处")]}
    form = {"subject": "数学", "scope": "单元复习", "counts": {"fill": 1}}
    assert client.post("/api/homework/bank", json=payload).is_success
    result = client.post(URL, json=form).json()["questions"][0]
    assert result["source_scope"] == payload["source_scope"] and result["source"] == "原出处"
    assert client.post("/api/homework/bank", json={**payload, "source_scope": "过" * 501}).status_code == 400


def test_browse_pages_and_bounded_draw(client, monkeypatch):
    db = client.app.state.db
    client.app.dependency_overrides[homework_bank.identity] = lambda: ("schoolA","ownerA")
    insert = "INSERT INTO homework_private_questions VALUES (?,?,?,?,?,?,?)"
    def record(i,owner="ownerA"):
        q = question("选择题" if i%2 else "填空题",f"练习{i:03d}", knowledge_point=f"范围{i%3}")
        return ("schoolA",owner,"历史" if i%3==0 else "数学","七年级" if i%2 else "",q["stem"],q["answer"],json.dumps(q,ensure_ascii=False))
    db.execute_many(insert,[record(i) for i in range(513)]+[record(999,"ownerB")])
    sizes = []
    query = db.query
    def measure(sql,params=()):
        rows = query(sql,params)
        if "subject,grade,question" in sql:sizes.append(len(rows))
        return rows
    monkeypatch.setattr(db,"query",measure)
    url = "/api/homework/exam-bank/browse"
    first = client.get(url).json()
    assert (first["total"],first["pages"],len(first["items"])) == (513,65,8)
    assert set(first["subjects"])=={"数学","历史"} and set(first["grades"])=={"七年级","未标注年级"}
    last = client.get(url,params={"page":999}).json()
    assert (last["page"],len(last["items"]))==(65,1)
    typed = client.get(url,params={"subject":"数学","question_type":"choice","page":3}).json()
    assert typed["question_type"]=="choice" and typed["total"]==171 and typed["page"]==3
    assert len(typed["items"])==8 and all(q["type"]=="选择题" for q in typed["items"])
    filtered = client.get(url,params={"subject":"数学","grade":"未标注年级","scope":"范围2","keyword":"002"}).json()
    assert filtered["total"]==1 and filtered["items"][0]["stem"]=="练习002"
    assert client.get(url,params={"keyword":"x%' OR 1=1"}).json()["total"]==0
    assert max(sizes)==8
    draw = client.post(URL,json={"subject":"数学","scope":"数学","counts":{"choice":22,"fill":17}}).json()["questions"]
    assert len({q["stem"] for q in draw})==39
    assert client.post(URL,json={"subject":"数学","scope":"数学 古诗","counts":{"fill":1}}).status_code==400
    assert max(sizes)==64 and len(sizes)>6


def test_draw_classifies_legacy_objective_calculation_and_compact_options(client):
    stems = ["用乘法分配律计算：(-2+3)×7", "计算：(-3)×(-4)", "计算结果为：A．4 B．6", "计算：3×5=____"]
    payload = {"subject": "数学", "questions": [question("基础", s, kind="objective") for s in stems]}
    assert client.post("/api/homework/bank", json=payload).is_success
    paper = client.post(URL, json={"subject": "数学", "counts": {"solution": 2, "fill": 1, "choice": 1}}).json()["questions"]
    assert {q["stem"]: q["type"] for q in paper} == dict(zip(stems, ["解答题", "解答题", "选择题", "填空题"]))
    typed=client.get("/api/homework/exam-bank/browse",params={"subject":"数学","question_type":"solution"}).json()
    assert typed["total"]==2 and {q["stem"] for q in typed["items"]}==set(stems[:2])
    assert client.get("/api/homework/exam-bank/browse",params={"question_type":"bad"}).status_code==422


def test_concurrent_import_uses_one_copy(client, settings):
    payload={"import_only":True,"subject":"语文","questions":[question("解答题","解释这句诗")]}
    def insert(_):
        db=Database(settings.db_path)
        try:
            return homework_bank.save_questions(payload,None,("test-school","teacher"),db,settings)["saved"]
        finally:
            db.close()
    with ThreadPoolExecutor(max_workers=3) as pool:
        assert sorted(pool.map(insert,range(3)))==[0,0,1]


def test_school_route_reports_center_without_question_bank(client, monkeypatch):
    monkeypatch.setattr(homework_bank.state, "session", lambda *a: {"valid": True, "token": "session"})
    monkeypatch.setattr(client.app.state.center, "get", lambda *a: SimpleNamespace(ok=False, data=None, error="校内中心返回 404"))
    response = client.get("/api/homework/bank?pool=school")
    assert response.status_code == 503
    assert response.json()["error"] == {"code": "school_bank_unavailable",
        "message": "校内中心尚未开通共享题库，暂时无法读取学校题目。可切换到个人题库，或联系学校管理员。"}
    monkeypatch.setattr(client.app.state.center,"get",lambda *a,**kw:SimpleNamespace(ok=True,data={"items":[]},error=""))
    response=client.get("/api/homework/exam-bank/browse",params={"pool":"school","question_type":"choice","subject":"数学"})
    assert response.status_code==200 and response.json()["question_type"]=="choice" and response.json()["total"]==0


@pytest.mark.parametrize("counts", [{}, {"choice":-1},{"bad":2},{"fill":True},{"solution":61},{"fill":"2"}])
def test_invalid_counts(client, counts):
    assert client.post(URL,json={"subject":"数学","counts":counts}).status_code==400


def test_exam_screen_matches_scores_and_hides_answers(client,settings,monkeypatch):
    monkeypatch.setenv("EDU_HOMEWORK_PUBLIC_URL","https://school.example.invalid/")
    cid=client.post("/api/class-edu/classes",json={"name":"演练班"}).json()["id"]
    questions=[question("填空题","一个问题",score=1.25,answer="仅供教师"),question("解答题","再一个问题",score=6.125)]
    sid=client.post("/api/homework/sets",json={"class_id":cid,"document_kind":"exam","scope":"阶段练习",
                                               "subject":"数学","questions":questions}).json()["id"]
    path="/api/homework/sets/"+sid
    assert client.post(path+"/confirm",json={}).is_success
    result=client.post(path+"/publish",json={"mode":"class_screen"}).json()
    assert result["status"]=="sent" and "试卷" in result["note"]
    with TestClient(homework_delivery_portal.create_portal(settings,client.app.state.db)) as public:
        data=public.get("/record",headers={"Authorization":"Bearer "+result["screen_url"].split("#")[-1]}).json()
    assert data["document_kind"]=="exam" and data["total_score"]==7.375
    assert data["questions"]==[{"no":1,"stem":"一个问题","score":1.25},{"no":2,"stem":"再一个问题","score":6.125}]
    message=homework_channel.build_message({"document_kind":"exam","questions":data["questions"]})["markdown"]
    assert "7.375 分" in message and "6.125 分" in message and "仅供教师" not in message
