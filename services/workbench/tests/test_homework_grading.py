"""作业回收与批改：客观题规则判分、错题历史回写、统计。"""

from __future__ import annotations


def _set(client, **overrides):
    payload = {
        "class_id": "c-1",
        "subject": "数学",
        "scope": "小数除法",
        "difficulty": "mixed",
        "questions": [
            {"stem": "3.6 ÷ 4 = ?", "answer": "0.9", "kind": "objective", "knowledge_point": "小数除法"},
            {"stem": "2.4 平均分成 3 份，每份多少？", "answer": "0.8", "kind": "objective", "knowledge_point": "小数除法"},
        ],
    }
    payload.update(overrides)
    created = client.post("/api/homework/sets", json=payload).json()
    client.post(f"/api/homework/sets/{created['id']}/confirm")
    return created["id"]


def test_objective_grading_and_history(client):
    klass = client.post("/api/class-edu/classes", json={"name": "五年级1班"}).json()
    student = client.post(f"/api/class-edu/classes/{klass['id']}/students", json={"name": "张三"}).json()
    set_id = _set(client, class_id=klass["id"])
    submitted = client.post(
        f"/api/homework/sets/{set_id}/submissions",
        json={"student_id": student["id"], "answers": [{"no": 1, "answer": "0.9"}, {"no": 2, "answer": "0.7"}]},
    )
    assert submitted.is_success, submitted.text
    graded = client.post(f"/api/homework/sets/{set_id}/grade")
    assert graded.status_code == 200, graded.text
    assert graded.json()["graded"] == 1

    stats = client.get(f"/api/homework/sets/{set_id}/stats").json()
    assert stats["submissions"] == 1
    assert stats["average"] == 0.5
    assert stats["per_question"][0]["correct_rate"] == 1.0

    confirmed = client.post(f"/api/homework/sets/{set_id}/grades/confirm")
    assert confirmed.status_code == 200
    assert confirmed.json()["confirmed"] == 1


def test_requires_confirmed_set_and_known_question(client):
    created = client.post(
        "/api/homework/sets",
        json={"class_id": "c-1", "scope": "x", "questions": [{"stem": "1+1", "answer": "2"}]},
    ).json()
    draft = client.post(f"/api/homework/sets/{created['id']}/submissions", json={"student_id": "s-1", "answers": [{"no": 1, "answer": "2"}]})
    assert draft.status_code == 409
    client.post(f"/api/homework/sets/{created['id']}/confirm")
    bad = client.post(f"/api/homework/sets/{created['id']}/submissions", json={"student_id": "s-1", "answers": [{"no": 9, "answer": "2"}]})
    assert bad.status_code == 400

def test_manual_score_override_and_weak_points(client):
    klass = client.post("/api/class-edu/classes", json={"name": "五年级1班"}).json()
    student = client.post(f"/api/class-edu/classes/{klass['id']}/students", json={"name": "张三"}).json()
    set_id = _set(client, class_id=klass["id"])
    client.post(
        f"/api/homework/sets/{set_id}/submissions",
        json={"student_id": student["id"], "answers": [{"no": 1, "answer": "0.1"}, {"no": 2, "answer": "0.7"}]},
    )
    client.post(f"/api/homework/sets/{set_id}/grade")
    submission = client.get(f"/api/homework/sets/{set_id}/submissions").json()["items"][0]
    adjusted = client.patch(f"/api/homework/sets/{set_id}/submissions/{submission['id']}/scores", json={"scores": [{"no": 1, "score": 1}]})
    assert adjusted.status_code == 200, adjusted.text
    assert adjusted.json()["total_score"] == 1.0

    client.post(f"/api/homework/sets/{set_id}/grades/confirm")
    weak = client.get("/api/homework/weak-points", params={"class_id": klass["id"]}).json()
    assert weak["total"] == 1
    assert weak["items"][0]["knowledge_point"] == "小数除法"

    blocked = client.patch(f"/api/homework/sets/{set_id}/submissions/{submission['id']}/scores", json={"scores": [{"no": 2, "score": 1}]})
    assert blocked.status_code == 409