"""全部题库只在本机合并。通用库使用临时 SQLite，校级库使用模拟的只读目录。"""
from contextlib import closing
import json
import sqlite3
from types import SimpleNamespace

import pytest

from app.domain.teaching import homework_bank, homework_design_skill, homework_general, routes


URL = "/api/homework/exam-bank"
BASE = dict(subject="数学", grade="七年级", pool="all", scope="绝对值")
FIGURE = "a" * 64


def item(n, **fields):
    return dict(stem=f"绝对值：|-{n}| = ____", answer=str(n), type="填空题", difficulty="easy",
                knowledge_point="绝对值", **fields)


def general(rows):
    with closing(sqlite3.connect(homework_general.PATH)) as conn, conn:
        conn.execute("CREATE TABLE IF NOT EXISTS questions(subject,grade,stem,answer,question)")
        conn.executemany("INSERT INTO questions VALUES (?,?,?,?,?)", (
            ("数学", "七年级", q["stem"], q["answer"], json.dumps(q, ensure_ascii=False)) for q in rows))


@pytest.fixture
def banks(client, tmp_path, monkeypatch):
    monkeypatch.setattr(homework_general, "PATH", tmp_path / "bank.sqlite")
    general([item(3, source="保留在本地的题源", figure_id=FIGURE), item(1), item(2)])
    assert client.post("/api/homework/bank", json={**BASE, "pool":"private", "questions":[item(1)]}).is_success
    monkeypatch.setattr(homework_bank.state, "session", lambda *a: {"valid":True, "token":"local-test"})

    def read(path, token):
        # 只可按学校目录取资料，不向校方上传个人题干或排除列表。
        if path == "/api/kb/documents?corpus=school&limit=500":
            data = {"items":[dict(id="s", corpus="school", permission="school", status="active",
                                  source=homework_bank.SCHOOL_SOURCE)]}
        else:
            assert path == "/api/kb/documents/s/read"
            data = dict(id="s", zone="school", body=json.dumps(dict(subject="数学", grade="七年级",
                                                                  questions=[item(2), item(1)])))
        return SimpleNamespace(ok=True, data=data)

    monkeypatch.setattr(client.app.state.center, "get", read)
    monkeypatch.setattr(client.app.state.center, "post", lambda *a, **kw: pytest.fail("题库查询不应外发"))
    monkeypatch.setattr(homework_design_skill, "_resources", lambda *a: pytest.fail("已安装通用库，不混入旧 JSON"))


def check_sources(rows):
    assert len(rows) == 3
    assert {q["answer"]:q["pool"] for q in rows} == {"1":"private", "2":"school", "3":"general"}
    q, = [q for q in rows if q["pool"] == "general"]
    assert q["figure_id"] == FIGURE and "source" not in q


@pytest.mark.parametrize("fields", [dict(count=3), dict(counts={"fill":3}),
                                    dict(count=3, homework_skill=True, period="课堂", question_type="fill")])
def test_draw_three_sources(client, banks, fields):
    response = client.post(URL+"/draw", json={**BASE, "title":"绝对值练习", **fields})
    assert response.is_success, response.text
    check_sources(response.json()["questions"])
    skip = client.post(URL+"/draw", json={**BASE, "exclude_stems":[item(1)["stem"]], "count":2})
    assert {q["pool"] for q in skip.json()["questions"]} == {"school", "general"}


def test_compound_math_scope(client, banks):
    params = {**BASE, "scope":"数轴与绝对值"}
    check_sources(client.get(URL+"/browse", params=params).json()["items"])
    for fields in (dict(counts={"fill":3}), dict(count=3, homework_skill=True, period="课堂", question_type="fill")):
        response = client.post(URL+"/draw", json={**params, "title":"周末练习", **fields})
        assert response.is_success, response.text
        check_sources(response.json()["questions"])
    assert homework_design_skill.scope_terms("父亲与母亲", "七年级", "语文") == ["父亲与母亲"]


def test_blueprint_and_permissions(client, banks, monkeypatch):
    data = dict(**BASE, class_id="c", title="绝对值练习",
                sections=[dict(type="fill", label="填空题", count=3, points=5)])
    client.app.state.db.execute("INSERT INTO org_classes(id,name,grade,created_at,updated_at) "
                                "VALUES ('c','七（1）','七年级','','')")
    monkeypatch.setattr(routes, "_history_roles", lambda *a: [])
    assert client.post(URL+"/blueprint-draw", json=data).status_code == 403
    monkeypatch.setattr(routes, "_history_roles", lambda *a: [
        {"role":"subject_teacher", "class_name":"七（1）", "subject":"数学"}])
    result = client.post(URL+"/blueprint-draw", json=data).json()
    check_sources(result["questions"])
    assert not result["warning"] and all(q["score"] == 5 for q in result["questions"])


def test_all_browse_filtered_pages_and_clamping(client, banks):
    def page(n=1, **filters):
        response = client.get(URL+"/browse", params={**BASE, "page":n, "question_type":"fill", **filters})
        assert response.is_success, response.text
        return response.json()
    check_sources(page()["items"])
    general([item(i) for i in range(4, 21)])
    pages = [page(i) for i in range(1, 4)]
    assert [len(p["items"]) for p in pages] == [8,8,4]
    assert all(p["total"] == 20 and p["pages"] == 3 for p in pages)
    assert len({q["stem"] for p in pages for q in p["items"]}) == 20
    assert page(300) == pages[-1]
    assert page(keyword="|-12|", target_type="填空题")["items"][0]["custom_type"]
    assert page(grade="五年级")["total"] == page(question_type="choice")["total"] == 0
    assert page(grade="初一", keyword="|-12|")["items"][0]["pool"] == "general"


def test_unavailable_sources_and_account_filter(client, banks, monkeypatch):
    monkeypatch.setattr(client.app.state.center, "get", lambda *a: SimpleNamespace(ok=False, error="校内中心返回 503"))
    result = client.post(URL+"/draw", json={**BASE, "count":3}).json()
    assert len(result["questions"]) == 3
    assert {q["pool"] for q in result["questions"]} == {"private", "general"}
    assert "校级共享题库" in result["warning"]
    client.app.dependency_overrides[homework_bank.identity] = lambda: ("other-school", "other-teacher")
    assert all(q["pool"] == "general" for q in client.get(URL+"/browse", params=BASE).json()["items"])
    client.app.dependency_overrides.clear()
    homework_general.PATH.write_bytes(b"invalid")
    for result in (client.get(URL+"/browse", params=BASE).json(),
                   client.post(URL+"/draw", json={**BASE, "count":1}).json()):
        assert "通用题库" in result["warning"] and "校级共享题库" in result["warning"]
        assert result.get("items", result.get("questions"))[0]["pool"] == "private"
    assert client.post(URL+"/draw", json={**BASE, "pool":"general", "count":1}).status_code == 400
