"""校级题库使用校内资料接口。全部网络边界由内存夹具代替。"""
import json
from types import SimpleNamespace

import pytest

from app.domain.teaching import homework_bank, routes


BANK = "/api/homework/bank"
EXAMS = "/api/homework/exam-bank"
CATALOG = "/api/kb/documents?corpus=school&limit=500"
SOURCE = "校级共享题库"
MATH = {"pool": "school", "subject": "数学", "grade": "七年级"}
FILL = dict(type="填空题", stem="绝对值：|-3| = ____", answer="3", knowledge_point="绝对值", score=2)
CHOICE = dict(type="选择题", stem="绝对值：|-5| 是（ ） A. 5 B. -5", answer="A", knowledge_point="绝对值", score=3)


def reply(data=None, error=""):
    return SimpleNamespace(ok=not error, data=data, error=error)


@pytest.fixture
def school(client, monkeypatch):
    docs, bodies, reads, submissions = [], {}, [], []
    session = {"valid": True, "token": "test-school-session"}
    faults = {}

    def add(questions, *, subject="数学", grade="七年级", zone="school", **metadata):
        doc_id = f"doc-{len(docs)+1}"
        docs.append({"id": doc_id, "corpus": "school", "status": "active", "permission": "school",
                     "source": SOURCE, "title": f"{grade}{subject}练习", **metadata})
        body = json.dumps(dict(subject=subject, grade=grade, questions=questions), ensure_ascii=False)
        bodies[doc_id] = {"id": doc_id, "zone": zone, "body": body}
        return doc_id

    def get(path, token):
        assert token == session["token"]
        if path in faults:
            return reply(error=faults[path])
        if path == CATALOG:
            return reply({"items": list(docs)})
        doc_id = path.split("/")[-2]
        assert path == f"/api/kb/documents/{doc_id}/read" and doc_id in bodies
        reads.append(doc_id)
        return reply(bodies[doc_id])

    def post(path, token, *, json):
        assert token == session["token"] and path == "/api/kb/submissions"
        if path in faults:
            return reply(error=faults[path])
        submissions.append(json)
        return reply({"id": f"sub-{len(submissions)}", "status": "pending"})

    monkeypatch.setattr(homework_bank.state, "session", lambda *args: session)
    monkeypatch.setattr(client.app.state.center, "get", get)
    monkeypatch.setattr(client.app.state.center, "post", post)
    return SimpleNamespace(add=add, reads=reads, submissions=submissions, faults=faults, session=session)


def test_empty_school_library_is_separate_from_private_bank(client, school):
    assert client.post(BANK, json={**MATH, "pool": "private", "questions": [FILL]}).is_success
    assert client.get(BANK, params={"pool": "school"}).json()["items"] == []
    result = client.get(EXAMS+"/browse", params=MATH).json()
    assert result["items"] == [] and result["total"] == 0
    assert len(client.get(BANK).json()["items"]) == 1
    assert not school.reads and not school.submissions


def test_only_active_school_question_materials_are_read(client, school):
    for metadata in ({"corpus": "public"}, {"corpus": "private"}, {"permission": "restricted"},
                     {"status": "staging"}, {"status": "archived"}, {"source": "教学案例"}):
        school.add([CHOICE], **metadata)
    allowed = school.add([FILL])
    rows = client.get(BANK, params={"pool": "school"}).json()["items"]
    assert school.reads == [allowed]
    assert rows[0]["editable"] is False and rows[0]["pool"] == "school"
    assert [(q["subject"], q["grade"], q["stem"], q["answer"]) for q in rows] == [
        ("数学", "七年级", FILL["stem"], "3")]


def test_school_bank_requires_login(client, school):
    school.session.update(valid=False, token="")
    assert client.get(BANK, params={"pool": "school"}).status_code == 401
    assert client.post(BANK, json={**MATH, "questions": [FILL]}).status_code == 401
    assert not school.reads and not school.submissions


def test_document_read_cannot_cross_into_another_zone(client, school):
    school.add([FILL], zone="private")
    response = client.get(BANK, params={"pool": "school"})
    assert FILL["stem"] not in response.text
    if response.is_success:
        assert response.json()["items"] == []
    else:
        assert response.status_code in (403, 502, 503)


def test_school_browse_filters_and_draw(client, school):
    school.add([CHOICE, FILL])
    school.add([{**FILL, "stem": "绝对值：|-7| = ____", "answer": "7"}], grade="八年级")
    school.add([{**FILL, "stem": "默写诗句 ____", "answer": "示例"}], subject="语文")
    page = client.get(EXAMS+"/browse", params={**MATH, "scope": "绝对值", "keyword": "|-3|",
                                               "question_type": "fill"}).json()
    assert page["question_type"] == "fill" and page["total"] == 1
    assert [q["stem"] for q in page["items"]] == [FILL["stem"]]
    draw = client.post(EXAMS+"/draw", json={**MATH, "title": "绝对值练习", "scope": "绝对值",
                                             "counts": {"fill": 1, "choice": 1}})
    assert draw.status_code == 200, draw.text
    assert [(q["stem"], q["pool"]) for q in draw.json()["questions"]] == [
        (CHOICE["stem"], "school"), (FILL["stem"], "school")]


def test_homework_draw_is_limited_to_approved_school_materials(client, school):
    school.add([FILL])
    school.add([CHOICE], status="staging")
    result = client.post(EXAMS+"/draw", json={**MATH, "title": "绝对值练习", "scope": "绝对值",
                         "homework_skill": True, "count": 1, "question_type": "fill", "period": "放学后"})
    assert result.status_code == 200, result.text
    item, = result.json()["questions"]
    assert (item["stem"], item["pool"], item["origin"]) == (FILL["stem"], "school", "bank")


def test_school_pagination_deduplicates_overlapping_documents(client, school):
    questions = [{**FILL, "stem": f"绝对值：|-{n}| = ____", "answer": str(n)} for n in range(1, 13)]
    school.add(questions[:8])
    school.add(questions[6:])
    pages = [client.get(EXAMS+"/browse", params={**MATH, "page": page}).json() for page in (1, 2)]
    assert [len(page["items"]) for page in pages] == [8, 4]
    assert all(page["total"] == 12 and page["pages"] == 2 for page in pages)
    assert {q["stem"] for page in pages for q in page["items"]} == {q["stem"] for q in questions}


def test_template_uses_school_questions_and_template_scores(client, school, monkeypatch):
    school.add([CHOICE, FILL])
    client.app.state.db.execute("INSERT INTO org_classes(id,name,grade,created_at,updated_at) "
                                "VALUES ('c','七（1）','七年级','','')")
    monkeypatch.setattr(routes, "_history_roles", lambda *a: [
        {"role": "subject_teacher", "class_name": "七（1）", "subject": "数学"}])
    sections = [{"type": "fill", "label": "填空题", "count": 1, "points": 6},
                {"type": "choice", "label": "选择题", "count": 1, "points": 4}]
    result = client.post(EXAMS+"/blueprint-draw", json={**MATH, "method": "bank", "class_id": "c",
                         "title": "绝对值练习", "scope": "绝对值", "sections": sections})
    assert result.status_code == 200, result.text
    assert [(q["stem"], q["score"], q["origin"]) for q in result.json()["questions"]] == [
        (FILL["stem"], 6, "bank"), (CHOICE["stem"], 4, "bank")]


@pytest.mark.parametrize("import_only", [False, True])
def test_submission_visible_only_after_approval(client, school, import_only):
    school.add([FILL])
    result = client.post(BANK, json={**MATH, "import_only": import_only, "questions": [FILL, CHOICE]})
    assert result.status_code == 200, result.text
    assert {k: result.json()[k] for k in ("saved", "submitted", "duplicates")} == {
        "saved": 0, "submitted": 1, "duplicates": 1}
    doc, = school.submissions
    assert doc["corpus"] == "school" and doc["source"] == SOURCE and doc["title"]
    body = json.loads(doc["body"])
    assert (body["grade"], body["subject"]) == ("七年级", "数学")
    assert [q["stem"] for q in body["questions"]] == [CHOICE["stem"]]
    assert client.get(EXAMS+"/browse", params=MATH).json()["total"] == 1
    school.add(body["questions"], grade=body["grade"], subject=body["subject"])
    assert client.get(EXAMS+"/browse", params=MATH).json()["total"] == 2
    duplicate = client.post(BANK, json={**MATH, "import_only": import_only, "questions": [FILL, CHOICE]})
    assert duplicate.json() == {"saved": 0, "submitted": 0, "duplicates": 2}
    assert len(school.submissions) == 1
    assert client.get(BANK).json()["items"] == []


@pytest.mark.parametrize("failure", ["catalog", "read", "submission"])
def test_school_service_failure_is_not_empty_or_success(client, school, failure):
    doc_id = school.add([CHOICE])
    endpoint = {"catalog": CATALOG, "read": f"/api/kb/documents/{doc_id}/read",
                "submission": "/api/kb/submissions"}[failure]
    school.faults[endpoint] = "校内中心返回 502"
    if failure == "submission":
        response = client.post(BANK, json={**MATH, "questions": [FILL]})
    else:
        response = client.get(EXAMS+"/browse", params=MATH)
    assert response.status_code in (502, 503) and response.json()["error"]["message"]
    assert not school.submissions


@pytest.mark.parametrize("status", [401, 403])
def test_school_permission_error_is_preserved(client, school, status):
    school.faults[CATALOG] = f"校内中心返回 {status}"
    assert client.get(BANK, params={"pool": "school"}).status_code == status
    assert client.post(BANK, json={**MATH, "questions": [FILL]}).status_code == status
    assert not school.submissions


def test_missing_receipt_does_not_claim_success(client, school, monkeypatch):
    monkeypatch.setattr(client.app.state.center, "post", lambda *a, **kw: reply({"status": "pending"}))
    result = client.post(BANK, json={**MATH, "questions": [FILL]})
    assert result.status_code == 502 and result.json()["error"]["message"]
    assert client.get(BANK, params={"pool": "school"}).json()["items"] == []
