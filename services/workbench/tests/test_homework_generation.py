"""自动作业只返回草稿，单题替换沿用教师指定的范围和原卷上下文。"""
from dataclasses import replace
import json

import httpx
import pytest

from app.domain.teaching import homework_generation as generation
from app.domain.teaching import homework_processing_routes as routes

PATH = "/api/homework/generate-questions"


def question(stem):
    return {"stem": stem, "answer": "3", "knowledge_point": "绝对值", "kind": "objective"}


@pytest.fixture
def draft(client, settings, monkeypatch):
    klass = client.post("/api/org/classes", json={"name": "七年级（2）班", "grade": "七年级"}).json()
    client.app.state.settings = replace(settings, center_url="https://school.invalid")
    monkeypatch.setattr(routes.state, "session", lambda *args: {"valid": True, "token": "test-session"})
    monkeypatch.setattr(routes, "_homework_roles", lambda *args: [
        {"role": "subject_teacher", "class_name": "七年级（2）班", "subject": "数学"}])
    return {"class_id": klass["id"], "subject": "数学", "title": "绝对值练习", "scope": "绝对值", "difficulty": "mixed", "count": 2}


def model(monkeypatch, content, status=200, stop="end_turn"):
    calls = []
    def post(url, *, json, headers, timeout):
        calls.append(json)
        assert url == "https://school.invalid/api/llm/v1/messages"
        assert headers["x-api-key"] == "test-session"
        return httpx.Response(status, request=httpx.Request("POST", url), json={
            "stop_reason": stop, "content": [{"type": "text", "text": content(json) if callable(content) else content}]})
    monkeypatch.setattr(generation.httpx, "post", post)
    return calls


@pytest.mark.parametrize("count", [1, 3, 60])
def test_exact_preview_and_no_assignment(client, draft, monkeypatch, count):
    questions = [question(f"求 {-n-1} 的绝对值。") for n in range(count)]
    specs = []
    def batch(body):
        spec = json.loads(body["messages"][0]["content"])
        offset = sum(p["题量"] for p in specs)
        specs.append(spec)
        return "```json\n" + json.dumps(questions[offset:offset + spec["题量"]]) + "\n```"
    model(monkeypatch, batch)
    response = client.post(PATH, json={**draft, "count": count})
    assert response.status_code == 200, response.text
    assert response.json()["questions"] == questions
    assert sum(p["题量"] for p in specs) == count
    assert specs[0] == {"年级":"七年级", "学科":"数学","范围":"绝对值","难度":"难度混合","题量":min(6,count),"题型":"混合题型",
                        "教师填写名称":"绝对值练习","教学内容/范围":"绝对值","补充要求":""}
    assert client.app.state.db.scalar("SELECT count(*) FROM homework_sets") == 0
    assert client.app.state.db.scalar("SELECT count(*) FROM homework_deliveries") == 0


def test_replace_one_from_current_order(client, draft, monkeypatch):
    stems = ["原先第三题", "原先第二题", "原先第一题"]
    new = question("新情境")
    calls = model(monkeypatch, json.dumps([new]))
    response = client.post(PATH, json={**draft, "count":1, "existing_stems": stems, "replace_index":2,
                                       "question_type":"fill", "instructions":"结合数轴"})
    assert response.json() == {"questions":[{**new, "type": "填空题"}]}
    spec = json.loads(calls[0]["messages"][0]["content"])
    assert spec["当前所有题干"] == stems and spec["替换题号（从1起）"] == 3 and spec["范围"] == "绝对值"
    assert spec["题型"].startswith("填空题") and spec["补充要求"] == "结合数轴"


@pytest.mark.parametrize("operation", ["whole", "add", "replace"])
def test_truncated_single_retries_original_request(client, draft, monkeypatch, operation):
    calls = []
    def reply(settings, token, body, *, timeout):
        calls.append(body)
        if len(calls) == 1:
            raise generation.AppError(502, "generation_truncated", "truncated")
        return [{**question("判断：一个负数的绝对值大于零。"), "answer":"对", "type":"判断题"}]
    monkeypatch.setattr(generation, "_model_json", reply)
    fields = {"exclude_stems":["原题"]} if operation == "add" else {"existing_stems":["原题"],"replace_index":0} if operation == "replace" else {}
    result = client.post(PATH, json={**draft,"count":1,"question_type":"true_false",**fields})
    assert result.status_code == 200 and result.json()["questions"][0]["answer"] == "正确"
    assert [c["max_tokens"] for c in calls] == [4096,8192]
    spec = json.loads(calls[0]["messages"][0]["content"])
    assert calls[0]["messages"] == calls[1]["messages"] and spec["题型"].startswith("判断题")
    if operation == "add":
        assert spec["已选题干，请避免重复"] == ["原题"]
    if operation == "replace":
        assert spec["当前所有题干"] == ["原题"] and spec["替换题号（从1起）"] == 1


@pytest.mark.parametrize("repeat_previous", [False, True])
def test_shrinks_truncated_batch_and_checks_cross_batch_duplicates(client, draft, monkeypatch, repeat_previous):
    sizes = []
    def reply(settings, token, body, *, timeout):
        spec = json.loads(body["messages"][0]["content"])
        sizes.append(spec["题量"])
        if len(sizes) == 1:
            raise generation.AppError(502, "generation_truncated", "truncated")
        old = spec.get("已选题干，请避免重复", [])
        if old:
            assert old == ["计算0", "计算1"]
        start = 0 if repeat_previous else len(old)
        return [question("计算"+str(i)) for i in range(start,start+spec["题量"])]
    monkeypatch.setattr(generation, "_model_json", reply)
    result = client.post(PATH,json={**draft,"count":4})
    assert sizes == [4,2,2]
    if repeat_previous:
        assert result.json()["error"]["code"] == "duplicate_question" and "questions" not in result.json()
    else:
        assert [q["stem"] for q in result.json()["questions"]] == ["计算0","计算1","计算2","计算3"]


@pytest.mark.parametrize("changes", [{"type":"填空题"},{"answer":"A"},{"kind":"subjective"},{"stem":"设 x=____。"}])
def test_judgement_rejects_incompatible_questions(client,draft,monkeypatch,changes):
    item = {**question("判断：零为正数。"),"type":"判断题","answer":"错误",**changes}
    model(monkeypatch,json.dumps([item]))
    result = client.post(PATH,json={**draft,"count":1,"question_type":"true_false"})
    assert result.json()["error"]["code"] == "generation_mismatch"


def test_mixed_generation_returns_per_question_labels(client, draft, monkeypatch):
    questions = [dict(question("题一"), type="选择题", difficulty="hard"),
                 dict(question("题二"), type="填空题", difficulty="easy")]
    model(monkeypatch, json.dumps(questions))
    assert client.post(PATH, json=draft).json()["questions"] == questions


def test_fixed_generation_uses_teacher_labels(client, draft, monkeypatch):
    sample = question("说明理由")
    model(monkeypatch, json.dumps([sample]))
    result = client.post(PATH, json={**draft, "count": 1, "difficulty": "hard", "question_type": "short"})
    assert result.json()["questions"] == [{**sample, "type": "解答题", "difficulty": "hard"}]
    model(monkeypatch, json.dumps([{**sample, "type": "填空题", "difficulty": "easy"}]))
    result = client.post(PATH, json={**draft, "count": 1, "difficulty": "hard", "question_type": "short"})
    assert result.json()["error"]["code"] == "generation_mismatch"


@pytest.mark.parametrize("kind", ["mixed", "fill", "choice", "short"])
def test_question_type_and_instructions_reach_school(client, draft, monkeypatch, kind):
    calls = model(monkeypatch, json.dumps([question("求绝对值")]))
    assert client.post(PATH, json={**draft, "count":1, "question_type":kind,"instructions":"考" * 300}).status_code == 200
    spec = json.loads(calls[0]["messages"][0]["content"])
    assert spec["题型"] == generation.QUESTION_TYPES[kind] and spec["补充要求"] == "考" * 300


@pytest.mark.parametrize("fields", [{"count":0},{"count":61},{"count":1.5},{"count":True},{"scope":" "},
    {"difficulty":"other"},{"subject":"语文"},{"class_id":"other"},{"existing_stems":[]},
    {"replace_index":0,"count":1},{"replace_index":-1,"existing_stems":["A"],"count":1},
    {"question_type":"foo"},{"question_type":None},{"instructions":{}},{"instructions":"文" * 301}])
def test_invalid_request_never_calls_model(client, draft, monkeypatch, fields):
    calls = model(monkeypatch, "")
    assert client.post(PATH, json={**draft, **fields}).status_code in (400,403)
    assert not calls


@pytest.mark.parametrize("content,status,stop,code", [
    ("", 503, "end_turn", "model_failed"), ("", 401, "end_turn", "unauthorized"),
    ("[]", 200, "max_tokens", "generation_truncated"), ("{}", 200, "end_turn", "wrong_question_count"),
    ("[]", 200, "end_turn", "wrong_question_count"), ("bad", 200, "end_turn", "invalid_generation"),
    (json.dumps([question("缺答案") | {"answer":""}]), 200, "end_turn", "invalid_question"),
    (json.dumps([question("第 一题")]), 200, "end_turn", "duplicate_question")])
def test_model_failure_keeps_original(client, draft, monkeypatch, content, status, stop, code):
    model(monkeypatch, content, status, stop)
    response = client.post(PATH, json={**draft,"count":1,"existing_stems":["第一题"],"replace_index":0})
    assert response.json()["error"]["code"] == code
    assert client.app.state.db.scalar("SELECT count(*) FROM homework_sets") == 0


def test_cached_picker_only_reads_active_current_school_teacher(client, draft, monkeypatch):
    empty = {"assignments": [], "classes": [], "subjects": []}
    path = "/api/homework/profile"
    calls = []
    current = {"role":"subject_teacher", "class_name":"七年级（2）班", "subject":"数学", "valid_from":"", "valid_to":""}
    profile = {**empty, "account":"teacher01", "assignments":[current,
        {**current, "class_name":"过期班", "valid_to":"2020-01-01"},
        {**current, "role":"head_teacher", "subject":"", "valid_from":"2999-01-01"}]}
    monkeypatch.setattr(routes, "_homework_profile", lambda *args: calls.append(True) or profile)
    def cached():
        return client.get(path + "?cached=true").json()
    assert cached() == empty and not calls
    assert client.get(path).json() == profile
    assert cached() == {"assignments":[current], "classes":["七年级（2）班"], "subjects":["数学"]}
    before = client.app.state.settings
    for fields in ({"school_code":"another-school"},{"teacher_account":"other"},{"center_url":"https://different.invalid"}):
        client.app.state.settings = replace(before, **fields)
        assert cached() == empty
    client.app.state.settings = before
    assert len(calls) == 1
    monkeypatch.setattr(routes.state, "session", lambda *args: {"valid":False})
    assert client.get(path + "?cached=true").status_code == 401
