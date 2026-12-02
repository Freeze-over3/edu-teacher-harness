"""原生工具的 HTTP 契约：tools/index.js 里每个教学工具打的路径与字段。

这一组用例和 `packages/composition/tools/index.js` 是同一条契约的两端：
工具改参数、本机服务改字段，任何一侧漂移都会在这里失败。测试名对应工具名。
"""

from __future__ import annotations

import pytest


def _class(client) -> str:
    return client.post("/api/class-edu/classes", json={"name": "八（2）班", "grade": "八年级"}).json()["id"]


def test_edu_list_classes_and_my_week(client):
    assert client.get("/api/org/classes").json() == {"items": []}
    week = client.get("/api/org/my-week?days=3").json()
    assert len(week["days"]) == 3


def test_edu_create_homework_and_record_error(client):
    created = client.post(
        "/api/homework/assignments",
        json={"title": "第三单元练习", "subject": "数学", "class_id": "", "sample_total": 40, "sample_count": 12},
    )
    assert created.status_code == 200, created.text
    assignment_id = created.json()["id"]

    item = client.post(
        f"/api/homework/assignments/{assignment_id}/errors",
        json={"no": "3", "knowledge_point": "勾股定理", "error_type": "符号错误", "count": 5, "note": ""},
    )
    assert item.status_code == 200, item.text
    detail = client.get(f"/api/homework/assignments/{assignment_id}").json()
    assert any(entry.get("count") == 5 for entry in detail.get("items", []))

    listing = client.get("/api/homework/assignments?limit=20&status=").json()["items"]
    assert listing[0]["id"] == assignment_id


def test_edu_generate_and_confirm_review(client):
    assignment_id = client.post(
        "/api/homework/assignments",
        json={"title": "小测", "subject": "数学", "class_id": "", "sample_total": 30, "sample_count": 10},
    ).json()["id"]
    client.post(
        f"/api/homework/assignments/{assignment_id}/errors",
        json={"no": "1", "knowledge_point": "分数", "error_type": "通分错误", "count": 4, "note": ""},
    )

    draft = client.post(f"/api/homework/assignments/{assignment_id}/review")
    assert draft.status_code == 200, draft.text

    confirmed = client.post(
        f"/api/homework/assignments/{assignment_id}/review/confirm",
        json={"manual": ["error_cause_accurate", "practice_fit"], "note": "讲评课用"},
    )
    assert confirmed.status_code == 200, confirmed.text


def test_edu_list_and_add_student(client):
    class_id = _class(client)
    created = client.post(
        "/api/class-edu/students",
        json={"class_id": class_id, "name": "王小明", "student_no": "07", "seat_no": "3"},
    )
    assert created.status_code == 200, created.text
    student_id = created.json()["id"]

    listing = client.get(f"/api/class-edu/students?class_id={class_id}").json()["items"]
    assert any(item["id"] == student_id for item in listing)


def test_edu_add_observation(client):
    class_id = _class(client)
    student_id = client.post(
        "/api/class-edu/students", json={"class_id": class_id, "name": "李小雨"}
    ).json()["id"]

    note = client.post(
        f"/api/class-edu/students/{student_id}/notes",
        json={
            "kind": "observation",
            "detail": "周三数学课主动上台讲了解题步骤，过程完整。",
            "title": "课堂发言",
            "occurred_on": "2026-11-11",
        },
    )
    assert note.status_code == 200, note.text


def test_edu_create_and_review_followup_card(client):
    class_id = _class(client)
    student_id = client.post(
        "/api/class-edu/students", json={"class_id": class_id, "name": "赵小满"}
    ).json()["id"]

    card = client.post(
        f"/api/class-edu/students/{student_id}/cards",
        json={
            "observe": "连续两次作业未交",
            "evidence": "11 月 3 日、11 月 5 日作业本空白",
            "next_step": "课间单独问清原因，约定补交时间",
            "due_on": "2026-11-14",
        },
    )
    assert card.status_code == 200, card.text
    card_id = card.json()["id"]

    reviewed = client.post(
        f"/api/class-edu/cards/{card_id}/review",
        json={"state": "acted", "note": "已谈过，约定周五补交", "next_due_on": ""},
    )
    assert reviewed.status_code == 200, reviewed.text


def test_edu_list_todos(client):
    body = client.get("/api/workflow/todos?limit=20&include_backlog=false").json()
    assert "items" in body


def test_edu_meetings(client):
    meeting = client.post(
        "/api/meetings",
        json={"title": "数学组教研", "minutes": "讨论第三单元进度与作业量。", "actions": [{"text": "统一作业量"}]},
    )
    assert meeting.status_code == 200, meeting.text
    meeting_id = meeting.json()["id"]
    assert client.get(f"/api/meetings/{meeting_id}").status_code == 200
    assert any(item["id"] == meeting_id for item in client.get("/api/meetings?limit=20").json()["items"])
