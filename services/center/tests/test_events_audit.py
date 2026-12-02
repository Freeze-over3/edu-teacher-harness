"""事件队列与审计：中心排队、教师拉取回执、本机审计补报、按动作查询。"""

from __future__ import annotations


def _push(client, admin, **overrides) -> dict:
    payload = {"kind": "homework_submission", "title": "八（2）班作业已提交", "body": "42 人提交"}
    payload.update(overrides)
    response = client.post("/api/school/events", json=payload, headers=admin["headers"])
    assert response.status_code == 200, response.text
    return response.json()


def test_admin_pushes_event_and_teacher_sees_it_once(client, admin, teacher):
    _push(client, admin)
    pending = client.get("/api/events", headers=teacher["headers"]).json()["items"]
    assert len(pending) == 1
    assert pending[0]["kind"] == "homework_submission"

    acked = client.post(f"/api/events/{pending[0]['id']}/ack", headers=teacher["headers"]).json()
    assert acked["acked"] is True
    assert client.get("/api/events", headers=teacher["headers"]).json()["items"] == []


def test_events_are_per_teacher(client, admin, teacher, make_teacher):
    _push(client, admin)
    other = make_teacher("event02", "事件老师")
    client.post(
        f"/api/events/{client.get('/api/events', headers=teacher['headers']).json()['items'][0]['id']}/ack",
        headers=teacher["headers"],
    )
    assert client.get("/api/events", headers=other["headers"]).json()["items"], "另一位教师仍然能看到"


def test_unknown_kind_is_rejected(client, admin):
    response = client.post(
        "/api/school/events", json={"kind": "nope", "title": "x"}, headers=admin["headers"]
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "bad_kind"


def test_only_admin_pushes_events(client, teacher):
    response = client.post("/api/school/events", json={"kind": "notice", "title": "x"}, headers=teacher["headers"])
    assert response.status_code == 403


def test_teacher_ingests_local_audit(client, admin, teacher):
    response = client.post(
        "/api/audit/events",
        json={
            "items": [
                {"action": "lesson.confirmed", "subject": "plan-1", "detail": {"version": 2}},
                {"action": "knowledge.created", "subject": "doc-1"},
            ]
        },
        headers=teacher["headers"],
    )
    assert response.status_code == 200
    assert response.json()["recorded"] == 2

    rows = client.get("/api/audit", params={"action": "lesson.confirmed"}, headers=admin["headers"]).json()["items"]
    assert rows
    assert rows[0]["subject"] == "plan-1"
    assert rows[0]["teacher_id"] == teacher["teacher"]["id"]
    assert "teacher-client" in rows[0]["detail"]


def test_ingested_audit_keeps_occurred_at(client, admin, teacher):
    client.post(
        "/api/audit/events",
        json={"items": [{"action": "lesson.saved", "subject": "plan-9", "occurred_at": "2026-11-01T08:00:00+00:00"}]},
        headers=teacher["headers"],
    )
    rows = client.get("/api/audit", params={"action": "lesson.saved"}, headers=admin["headers"]).json()["items"]
    assert rows[0]["created_at"].startswith("2026-11-01T08:00:00")


def test_bad_timestamp_is_rejected(client, teacher):
    response = client.post(
        "/api/audit/events",
        json={"items": [{"action": "x", "occurred_at": "yesterday"}]},
        headers=teacher["headers"],
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "bad_timestamp"


def test_audit_query_is_admin_only(client, teacher):
    assert client.get("/api/audit", headers=teacher["headers"]).status_code == 403
