"""任职关系与班级动态：学科边界、班主任边界、自动事件。"""

from __future__ import annotations

from app.core.clock import now_iso
from app.domain.teaching import activity, permissions


def _class(client):
    return client.post("/api/org/classes", json={"name": "权责测试班", "student_count": 2}).json()["id"]


def _profile(class_name: str, subject: str = "数学", *, head: bool = False) -> dict:
    rows = [{"class_name": class_name, "subject": subject, "role": "subject_teacher"}]
    if head:
        rows.append({"class_name": class_name, "subject": "", "role": "head_teacher"})
    return {"account": "teacher-x", "assignments": rows, "classes": [class_name], "roles": []}


def test_subject_teacher_scoped_and_head_only(client):
    class_id = _class(client)
    name = client.get("/api/org/classes").json()["items"][0]["name"]
    db = client.app.state.db
    subject_teacher = _profile(name, "数学")
    permissions.sync(db, subject_teacher)
    assert permissions.can(db, subject_teacher, class_id, subject="数学")
    assert not permissions.can(db, subject_teacher, class_id, subject="语文")
    assert not permissions.can(db, subject_teacher, class_id, head_only=True)

    head = _profile(name, "数学", head=True)
    permissions.sync(db, head)
    assert permissions.can(db, head, class_id, head_only=True)
    # 班主任在本班任意学科都有权限：任职缓存与兼容路径给同一结论，不再被 403。
    assert permissions.can(db, head, class_id, subject="语文") is True
    assert permissions.can(db, head, class_id, subject="数学") is True


def test_head_teacher_only_assignment_has_subject_permission(client):
    """只挂了班主任任职的账号，也能在本班做该学科的事。"""
    class_id = _class(client)
    name = client.get("/api/org/classes").json()["items"][0]["name"]
    db = client.app.state.db
    profile = {
        "account": "teacher-y",
        "assignments": [{"class_name": name, "subject": "", "role": "head_teacher"}],
        "classes": [name],
        "roles": [],
    }
    permissions.sync(db, profile)
    assert permissions.can(db, profile, class_id, subject="数学")
    permissions.require(db, profile, class_id, subject="数学")


def test_activity_event_recorded_and_listed(client):
    class_id = _class(client)
    db = client.app.state.db
    event = activity.record(
        db,
        class_id=class_id,
        student_id="",
        actor_account="teacher-x",
        actor_role="subject_teacher",
        source_subject="数学",
        event_type="homework",
        source_type="homework_set",
        source_id="set-1",
        title="作业发布：小数除法",
        summary="全班统一",
    )
    items = activity.list_for_class(db, class_id)
    assert items[0]["id"] == event["id"]
    assert items[0]["source_subject"] == "数学"
    assert items[0]["head_read_at"] is None
    activity.mark_read(db, event["id"])
    assert activity.list_for_class(db, class_id)[0]["head_read_at"]
