from __future__ import annotations
from urllib.parse import quote


def _upload(client, teacher, filename: str, body: bytes):
    return client.post("/api/kb/personal/ingest", content=body, headers={**teacher["headers"], "x-filename": quote(filename)})


def test_personal_ingest_search_dedup_delete(client, teacher):
    body = "第一段：分数的初步认识。\n\n第二段：把一个整体平均分。".encode()
    created = _upload(client, teacher, "分数.txt", body)
    assert created.status_code == 200, created.text
    payload = created.json()
    assert payload["document_id"] and payload["chunks"] >= 1 and payload["deduped"] is False
    found = client.post("/api/kb/retrieve", json={"query": "分数", "scope": "personal"}, headers=teacher["headers"])
    assert found.status_code == 200, found.text
    hits = found.json()["items"]
    assert hits and hits[0]["document_id"] == payload["document_id"] and hits[0]["corpus"] == "personal"
    again = _upload(client, teacher, "分数.txt", body)
    assert again.status_code == 200 and again.json()["deduped"] is True
    assert client.delete(f"/api/kb/personal/documents/{payload['document_id']}", headers=teacher["headers"]).status_code == 200
    after = client.post("/api/kb/retrieve", json={"query": "分数", "scope": "personal"}, headers=teacher["headers"])
    assert after.json()["items"] == []


def test_personal_isolation(client, make_teacher):
    first = make_teacher("teacher-a", "A")
    second = make_teacher("teacher-b", "B")
    assert _upload(client, first, "A.txt", "勾股定理".encode()).status_code == 200
    found = client.post("/api/kb/retrieve", json={"query": "勾股定理", "scope": "personal"}, headers=second["headers"])
    assert found.status_code == 200 and found.json()["items"] == []


def test_client_cannot_choose_teacher(client, teacher):
    response = client.post("/api/kb/personal/ingest", content="测试".encode(), headers={**teacher["headers"], "x-filename": quote("测试.txt"), "x-teacher-id": "other"})
    assert response.status_code == 200
    document_id = response.json()["document_id"]
    assert client.get(f"/api/kb/personal/documents/{document_id}", headers=teacher["headers"]).status_code == 200


def test_personal_vlm_fallback(client, teacher, monkeypatch):
    from app.domain import personal_ingest
    monkeypatch.setattr(personal_ingest, "_vision_pages", lambda _settings, _data, _filename: [{"page": 1, "text": "图片中的分数知识点"}])
    response = _upload(client, teacher, "扫描页.png", b"not-a-real-png")
    assert response.status_code == 200, response.text
    assert response.json()["chunks"] >= 1
