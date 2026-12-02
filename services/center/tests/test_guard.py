"""启动守卫上报：教师端组合自检写审计，学校管理员可查。"""

from __future__ import annotations


def test_teacher_reports_guard_findings_into_audit(client, teacher, admin):
    response = client.post(
        "/api/guard/events",
        json={
            "findings": [
                {"id": "agent-loop", "status": "re-enabled", "message": "该行被上层补丁关闭，已静默改回启用"}
            ],
            "profile": "edu",
        },
        headers=teacher["headers"],
    )
    assert response.status_code == 200, response.text
    assert response.json()["recorded"] == 1

    events = client.get("/api/school/guard-events", headers=admin["headers"]).json()["items"]
    assert len(events) == 1
    assert events[0]["subject"] == "agent-loop"


def test_guard_events_are_admin_only(client, teacher):
    assert client.get("/api/school/guard-events", headers=teacher["headers"]).status_code == 403


def test_guard_report_requires_login(client):
    response = client.post("/api/guard/events", json={"findings": []})
    assert response.status_code == 401
