"""成绩诊断模块集成测试：导入试卷 → 统计 → 路由端到端。"""


def _setup(client):
    klass = client.post("/api/org/classes", json={"name": "成绩诊断班", "student_count": 3}).json()
    students = []
    for index, name in enumerate(["张三", "李四", "王五"], start=1):
        student = client.post(
            f"/api/class-edu/classes/{klass['id']}/students",
            json={"name": name, "student_no": f"2026{index:02d}"},
        ).json()
        students.append(student)
    return klass["id"], students


def _import_paper(client, class_id, students):
    return client.post("/api/analysis/exam-papers", json={
        "class_id": class_id,
        "name": "初三上期中",
        "subject": "数学",
        "exam_on": "2026-11-15",
        "full_score": 100,
        "grade_count": 600,
        "questions": [
            {"question_no": "T1", "full_score": 50, "kp_ids": ["二次函数"]},
            {"question_no": "T2", "full_score": 50, "kp_ids": ["几何证明"]},
        ],
        "scores": [
            {"student_id": students[0]["id"], "total_score": 95, "class_rank": 1, "grade_rank": 10,
             "question_scores": [{"question_no": "T1", "score": 48}, {"question_no": "T2", "score": 47}]},
            {"student_id": students[1]["id"], "total_score": 70, "class_rank": 2, "grade_rank": 300,
             "question_scores": [{"question_no": "T1", "score": 40}, {"question_no": "T2", "score": 30}]},
            {"student_id": students[2]["id"], "total_score": 40, "class_rank": 3, "grade_rank": 580,
             "question_scores": [{"question_no": "T1", "score": 25}, {"question_no": "T2", "score": 15}]},
        ],
    }).json()


def test_import_and_list_papers(client):
    class_id, students = _setup(client)
    paper = _import_paper(client, class_id, students)
    assert paper["students"] == 3
    assert paper["questions"] == 2
    papers = client.get(f"/api/analysis/exam-papers?class_id={class_id}").json()
    assert len(papers["items"]) == 1
    assert papers["items"][0]["name"] == "初三上期中"
    assert papers["items"][0]["full_score"] == 100


def test_class_exam_stats(client):
    class_id, students = _setup(client)
    paper = _import_paper(client, class_id, students)
    stats = client.get(f"/api/analysis/exam-papers/{paper['paper_id']}/stats").json()
    overview = stats["overview"]
    assert overview["mean"] == 68.3
    assert overview["median"] == 70.0
    assert overview["max"] == 95.0
    assert overview["min"] == 40.0
    assert overview["pass_rate"] == 66.7
    assert overview["excellent_rate"] == 33.3
    assert overview["low_rate"] == 0.0
    assert stats["layers"] == {"excellent": 1, "good": 1, "middle": 0, "improving": 1}
    knowledge = {item["kp"]: item["score_rate"] for item in stats["knowledge"]}
    assert knowledge["二次函数"] == 75.3
    assert knowledge["几何证明"] == 61.3
    # 排名分布：3 人分布在年级前 25% / 中 50% / 后 25%
    assert stats["rank_distribution"]["grade_count"] == 600
    assert stats["rank_distribution"]["bands"] == {"top25": 1, "mid50": 1, "low25": 1}


def test_student_exam_stats(client):
    class_id, students = _setup(client)
    paper = _import_paper(client, class_id, students)
    stats = client.get(f"/api/analysis/exam-papers/{paper['paper_id']}/students/{students[1]['id']}/stats").json()
    pos = stats["position"]
    assert pos["total_score"] == 70.0
    assert pos["score_rate"] == 70.0
    assert pos["class_rank"] == 2
    assert pos["grade_rank"] == 300
    # 知识点强弱：几何证明低于班级平均（61.3），二次函数高于（75.3）
    knowledge = {item["kp"]: item for item in stats["knowledge"]}
    assert knowledge["几何证明"]["gap"] < 0
    assert knowledge["二次函数"]["gap"] > 0
    # 失分题按失分降序：T2 失 20 分在前
    assert stats["misses"][0]["question_no"] == "T2"
    assert stats["misses"][0]["loss"] == 20.0
