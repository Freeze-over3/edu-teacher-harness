"""学情分析 D1/D3 复用成绩诊断统计层（score_statistics）的集成测试。"""

from test_six_dimension import _attempts, _class


def _seed_exam_series(client, class_id, student_id):
    """6 次带学生归属的考试成绩（供 D3 趋势）+ 学生目标分。"""
    client.post(f"/api/analysis/students/{student_id}/manual", json={"kind": "exams", "rows": [
        {"date": "2026-06-01", "score": 58, "full_score": 100},
        {"date": "2026-07-01", "score": 62, "full_score": 100},
        {"date": "2026-08-01", "score": 60, "full_score": 100},
        {"date": "2026-09-01", "score": 66, "full_score": 100},
        {"date": "2026-10-01", "score": 70, "full_score": 100},
        {"date": "2026-11-01", "score": 72, "full_score": 100},
    ]})
    client.post(f"/api/analysis/students/{student_id}/target", json={"target_score": 85})


def _seed_exam_paper(client, class_id, student_id):
    """成绩诊断试卷：K1 满分掌握、K2 较差；年级排名 30/600。"""
    return client.post("/api/analysis/exam-papers", json={
        "class_id": class_id, "name": "期末", "subject": "数学", "exam_on": "2026-11-20",
        "full_score": 100, "grade_count": 600,
        "questions": [
            {"question_no": "T1", "full_score": 50, "kp_ids": ["K1"]},
            {"question_no": "T2", "full_score": 50, "kp_ids": ["K2"]},
        ],
        "scores": [{
            "student_id": student_id, "total_score": 90, "class_rank": 1, "grade_rank": 30,
            "question_scores": [{"question_no": "T1", "score": 48}, {"question_no": "T2", "score": 42}],
        }],
    }).json()


def test_d1_reuses_exam_kp_mastery(client):
    class_id, student_id = _class(client)
    _attempts(client, class_id, student_id)
    client.post("/api/analysis/kp-graph", json={"edges": [{"kp_id": "K2", "prereq_kp_id": "K1"}]})
    _seed_exam_series(client, class_id, student_id)
    _seed_exam_paper(client, class_id, student_id)

    report = client.get(f"/api/analysis/students/{student_id}/six-dimension").json()
    d1 = next(item for item in report["dimensions"] if item["key"] == "D1")
    assert d1["value"] is not None
    # 考试知识点掌握度覆盖作业作答：K1=48/50=96、K2=42/50=84 → Mbar=(96+84)/2=90
    assert d1["detail"]["Mbar"] == 90.0


def test_d3_reuses_grade_percentile(client):
    class_id, student_id = _class(client)
    _attempts(client, class_id, student_id)
    client.post("/api/analysis/kp-graph", json={"edges": [{"kp_id": "K2", "prereq_kp_id": "K1"}]})
    _seed_exam_series(client, class_id, student_id)
    _seed_exam_paper(client, class_id, student_id)

    report = client.get(f"/api/analysis/students/{student_id}/six-dimension").json()
    d3 = next(item for item in report["dimensions"] if item["key"] == "D3")
    assert d3["value"] is not None
    # 有年级常模（grade_rank=30/grade_count=600），趋势用年级排名百分位替代班内标准化
    assert any("年级常模" in reason for reason in report["reasons"])


def test_class_import_exams_binds_student(client):
    """班级级导入 /api/analysis/exams 支持 student_id：个体视图 D3 可直接复用。"""
    class_id, student_id = _class(client)
    _attempts(client, class_id, student_id)
    client.post("/api/analysis/kp-graph", json={"edges": [{"kp_id": "K2", "prereq_kp_id": "K1"}]})
    client.post("/api/analysis/exams", json={"class_id": class_id, "exams": [
        {"student_id": student_id, "exam_on": "2026-06-01", "score": 58, "full_score": 100},
        {"student_id": student_id, "exam_on": "2026-07-01", "score": 62, "full_score": 100},
        {"student_id": student_id, "exam_on": "2026-08-01", "score": 60, "full_score": 100},
        {"student_id": student_id, "exam_on": "2026-09-01", "score": 66, "full_score": 100},
        {"student_id": student_id, "exam_on": "2026-10-01", "score": 70, "full_score": 100},
        {"student_id": student_id, "exam_on": "2026-11-01", "score": 72, "full_score": 100},
    ]})
    client.post(f"/api/analysis/students/{student_id}/target", json={"target_score": 85})

    report = client.get(f"/api/analysis/students/{student_id}/six-dimension").json()
    d3 = next(item for item in report["dimensions"] if item["key"] == "D3")
    # 班级级导入绑定 student_id 后，个体视图 D3 能出分（无需 manual 端点）
    assert d3["value"] is not None
