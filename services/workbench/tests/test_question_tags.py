"""题目认知标注：保存、抽审修改、确认后锁定。"""

from __future__ import annotations


def _payload():
    return {
        "class_id": "c-1",
        "subject": "数学",
        "scope": "小数除法",
        "questions": [
            {"stem": "3.6÷4", "answer": "0.9", "knowledge_point": "小数除法", "difficulty": "easy", "bloom_level": 2, "scenario_type": "常规"},
            {"stem": "设计一道小数除法应用题", "answer": "见解析", "kind": "subjective", "solo_level": 0, "bloom_level": 6, "scenario_type": "新情境"},
        ],
    }


def test_question_tags_saved_and_editable(client):
    created = client.post("/api/homework/sets", json=_payload()).json()
    questions = created["questions"]
    assert questions[0]["bloom_level"] == 2
    assert questions[0]["scenario_type"] == "常规"
    assert questions[1]["solo_level"] == 0

    updated = client.patch(f"/api/homework/sets/{created['id']}/questions/1", json={"bloom_level": 4, "scenario_type": "新情境"})
    assert updated.status_code == 200, updated.text
    assert updated.json()["question"]["bloom_level"] == 4
    assert updated.json()["question"]["scenario_type"] == "新情境"

    client.post(f"/api/homework/sets/{created['id']}/confirm")
    blocked = client.patch(f"/api/homework/sets/{created['id']}/questions/1", json={"bloom_level": 1})
    assert blocked.status_code == 409
