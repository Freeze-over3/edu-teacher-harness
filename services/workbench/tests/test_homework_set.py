"""班级作业套题：草稿、确认与导出。"""

from __future__ import annotations


def _payload(**overrides):
    payload = {
        "class_id": "c-1",
        "subject": "数学",
        "scope": "小数除法",
        "difficulty": "mixed",
        "questions": [
            {"stem": "计算 3.6 ÷ 4", "answer": "0.9", "knowledge_point": "小数除法", "difficulty": "easy"},
            {"stem": "把 2.4 平均分成 3 份，每份是多少？", "answer": "0.8", "difficulty": "medium"},
        ],
    }
    payload.update(overrides)
    return payload


def test_homework_set_draft_confirm_export(client):
    created = client.post("/api/homework/sets", json=_payload())
    assert created.status_code == 200, created.text
    data = created.json()
    assert data["question_count"] == 2
    assert data["status"] == "draft"

    listed = client.get("/api/homework/sets").json()["items"]
    assert any(item["id"] == data["id"] for item in listed)

    confirmed = client.post(f"/api/homework/sets/{data['id']}/confirm")
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "confirmed"



def test_homework_set_rejects_incomplete_question(client):
    response = client.post("/api/homework/sets", json=_payload(questions=[{"stem": "只有题干"}]))
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "incomplete_question"

def test_publish_requires_confirm_and_records_channel(client):
    created = client.post("/api/homework/sets", json=_payload()).json()
    draft = client.post(f"/api/homework/sets/{created['id']}/publish", json={})
    assert draft.status_code == 409
    client.post(f"/api/homework/sets/{created['id']}/confirm")
    published = client.post(f"/api/homework/sets/{created['id']}/publish", json={"note": "周五作业"})
    assert published.status_code == 200, published.text
    body = published.json()
    assert body["channel"] == "manual"
    assert body["status"] == "recorded"
    assert "未配置外发渠道" in body["note"]