"""DeepTutor 索引同步：入队、落盘、过滤、删除、失败重试。"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.domain.knowledge import indexer


def _client(tmp_path, **overrides) -> tuple[TestClient, Settings]:
    settings = Settings(
        app_name="索引测试",
        data_dir=tmp_path,
        db_path=tmp_path / "center.db",
        secret_key="test-secret",
        admin_account="admin01",
        admin_password="edu-admin-2026",
        school_name="索引学校",
        school_code="idx",
        seed_on_start=False,
        log_level="WARNING",
        deeptutor_dir=tmp_path / "dt",
        **overrides,
    ).resolved()
    return TestClient(create_app(settings)), settings


def _admin(client: TestClient) -> dict:
    response = client.post(
        "/api/auth/login", json={"account": "admin01", "password": "edu-admin-2026"}
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['token']}"}


def _create(client: TestClient, headers: dict, title: str = "勾股定理要点") -> dict:
    response = client.post(
        "/api/kb/documents",
        json={"corpus": "school", "title": title, "body": "勾股定理：直角三角形两直角边平方和等于斜边平方。"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_create_enqueues_and_hides_until_indexed(tmp_path):
    client, settings = _client(tmp_path)
    with client:
        headers = _admin(client)
        document = _create(client, headers)
        jobs = client.app.state.db.query("SELECT * FROM kb_index_jobs WHERE document_id = ?", (document["id"],))
        assert len(jobs) == 1

        found = client.post("/api/kb/retrieve", json={"query": "勾股定理"}, headers=headers).json()
        assert all(item["document_id"] != document["id"] for item in found["items"])

        processed = indexer.process_once(client.app.state.db, settings)
        assert processed == 1

        path = indexer.kb_dir(settings, "school") / f"{document['id']}.md"
        assert path.is_file()
        assert "勾股定理" in path.read_text(encoding="utf-8")

        row = client.app.state.db.query_one("SELECT indexed_checksum, checksum, external_ref FROM kb_documents WHERE id = ?", (document["id"],))
        assert row["indexed_checksum"] == row["checksum"]
        assert row["external_ref"] == document["id"]

        found = client.post("/api/kb/retrieve", json={"query": "勾股定理"}, headers=headers).json()
        assert any(item["document_id"] == document["id"] for item in found["items"])


def test_update_requeues_and_hides_old_content(tmp_path):
    client, settings = _client(tmp_path)
    with client:
        headers = _admin(client)
        document = _create(client, headers)
        indexer.process_once(client.app.state.db, settings)

        client.patch(
            f"/api/kb/documents/{document['id']}",
            json={"body": "全新的内容：完全平方公式。"},
            headers=headers,
        )
        hidden = client.post("/api/kb/retrieve", json={"query": "完全平方公式"}, headers=headers).json()
        assert all(item["document_id"] != document["id"] for item in hidden["items"])

        indexer.process_once(client.app.state.db, settings)
        found = client.post("/api/kb/retrieve", json={"query": "完全平方公式"}, headers=headers).json()
        assert any(item["document_id"] == document["id"] for item in found["items"])


def test_delete_removes_exported_file(tmp_path):
    client, settings = _client(tmp_path)
    with client:
        headers = _admin(client)
        document = _create(client, headers)
        indexer.process_once(client.app.state.db, settings)
        path = indexer.kb_dir(settings, "school") / f"{document['id']}.md"
        assert path.is_file()

        client.delete(f"/api/kb/documents/{document['id']}", headers=headers)
        indexer.process_once(client.app.state.db, settings)
        assert not path.exists()
        row = client.app.state.db.query_one("SELECT external_ref FROM kb_documents WHERE id = ?", (document["id"],))
        assert row["external_ref"] == ""


def test_failure_is_recorded_and_retried(tmp_path):
    client, settings = _client(tmp_path, deeptutor_reindex_cmd="definitely-missing-binary {kb}")
    with client:
        headers = _admin(client)
        document = _create(client, headers)
        indexer.process_once(client.app.state.db, settings)
        job = client.app.state.db.query_one("SELECT attempts, last_error FROM kb_index_jobs WHERE document_id = ?", (document["id"],))
        assert job["attempts"] == 1
        assert job["last_error"]


def test_index_status_endpoint(tmp_path):
    client, settings = _client(tmp_path)
    with client:
        headers = _admin(client)
        document = _create(client, headers)
        status = client.get("/api/kb/index-status", headers=headers).json()
        assert status["pending"] == 1
        assert status["documents"] == 1
        assert status["indexed"] == 0

        indexer.process_once(client.app.state.db, settings)
        status = client.get("/api/kb/index-status", headers=headers).json()
        assert status["pending"] == 0
        assert status["indexed"] == 1
