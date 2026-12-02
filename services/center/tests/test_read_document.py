"""教师只读原文：可见才可读，暂存/受限不可读。"""

from __future__ import annotations


def _create(client, admin, **overrides):
    payload = {"corpus": "public", "title": "只读测试", "body": "这是一篇完整的原文，用于验证只读浏览。"}
    payload.update(overrides)
    response = client.post("/api/kb/documents", json=payload, headers=admin["headers"])
    assert response.status_code == 200, response.text
    return response.json()["id"]


def test_teacher_reads_full_text_of_visible_document(client, admin, teacher):
    doc = _create(client, admin)
    response = client.get(f"/api/kb/documents/{doc}/read", headers=teacher["headers"])
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["readonly"] is True
    assert "完整的原文" in body["body"]


def test_staging_document_is_not_readable(client, admin, teacher):
    doc = _create(client, admin, title="暂存原文", status="staging")
    response = client.get(f"/api/kb/documents/{doc}/read", headers=teacher["headers"])
    assert response.status_code == 404


def test_restricted_document_is_not_readable(client, admin, teacher):
    doc = _create(client, admin, title="受限原文", permission="restricted")
    response = client.get(f"/api/kb/documents/{doc}/read", headers=teacher["headers"])
    assert response.status_code == 404


def test_controlled_document_requires_grant_to_read(client, admin, teacher):
    doc = _create(client, admin, corpus="controlled", title="受控原文")
    assert client.get(f"/api/kb/documents/{doc}/read", headers=teacher["headers"]).status_code == 404
    teacher_id = client.get("/api/auth/me", headers=teacher["headers"]).json()["teacher"]["id"]
    client.post(
        "/api/kb/grants",
        json={"document_id": doc, "teacher_id": teacher_id, "ttl_hours": 24},
        headers=admin["headers"],
    )
    assert client.get(f"/api/kb/documents/{doc}/read", headers=teacher["headers"]).status_code == 200
