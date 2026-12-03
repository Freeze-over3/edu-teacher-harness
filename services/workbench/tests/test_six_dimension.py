"""六维学情分析：缺数据不出分、有数据按规格计算、批改确认自动落作答。"""

from __future__ import annotations


def _class(client):
    klass = client.post("/api/org/classes", json={"name": "六维测试班", "student_count": 2}).json()
    student = client.post(
        f"/api/class-edu/classes/{klass['id']}/students",
        json={"name": "王小明", "student_no": "2025001"},
    ).json()
    return klass["id"], student["id"]


def _attempts(client, class_id, student_id):
    rows = []
    for index, (kp, difficulty, correct, bloom, solo, scenario) in enumerate([
        ("K1", 1, True, 1, 1, "常规"),
        ("K1", 2, True, 2, 2, "常规"),
        ("K1", 3, False, 3, 2, "新情境"),
        ("K2", 1, True, 1, 1, "常规"),
        ("K2", 2, False, 2, 1, "新情境"),
        ("K2", 3, False, 3, 2, "新情境"),
    ], start=1):
        rows.append({
            "student_id": student_id,
            "question_no": index,
            "kp_ids": [kp],
            "bloom_level": bloom,
            "solo_level": solo,
            "scenario_type": scenario,
            "correct": correct,
            "difficulty": difficulty,
            "time_spent_sec": 120,
            "answered_at": "2026-11-01T10:00:00+00:00",
        })
    return client.post("/api/analysis/attempts", json={"class_id": class_id, "attempts": rows}).json()


def test_report_with_no_data_returns_no_fake_scores(client):
    class_id, _ = _class(client)
    report = client.get(f"/api/analysis/classes/{class_id}/six-dimension").json()
    assert report["dimensions"]
    for item in report["dimensions"]:
        if item["key"] in ("D1", "D2", "D3", "D4", "D5", "D6"):
            assert item["value"] is None
    assert report["reasons"]


def test_report_with_data_computes_available_dimensions(client):
    class_id, student_id = _class(client)
    assert _attempts(client, class_id, student_id)["saved"] == 6
    client.post("/api/analysis/kp-graph", json={"edges": [{"kp_id": "K2", "prereq_kp_id": "K1"}]})
    client.post("/api/analysis/exams", json={"class_id": class_id, "exams": [
        {"exam_on": "2026-06-01", "score": 58, "full_score": 100},
        {"exam_on": "2026-07-01", "score": 62, "full_score": 100},
        {"exam_on": "2026-08-01", "score": 60, "full_score": 100},
        {"exam_on": "2026-09-01", "score": 66, "full_score": 100},
        {"exam_on": "2026-10-01", "score": 70, "full_score": 100},
        {"exam_on": "2026-11-01", "score": 72, "full_score": 100},
    ]})
    client.post("/api/analysis/behaviors", json={"class_id": class_id, "rows": [{
        "day": "2026-11-01", "effective_minutes": 60, "planned_minutes": 80,
        "corrections_done": 4, "corrections_total": 5, "second_correct_rate": 0.8,
        "tasks_done": 3, "tasks_planned": 4, "reviews": 6,
    }]})
    client.post(f"/api/analysis/classes/{class_id}/target", json={"target_score": 85})
    report = client.get(f"/api/analysis/classes/{class_id}/six-dimension").json()
    by_key = {item["key"]: item for item in report["dimensions"]}
    assert by_key["D1"]["value"] is not None
    assert by_key["D2"]["value"] is not None
    assert by_key["D3"]["value"] is not None
    assert by_key["D4"]["value"] is not None
    # 无量表时 D5 只输出可观察行为事实，不折算成量表分
    assert by_key["D5"]["value"] is None
    assert by_key["D5"]["detail"]["behavior_facts"]["E"] is not None
    assert any("可观察行为事实" in reason for reason in report["reasons"])
    assert by_key["D6"]["value"] is None
    assert report["weakest"] is not None


def test_homework_confirmation_writes_attempts(client):
    class_id, student_id = _class(client)
    created = client.post("/api/homework/sets", json={
        "class_id": class_id,
        "subject": "数学",
        "scope": "小数除法",
        "questions": [
            {"stem": "3.6÷4", "answer": "0.9", "kind": "objective", "knowledge_point": "小数除法", "difficulty": "easy"},
            {"stem": "2.4÷3", "answer": "0.8", "kind": "objective", "knowledge_point": "小数除法", "difficulty": "medium"},
        ],
    }).json()
    client.post(f"/api/homework/sets/{created['id']}/confirm")
    client.post(f"/api/homework/sets/{created['id']}/submissions", json={"student_id": student_id, "answers": [
        {"no": 1, "answer": "0.9"}, {"no": 2, "answer": "0.7"},
    ]})
    client.post(f"/api/homework/sets/{created['id']}/grade")
    client.post(f"/api/homework/sets/{created['id']}/grades/confirm")
    status = client.get(f"/api/analysis/classes/{class_id}/status").json()
    assert status["attempts"] == 2
