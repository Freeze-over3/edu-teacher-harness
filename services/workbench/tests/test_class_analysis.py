"""班级育人分析 + 家长消息接口（仅记录，不外发）。"""

from __future__ import annotations


def _student(client) -> tuple[str, str]:
    klass = client.post("/api/org/classes", json={"name": "分析测试班", "student_count": 2}).json()
    student = client.post(
        f"/api/class-edu/classes/{klass['id']}/students",
        json={"name": "李小明", "student_no": "2025001", "seat_no": "01"},
    ).json()
    return klass["id"], student["id"]


def test_analysis_returns_followups_and_communication(client):
    _, student_id = _student(client)
    client.post(
        f"/api/class-edu/students/{student_id}/notes",
        json={"kind": "observation", "detail": "数学课上多次走神，作业未交。"},
    )
    result = client.get(f"/api/class-edu/students/{student_id}/analysis").json()
    assert result["local_only"] is True
    assert result["signals"]
    assert result["followups"]
    assert result["communication"]["needed"] is True
    assert "家长您好" in result["communication"]["draft"]


def test_parent_message_is_recorded_not_sent(client):
    _, student_id = _student(client)
    sent = client.post(
        f"/api/class-edu/students/{student_id}/parent-messages",
        json={"title": "家校沟通", "body": "想和您同步一下孩子最近在课堂上的表现，方便时回复我。"},
    )
    assert sent.status_code == 200, sent.text
    message = sent.json()
    assert message["channel"] == "manual"
    assert message["status"] == "recorded"
    assert "未配置家长外发渠道" in message["note"]

    listed = client.get(f"/api/class-edu/students/{student_id}/parent-messages").json()["items"]
    assert listed and listed[0]["id"] == message["id"]


def test_parent_message_rejects_too_short(client):
    _, student_id = _student(client)
    response = client.post(f"/api/class-edu/students/{student_id}/parent-messages", json={"body": "太短"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "message_too_short"
