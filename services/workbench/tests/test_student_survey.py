"""学生自陈情意量表：题目库、Cronbach α、学段解析、D5 走学生自陈的测试。"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.db import Database
from app.domain.teaching import survey_defs
from app.domain.teaching.homework_delivery_portal import create_portal


def test_cronbach_alpha_high_consistency():
    matrix = [[5, 5, 4, 4], [4, 4, 3, 3], [2, 2, 1, 1], [5, 4, 4, 3]]
    alpha = survey_defs.cronbach_alpha(matrix)
    assert alpha is not None and alpha > 0.7


def test_cronbach_alpha_requires_variance():
    matrix = [[5, 5, 5, 5], [5, 5, 5, 5], [5, 5, 5, 5]]
    assert survey_defs.cronbach_alpha(matrix) is None


def test_grade_level_parsing():
    assert survey_defs.grade_level("三年级") == 3
    assert survey_defs.grade_level("初一") == 7
    assert survey_defs.grade_level("高一") == 10
    assert survey_defs.is_junior("二年级") is True
    assert survey_defs.is_junior("四年级") is False
    assert survey_defs.is_junior("七年级") is False


def test_score_scale_reverses_anxiety():
    scores = survey_defs.score_scale([5, 4, 3, 2], "anxiety")
    assert scores == [5, 4, 3, 4]  # 第 4 题反向：6-2=4


def test_scale_mean_maps_to_100():
    assert survey_defs.scale_mean([5, 5, 1, 5], "efficacy") == 100.0  # 反向题 1→5，全 5 → 100 分


def _seed_class_and_round(client):
    klass = client.post("/api/org/classes", json={"name": "自评测试班", "grade": "七年级", "student_count": 3}).json()
    class_id = klass["id"]
    students = []
    for index in range(3):
        student = client.post(f"/api/class-edu/classes/{class_id}/students",
                              json={"name": "学生" + str(index), "student_no": "20250" + str(index)}).json()
        students.append(student["id"])
    round_resp = client.post("/api/analysis/survey-rounds",
                             json={"class_id": class_id, "name": "期末自评", "term": "2026秋"}).json()
    return class_id, students, round_resp["token"], round_resp["url"]


def test_student_survey_feeds_d5(client, settings):
    class_id, students, token, url = _seed_class_and_round(client)
    assert url.endswith("survey/" + token)

    db = Database(settings.db_path)
    portal_app = create_portal(settings, db)
    levels = [
        {"efficacy": [5, 5, 1, 5], "attribution": [5, 5, 1, 5], "mindset": [5, 5, 1, 5], "anxiety": [1, 1, 1, 5]},
        {"efficacy": [4, 4, 2, 4], "attribution": [4, 4, 2, 4], "mindset": [4, 4, 2, 4], "anxiety": [2, 2, 2, 4]},
        {"efficacy": [2, 2, 4, 2], "attribution": [2, 2, 4, 2], "mindset": [2, 2, 4, 2], "anxiety": [4, 4, 4, 2]},
    ]
    with TestClient(portal_app) as portal:
        for index, student_id in enumerate(students):
            resp = portal.post(f"/survey/{token}",
                               json={"name": "学生" + str(index), "student_no": "20250" + str(index),
                                     "answers": levels[index]})
            assert resp.status_code == 200

    report = client.get(f"/api/analysis/classes/{class_id}/six-dimension").json()
    d5 = next(item for item in report["dimensions"] if item["key"] == "D5")
    # 量表数据进入 detail 的 survey_reference（教师参考），不参与 D5 的事实维度评分
    assert d5["detail"]["survey_reference"] is not None
    assert d5["detail"]["survey_reference"]["efficacy"] is not None
    assert "可观察行为事实" in d5["note"]


def test_teacher_observation_does_not_fake_scale(client):
    """单题（len<3）不构成量表，不进 D5 的事实维度评分，也不进量表参考。"""
    class_id, students, token, _url = _seed_class_and_round(client)
    student_id = students[0]
    # 教师端（旧问卷）往 surveys 写单题数据，source 为 manual，不应被 D5 当作量表
    client.post(f"/api/analysis/students/{student_id}/manual", json={"kind": "surveys", "rows": [
        {"scale": "efficacy", "item_scores": [5], "taken_at": "2026-11-01"},
        {"scale": "attribution", "item_scores": [5], "taken_at": "2026-11-01"},
        {"scale": "mindset", "item_scores": [5], "taken_at": "2026-11-01"},
        {"scale": "anxiety", "item_scores": [1], "taken_at": "2026-11-01"},
    ]})
    report = client.get(f"/api/analysis/students/{student_id}/six-dimension").json()
    d5 = next(item for item in report["dimensions"] if item["key"] == "D5")
    # 单题（len<3）不构成量表，无行为事实数据时 D5 未计算，量表参考也为空
    assert d5["value"] is None
    assert d5["detail"]["survey_reference"] is None
