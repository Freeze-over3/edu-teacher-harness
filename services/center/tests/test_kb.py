"""知识库：入库、分块、向量 + 关键词混合检索、权限标签、重建索引。"""

from __future__ import annotations

import pytest


def _create(client, admin, **overrides) -> dict:
    payload = {
        "corpus": "school",
        "title": "勾股定理教学要点",
        "body": (
            "勾股定理：直角三角形两条直角边的平方和等于斜边的平方。\n\n"
            "导入建议：从拼图与面积验证入手，让学生先动手拼出以三边为边长的正方形。\n\n"
            "常见错误：把斜边与直角边混淆。"
        ),
        "source": "教研组",
    }
    payload.update(overrides)
    response = client.post("/api/kb/documents", json=payload, headers=admin["headers"])
    assert response.status_code == 200, response.text
    return response.json()


def test_creating_document_indexes_chunks(client, admin):
    created = _create(client, admin)
    assert created["corpus"] == "school"
    assert created["permission"] == "school"
    db = client.app.state.db
    assert db.scalar("SELECT COUNT(*) FROM kb_chunks WHERE document_id = ?", (created["id"],)) >= 1
    chunks = db.query("SELECT embedder, dim FROM kb_chunks WHERE document_id = ?", (created["id"],))
    assert chunks[0]["embedder"] == "hashing-v1"
    assert int(chunks[0]["dim"]) == 512


def test_teacher_retrieves_school_material(client, admin, teacher):
    _create(client, admin)
    response = client.post(
        "/api/kb/retrieve", json={"query": "勾股定理 导入", "purpose": "browse"}, headers=teacher["headers"]
    )
    assert response.status_code == 200
    body = response.json()
    assert body["embedder"] == "hashing-v1"
    assert body["items"], "命中至少一条"
    hit = body["items"][0]
    assert hit["corpus"] == "school"
    assert hit["permission"] == "school"
    assert hit["chunk_id"]
    assert "勾股" in hit["excerpt"]


def test_retrieve_requires_login(client):
    assert client.post("/api/kb/retrieve", json={"query": "x", "purpose": "browse"}).status_code == 401


def test_blank_query_returns_no_hits(client, teacher):
    body = client.post("/api/kb/retrieve", json={"query": "  ", "purpose": "browse"}, headers=teacher["headers"])
    assert body.status_code == 200
    assert body.json()["items"] == []


def test_retrieval_is_audited_without_query_text(client, admin, teacher):
    _create(client, admin)
    client.post("/api/kb/retrieve", json={"query": "勾股定理", "purpose": "browse"}, headers=teacher["headers"])
    rows = client.get("/api/audit", params={"action": "kb.retrieve"}, headers=admin["headers"]).json()["items"]
    assert rows
    assert "勾股" not in rows[0]["detail"]


def test_admin_can_store_public_corpus(client, admin, teacher):
    _create(client, admin, corpus="public", title="课标摘录", body="数与代数包含数与运算、数量关系。")
    body = client.post(
        "/api/kb/retrieve", json={"query": "数量关系", "purpose": "browse"}, headers=teacher["headers"]
    ).json()
    corpora = {item["corpus"] for item in body["items"]}
    assert "public" in corpora


def test_restricted_documents_are_hidden_from_teachers(client, admin, teacher):
    created = _create(client, admin, permission="restricted", title="内部试卷", body="内部试卷正文：期末模拟卷一。")
    hidden = client.post(
        "/api/kb/retrieve", json={"query": "内部试卷", "purpose": "browse"}, headers=teacher["headers"]
    ).json()
    assert all(item["document_id"] != created["id"] for item in hidden["items"])

    visible = client.post(
        "/api/kb/retrieve", json={"query": "内部试卷", "purpose": "browse"}, headers=admin["headers"]
    ).json()
    assert any(item["document_id"] == created["id"] for item in visible["items"])


def test_update_document_rebuilds_index(client, admin):
    created = _create(client, admin)
    client.patch(
        f"/api/kb/documents/{created['id']}",
        json={"body": "全新的内容：完全平方公式与配方法。"},
        headers=admin["headers"],
    )
    body = client.post(
        "/api/kb/retrieve", json={"query": "配方法", "purpose": "browse"}, headers=admin["headers"]
    ).json()
    assert any(item["document_id"] == created["id"] for item in body["items"])
    old = client.post("/api/kb/retrieve", json={"query": "拼图", "purpose": "browse"}, headers=admin["headers"]).json()
    assert all(item["document_id"] != created["id"] for item in old["items"])


def test_delete_document_removes_chunks(client, admin):
    created = _create(client, admin)
    client.delete(f"/api/kb/documents/{created['id']}", headers=admin["headers"])
    db = client.app.state.db
    assert db.scalar("SELECT COUNT(*) FROM kb_chunks WHERE document_id = ?", (created["id"],)) == 0
    body = client.post("/api/kb/retrieve", json={"query": "勾股定理", "purpose": "browse"}, headers=admin["headers"]).json()
    assert all(item["document_id"] != created["id"] for item in body["items"])


def test_reindex_rebuilds_everything(client, admin):
    _create(client, admin)
    body = client.post("/api/kb/reindex", headers=admin["headers"]).json()
    assert body["documents"] >= 1
    assert body["chunks"] >= 1
    assert body["failed"] == []


def test_stats_reports_corpora_and_embedder(client, admin):
    _create(client, admin)
    stats = client.get("/api/kb/stats", headers=admin["headers"]).json()
    assert stats["corpora"]["school"]["documents"] >= 1
    assert stats["chunks"] >= 1
    assert stats["embedders"][0]["embedder"] == "hashing-v1"


def test_teacher_can_list_documents_but_not_bodies(client, admin, teacher):
    created = _create(client, admin)
    items = client.get("/api/kb/documents", headers=teacher["headers"]).json()["items"]
    assert any(item["id"] == created["id"] for item in items)
    assert all("body" not in item for item in items)


def test_teacher_cannot_write_knowledge(client, teacher):
    response = client.post(
        "/api/kb/documents",
        json={"corpus": "school", "title": "x", "body": "y"},
        headers=teacher["headers"],
    )
    assert response.status_code == 403


@pytest.mark.parametrize("corpus", ["private", "nope"])
def test_bad_corpus_is_rejected(client, admin, corpus):
    response = client.post(
        "/api/kb/documents",
        json={"corpus": corpus, "title": "x", "body": "y"},
        headers=admin["headers"],
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "bad_corpus"


def test_empty_body_is_rejected(client, admin):
    response = client.post(
        "/api/kb/documents",
        json={"corpus": "school", "title": "标题", "body": "   "},
        headers=admin["headers"],
    )
    assert response.status_code == 400


def test_controlled_corpus_hidden_until_granted(client, admin, teacher):
    doc = _create(client, admin, corpus="controlled", title="期末模拟卷一", body="受控内容：期末模拟卷全文。")
    hidden = client.post("/api/kb/retrieve", json={"query": "期末模拟卷", "purpose": "browse"}, headers=teacher["headers"]).json()
    assert all(item["document_id"] != doc["id"] for item in hidden["items"])
    assert hidden["items"] == [] or all(item["permission"] != "controlled" for item in hidden["items"])

    grant = client.post(
        "/api/kb/grants",
        json={"document_id": doc["id"], "teacher_id": teacher["teacher"]["id"]},
        headers=admin["headers"],
    )
    assert grant.status_code == 200, grant.text
    visible = client.post("/api/kb/retrieve", json={"query": "期末模拟卷", "purpose": "browse"}, headers=teacher["headers"]).json()
    hit = next((item for item in visible["items"] if item["document_id"] == doc["id"]), None)
    assert hit is not None
    assert hit["permission"] == "controlled"

    revoked = client.delete(f"/api/kb/grants/{grant.json()['id']}", headers=admin["headers"])
    assert revoked.status_code == 200
    after = client.post("/api/kb/retrieve", json={"query": "期末模拟卷", "purpose": "browse"}, headers=teacher["headers"]).json()
    assert all(item["document_id"] != doc["id"] for item in after["items"])


def test_controlled_grant_expires(client, admin, teacher):
    doc = _create(client, admin, corpus="controlled", title="月度测", body="受控内容：月度测。")
    grant = client.post(
        "/api/kb/grants",
        json={"document_id": doc["id"], "teacher_id": teacher["teacher"]["id"]},
        headers=admin["headers"],
    ).json()
    client.app.state.db.execute(
        "UPDATE kb_grants SET expires_at = '2020-01-01T00:00:00+00:00' WHERE id = ?", (grant["id"],)
    )
    body = client.post("/api/kb/retrieve", json={"query": "月度测", "purpose": "browse"}, headers=teacher["headers"]).json()
    assert all(item["document_id"] != doc["id"] for item in body["items"])


def test_grant_requires_controlled_document(client, admin, teacher):
    doc = _create(client, admin, corpus="school")
    response = client.post(
        "/api/kb/grants",
        json={"document_id": doc["id"], "teacher_id": teacher["teacher"]["id"]},
        headers=admin["headers"],
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "not_controlled"


def test_teacher_document_list_hides_controlled(client, admin, teacher):
    doc = _create(client, admin, corpus="controlled", title="内部试题", body="受控内容。")
    items = client.get("/api/kb/documents", headers=teacher["headers"]).json()["items"]
    assert all(item["id"] != doc["id"] for item in items)


def test_grant_is_audited(client, admin, teacher):
    doc = _create(client, admin, corpus="controlled", title="审计用受控", body="受控内容。")
    client.post(
        "/api/kb/grants",
        json={"document_id": doc["id"], "teacher_id": teacher["teacher"]["id"], "ttl_hours": 24},
        headers=admin["headers"],
    )
    rows = client.get("/api/audit?action=kb.grant_created", headers=admin["headers"]).json()["items"]
    assert rows
