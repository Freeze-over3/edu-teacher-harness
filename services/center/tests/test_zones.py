"""两维模型：归属区 × 访问级别 + 暂存状态。"""

from __future__ import annotations


def _create(client, admin, **fields):
    payload = {"corpus": "school", "title": "两维测试", "body": "勾股定理的课堂导入设计", "source": "测试"}
    payload.update(fields)
    response = client.post("/api/kb/documents", json=payload, headers=admin["headers"])
    assert response.status_code == 200, response.text
    return response.json()["id"]


def _retrieve(client, teacher, **body):
    payload = {"query": "勾股定理", "limit": 10, "purpose": "browse"}
    payload.update(body)
    response = client.post("/api/kb/retrieve", json=payload, headers=teacher["headers"])
    assert response.status_code == 200, response.text
    return response.json()["items"]


def test_staging_is_not_searchable(client, admin, teacher):
    doc = _create(client, admin, title="暂存草稿", status="staging")
    items = _retrieve(client, teacher)
    assert all(item["document_id"] != doc for item in items)
    assert all(item["status"] == "active" for item in items)


def test_evidence_role_follows_content_type(client, admin, teacher):
    _create(client, admin, title="现行课标要求", content_type="standard")
    _create(client, admin, title="校本案例", content_type="case")
    roles = {item["title"]: item["evidence_role"] for item in _retrieve(client, teacher)}
    assert roles.get("现行课标要求") == "constraint"
    assert roles.get("校本案例") == "reference"


def test_class_zone_is_local_only_in_generation(client, admin, teacher):
    teacher_id = client.get("/api/auth/me", headers=teacher["headers"]).json()["teacher"]["id"]
    doc = _create(client, admin, corpus="class", title="班级学情", content_type="learning")
    client.post(
        "/api/kb/grants",
        json={"document_id": doc, "teacher_id": teacher_id, "ttl_hours": 24},
        headers=admin["headers"],
    )
    ui = _retrieve(client, teacher, module="class-edu")
    mine = [item for item in ui if item["document_id"] == doc]
    assert mine and mine[0]["evidence_role"] == "adaptation"
    assert mine[0]["cloud_allowed"] is False
    gen = _retrieve(client, teacher, module="class-edu", purpose="generation")
    assert all(item["document_id"] != doc for item in gen)


def test_module_profile_restricts_zones(client, admin, teacher):
    _create(client, admin, corpus="public", title="通用课标", content_type="standard")
    meeting = _retrieve(client, teacher, module="meeting")
    assert all(item["corpus"] in ("school", "controlled") for item in meeting)

def test_staging_document_is_hidden_until_promoted(client, admin, teacher):
    doc = _create(client, admin, title="暂存待转正", status="staging")
    assert all(item["document_id"] != doc for item in _retrieve(client, teacher))
    promoted = client.post(f"/api/kb/documents/{doc}/promote", headers=admin["headers"])
    assert promoted.status_code == 200, promoted.text
    assert promoted.json()["status"] == "active"
    assert any(item["document_id"] == doc for item in _retrieve(client, teacher))