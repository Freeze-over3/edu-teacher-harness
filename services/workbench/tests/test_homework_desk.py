"""教师作业工作台：任教范围、处理量、人工复核、重复提交与重试。"""
from app.domain.teaching import routes


def test_latest_activity_keeps_each_paper_when_a_class_submits_together(client, monkeypatch):
    klass=client.post("/api/class-edu/classes",json={"name":"活动班"}).json()["id"]
    role={"role":"subject_teacher","class_name":"活动班","subject":"数学"}
    monkeypatch.setattr(routes,"teacher_profile",lambda *_:{"assignments":[role]})
    kids=[client.post(f"/api/class-edu/classes/{klass}/students",json={"name":f"学生{i}"}).json()["id"] for i in range(26)]
    ids=[]
    for count in (1,26):
        paper=client.post("/api/homework/sets",json={"class_id":klass,"subject":"数学","scope":"同名材料",
            "questions":[{"stem":"1+1","answer":"2"}]}).json()["id"]
        path="/api/homework/sets/"+paper
        assert client.post(path+"/confirm").is_success
        for i in range(count):
            assert client.post(path+"/submissions",json={"student_id":kids[i],"answers":[{"no":1,"answer":"2"}]}).is_success
        ids.append(paper)
    activity=client.get("/api/homework/desk").json()["activity"]
    assert sorted(row["id"] for row in activity)==sorted(ids)


def test_assignment_profile_without_personal_settings(client, monkeypatch):
    from dataclasses import replace
    from datetime import date
    from app.api.deps import CenterResult
    from app.domain.center import Center
    app = client.app
    settings = replace(app.state.settings, center_url="http://school.invalid", teacher_account="")
    monkeypatch.setattr(routes.state, "session", lambda *args: {"valid": True, "token": "test"})
    monkeypatch.setattr(routes.state, "identity", lambda *args: {"account": "local-test"})
    def profile(active, db):
        assert active.teacher_account == "local-test"
        return {"account": active.teacher_account, "classes": ["旧班"], "assignments": []}
    monkeypatch.setattr(routes, "teacher_profile", profile)
    row = {"class_name": "新班", "subject": "数学", "role": "subject_teacher", "valid_from": date.today().isoformat()}
    current = [row]
    def assignments(self, path, token):
        assert (path, token) == ("/api/homework/report/assignments", "test")
        return CenterResult(True, {"assignments": list(current)})
    monkeypatch.setattr(Center, "get", assignments)
    monkeypatch.setattr(routes.homework_set, "now_iso", lambda: "2000-01-01T23:59:00Z")
    assert routes._homework_profile(app.state.db, settings)["classes"] == ["新班"]
    current.clear()
    assert routes._homework_profile(app.state.db, settings)["classes"] == []
    assert routes._homework_roles(app.state.db, settings) == []


def test_desk_review_flow(client, monkeypatch):
    class_id = client.post("/api/class-edu/classes", json={"name": "一班"}).json()["id"]
    student = client.post(f"/api/class-edu/classes/{class_id}/students", json={"name": "示例"}).json()["id"]
    paper = {"class_id": class_id, "scope": "加法", "subject": "数学", "questions": [{"stem": "1+1", "answer": "2"}]}
    set_id = client.post("/api/homework/sets", json=paper).json()["id"]
    client.post("/api/homework/sets", json={**paper, "subject": "历史"})
    role = {"role": "subject_teacher", "class_name": "一班", "subject": "数学"}
    profile = {"assignments": [role, {**role, "subject": "历史", "valid_to": "2001-01-01"}]}
    monkeypatch.setattr(routes, "teacher_profile", lambda settings, db: profile)
    base = f"/api/homework/sets/{set_id}"
    assert [s["id"] for s in client.get("/api/homework/desk").json()["items"]] == [set_id]
    assert client.post(base + "/confirm").is_success
    payload = {"student_id": student, "create_only": True, "answers": [{"no": 1, "answer": "3"}]}
    sub = client.post(base + "/submissions", json=payload).json()["id"]
    assert client.post(base + "/submissions", json=payload).status_code == 409
    assert client.get("/api/homework/desk").json()["items"][0]["pending"] == 1
    assert client.post(base + "/grade").json()["graded"] == 1
    assert client.post(base + "/grade").json()["graded"] == 0
    old_version = client.get(base + "/submissions").json()["items"][0]["review_version"]
    score = {"scores": [{"no": 1, "score": 0.5}], "review_version": old_version}
    new_version = client.patch(base + f"/submissions/{sub}/scores", json=score).json()["review_version"]
    confirm = {"submission_ids": [sub], "versions": {sub: old_version}}
    assert client.post(base + "/grades/confirm", json=confirm).status_code == 409
    assert client.get(base + "/review-insights").is_success
    confirm["versions"][sub] = new_version
    assert client.post(base + "/grades/confirm", json=confirm).json()["confirmed"] == 1
    assert client.post(base + "/grade").json()["graded"] == 0
    item = client.get("/api/homework/desk").json()["items"][0]
    assert (item["reviewing"], item["reviewed"], item["reviewed_score"], item["month_graded"]) == (0, 1, 0.5, 1)
    slides = client.post(base + "/review-slides", json={"question_nos": [1]})
    assert slides.is_success and slides.content.startswith(b"PK")
    profile["assignments"] = [{**role, "class_name": "二班"}]
    assert client.get("/api/homework/desk").json()["items"] == []
    assert client.get(base + "/review-insights").status_code == 403
    assert client.post(base + "/review-slides", json={"question_nos": [1]}).status_code == 403
