"""运维面：限流、审计保留期清理、外部事件入口。"""

from __future__ import annotations

import dataclasses

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def _app(settings: Settings) -> TestClient:
    return TestClient(create_app(settings))


def test_rate_limiter_blocks_after_budget(client):
    settings = dataclasses.replace(client.app.state.settings, rate_limit_per_minute=2)
    client.app.state.rate_limiter.per_minute = settings.rate_limit_per_minute

    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me").status_code == 401
    blocked = client.get("/api/auth/me")
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "rate_limited"
    assert int(blocked.headers["retry-after"]) >= 1


def test_health_is_not_rate_limited(client):
    client.app.state.rate_limiter.per_minute = 1
    for _ in range(5):
        assert client.get("/api/health").status_code == 200


def test_limit_can_be_disabled(client):
    client.app.state.rate_limiter.per_minute = 0
    for _ in range(20):
        assert client.get("/api/auth/me").status_code == 401


def test_purge_expired_removes_only_old_rows(client, admin):
    from app.ops.retention import purge_expired

    db = client.app.state.db
    school_id = admin["school"]["id"]
    db.execute(
        """INSERT INTO audit_log (id, school_id, teacher_id, action, subject, detail, created_at)
           VALUES ('old-1', ?, NULL, 'test.old', '', '{}', '2020-01-01T00:00:00+00:00')""",
        (school_id,),
    )
    fresh = client.get("/api/audit?limit=500", headers=admin["headers"]).json()["items"]
    before = len(fresh)

    result = purge_expired(db, 30, school_id=school_id)
    assert result["deleted"] >= 1

    remaining = client.get("/api/audit?limit=500", headers=admin["headers"]).json()["items"]
    assert all(row["id"] != "old-1" for row in remaining)
    assert any(row["action"] == "audit.purged" for row in remaining)
    assert len(remaining) <= before


def test_purge_requires_positive_retention(client, admin):
    from app.ops.retention import purge_expired
    from app.core.errors import BadRequest

    with pytest.raises(BadRequest):
        purge_expired(client.app.state.db, 0, school_id=admin["school"]["id"])


def test_admin_can_purge_from_api(client, admin):
    response = client.post("/api/audit/purge", headers=admin["headers"])
    assert response.status_code == 200
    assert response.json()["retention_days"] >= 1


def test_ingest_requires_configured_token(client, admin):
    response = client.post(
        "/api/ingest/events",
        json={"kind": "notice", "title": "外部推送"},
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "ingest_not_configured"


def test_ingest_rejects_wrong_token(client, admin):
    client.app.state.settings = dataclasses.replace(client.app.state.settings, ingest_token="school-ingest")
    response = client.post(
        "/api/ingest/events",
        json={"kind": "homework_submission", "title": "八（1）班作业"},
        headers={"x-edu-ingest-token": "wrong"},
    )
    assert response.status_code == 401


def test_ingest_pushes_event_and_is_audited(client, admin, teacher):
    client.app.state.settings = dataclasses.replace(client.app.state.settings, ingest_token="school-ingest")
    response = client.post(
        "/api/ingest/events",
        json={
            "kind": "homework_submission",
            "title": "八（2）班作业已提交",
            "body": "42 人",
            "payload": {"class": "八（2）班"},
        },
        headers={"x-edu-ingest-token": "school-ingest"},
    )
    assert response.status_code == 200, response.text
    event = response.json()
    assert event["kind"] == "homework_submission"

    pending = client.get("/api/events", headers=teacher["headers"]).json()["items"]
    assert any(item["id"] == event["id"] for item in pending)

    rows = client.get("/api/audit?action=event.ingested", headers=admin["headers"]).json()["items"]
    assert any(row["subject"] == event["id"] for row in rows)


def test_ingest_rejects_unknown_kind(client):
    client.app.state.settings = dataclasses.replace(client.app.state.settings, ingest_token="school-ingest")
    response = client.post(
        "/api/ingest/events",
        json={"kind": "nope", "title": "x"},
        headers={"x-edu-ingest-token": "school-ingest"},
    )
    assert response.status_code == 400
