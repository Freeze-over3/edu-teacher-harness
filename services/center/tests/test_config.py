"""教师端配置：能力包、模型名、检索模式、待读事件数。"""

from __future__ import annotations


def test_config_reports_model_and_retrieval_mode(client, teacher):
    body = client.get("/api/config", headers=teacher["headers"]).json()
    assert body["school"]["code"] == "test-school"
    assert body["teacher"]["account"] == "teacher01"
    assert body["model"]["configured"] is False
    assert body["retrieval"]["embedding"] == "hashing-v1"
    assert body["retrieval"]["semantic"] is False


def test_config_lists_effective_capabilities(client, teacher):
    body = client.get("/api/config", headers=teacher["headers"]).json()
    keys = {item["key"] for item in body["capabilities"]}
    assert {"lesson", "knowledge", "account"} <= keys
    lesson = next(item for item in body["capabilities"] if item["key"] == "lesson")
    assert lesson["required"] is True
    assert "edu_search_knowledge" in lesson["prompt"]


def test_config_counts_pending_events(client, admin, teacher):
    client.post("/api/school/events", json={"kind": "notice", "title": "周五教研"}, headers=admin["headers"])
    body = client.get("/api/config", headers=teacher["headers"]).json()
    assert body["pending_events"] == 1


def test_config_requires_login(client):
    assert client.get("/api/config").status_code == 401


def test_health_reports_embedding_mode(client):
    body = client.get("/api/health").json()
    assert body["ok"] is True
    assert body["embedding"] == "hashing-v1"
    assert body["school_code"] == "test-school"
