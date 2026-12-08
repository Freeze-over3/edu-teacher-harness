"""本机教学业务域：班级/课表、班级育人、作业讲评、待办与审计。

这些用例只走 HTTP（``TestClient``），数据库只用于核对"待办是否被关闭""迁移是否落表"
这类不对外暴露的事实；不 mock 任何网络，因为本模块本来就不发请求。
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.domain.teaching import homework, org, workflow


# ---- 工具 ----


def create_class(client, name: str = "五（2）班", **overrides) -> dict:
    payload = {"name": name, "grade": "五年级", "student_count": 40, **overrides}
    response = client.post("/api/org/classes", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def create_student(client, class_id: str, name: str = "李小明", **overrides) -> dict:
    payload = {"class_id": class_id, "name": name, "student_no": "05", "seat_no": "3", **overrides}
    response = client.post("/api/class-edu/students", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def create_assignment(client, class_id: str = "", **overrides) -> dict:
    payload = {
        "title": "第三单元练习",
        "class_id": class_id,
        "sample_total": 40,
        "sample_count": 20,
        **overrides,
    }
    response = client.post("/api/homework/assignments", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def add_item(client, assignment_id: str, **overrides) -> dict:
    payload = {
        "no": "3",
        "knowledge_point": "面积与周长",
        "error_type": "概念混淆",
        "count": 9,
        **overrides,
    }
    response = client.post(f"/api/homework/assignments/{assignment_id}/items", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


# ---- 班级与课表 ----


def test_class_crud_and_normalized_duplicate(client):
    assert client.get("/api/org/classes").json()["items"] == []

    created = create_class(client, "五（2）班")
    assert created["name"] == "五（2）班"
    assert created["student_count"] == 40
    assert created["slot_count"] == 0
    assert created["my_assignment_count"] == 1
    assert created["updated_at"]

    duplicate = client.post("/api/org/classes", json={"name": "五(2)班", "grade": "五年级"})
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "class_exists"
    assert "五（2）班" in duplicate.json()["error"]["message"]

    empty = client.post("/api/org/classes", json={"name": "   "})
    assert empty.status_code == 400
    assert empty.json()["error"]["code"] == "missing_name"

    updated = client.patch(
        f"/api/org/classes/{created['id']}",
        json={"grade": "六年级", "student_count": 38},
    ).json()
    assert updated["grade"] == "六年级"
    assert updated["student_count"] == 38

    deleted = client.delete(f"/api/org/classes/{created['id']}").json()
    assert deleted["deleted"] is True
    assert client.get("/api/org/classes").json()["items"] == []
    # 软删除后允许重建同名班级
    assert create_class(client, "五（2）班")["name"] == "五（2）班"


def test_timetable_conflict_force_and_clear(client):
    klass = create_class(client)
    class_id = klass["id"]
    first = client.post(
        f"/api/org/classes/{class_id}/timetable",
        json={"weekday": 1, "period": 2, "subject": "数学", "room": "201"},
    ).json()
    assert first["conflict"] is False
    assert first["slot"]["adjusted"] == 1

    conflict = client.post(
        f"/api/org/classes/{class_id}/timetable",
        json={"weekday": 1, "period": 2, "subject": "语文"},
    ).json()
    assert conflict["conflict"] is True
    assert conflict["existing"]["subject"] == "数学"
    assert "数学" in conflict["message"]

    replaced = client.post(
        f"/api/org/classes/{class_id}/timetable",
        json={"weekday": 1, "period": 2, "subject": "语文", "force": True},
    ).json()
    assert replaced["conflict"] is False
    assert replaced["slot"]["subject"] == "语文"

    week = client.get(f"/api/org/classes/{class_id}/timetable").json()
    assert len(week["weekdays"]) == 5
    assert [day["label"] for day in week["weekdays"]] == ["周一", "周二", "周三", "周四", "周五"]
    assert week["weekdays"][0]["slots"][0]["subject"] == "语文"

    cleared = client.post(
        f"/api/org/classes/{class_id}/timetable",
        json={"weekday": 1, "period": 2, "subject": "  ", "force": True},
    ).json()
    assert cleared == {"conflict": False, "slot": None}
    assert client.get(f"/api/org/classes/{class_id}/timetable").json()["weekdays"][0]["slots"] == []

    bad = client.post(
        f"/api/org/classes/{class_id}/timetable",
        json={"weekday": 6, "period": 1, "subject": "数学"},
    )
    assert bad.status_code == 422


def test_my_week_shape_and_fixed_weekdays(client):
    klass = create_class(client)
    client.post(
        f"/api/org/classes/{klass['id']}/timetable",
        json={"weekday": 1, "period": 1, "subject": "数学", "room": "201"},
    )

    days = client.get("/api/org/my-week?days=5").json()["days"]
    assert len(days) == 5
    assert all(day["date"] and day["label"] and isinstance(day["slots"], list) for day in days)

    fixed = org.my_week(client.app.state.db, days=3, today=date(2026, 11, 9))
    assert [day["date"] for day in fixed] == ["2026-11-09", "2026-11-10", "2026-11-11"]
    assert fixed[0]["slots"][0]["subject"] == "数学"
    assert fixed[0]["slots"][0]["class_name"] == klass["name"]

    friday = org.my_week(client.app.state.db, days=3, today=date(2026, 11, 13))
    assert [day["weekday"] for day in friday] == [5, 1, 2]  # 跳过周末


def test_class_edu_class_list_and_create(client):
    listed = client.get("/api/class-edu/classes").json()
    assert listed["items"] == []
    created = client.post(
        "/api/class-edu/classes",
        json={"name": "三（1）班", "grade": "三年级", "student_count": 36},
    ).json()
    assert created["name"] == "三（1）班"
    assert client.get("/api/class-edu/classes").json()["items"][0]["id"] == created["id"]


# ---- 班级育人 ----


def test_student_roster_crud(client):
    class_id = create_class(client)["id"]
    created = create_student(client, class_id)
    assert created["class_id"] == class_id
    assert created["name"] == "李小明"

    duplicate = client.post(
        "/api/class-edu/students",
        json={"class_id": class_id, "name": "王小红", "student_no": "05"},
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "student_no_exists"

    by_class = client.get(f"/api/class-edu/classes/{class_id}/students").json()["items"]
    assert [item["id"] for item in by_class] == [created["id"]]
    flat = client.get("/api/class-edu/students").json()["items"]
    assert flat[0]["name"] == "李小明"
    assert client.get(f"/api/class-edu/students?class_id={class_id}").json()["items"] == flat

    fetched = client.get(f"/api/class-edu/students/{created['id']}").json()
    assert fetched["student_no"] == "05"

    patched = client.patch(
        f"/api/class-edu/students/{created['id']}",
        json={"seat_no": "8"},
    ).json()
    assert patched["seat_no"] == "8"

    profiled = client.patch(
        f"/api/class-edu/students/{created['id']}",
        json={"profile": {
            "gender": "F", "birthday": "2012-03-04", "role": "语文课代表", "boarding": True,
            "family": "三口之家", "family_note": "家长晚间可联系", "study": "阅读理解稳定",
            "personality": "细心", "health": "无特殊",
            "parents": [{"name": "李女士", "rel": "母亲", "phone": "13800000000"}],
        }},
    ).json()
    assert profiled["gender"] == "F"
    assert profiled["birthday"] == "2012-03-04"
    assert profiled["boarding"] is True
    assert profiled["parents"][0]["name"] == "李女士"
    fetched_profile = client.get(f"/api/class-edu/students/{created['id']}").json()
    assert fetched_profile["study"] == "阅读理解稳定"

    other = create_student(client, class_id, name="王小红", student_no="06")
    duplicate_no = client.patch(
        f"/api/class-edu/students/{created['id']}",
        json={"student_no": "06"},
    )
    assert duplicate_no.status_code == 409
    assert duplicate_no.json()["error"]["code"] == "student_no_exists"

    assert client.delete(f"/api/class-edu/students/{created['id']}").json()["deleted"] is True
    assert client.get(f"/api/class-edu/classes/{class_id}/students").json()["items"][0]["id"] == other["id"]
    assert client.get(f"/api/class-edu/students/{created['id']}").status_code == 404


def test_student_rejects_fields_outside_whitelist(client):
    class_id = create_class(client)["id"]
    response = client.post(
        "/api/class-edu/students",
        json={"class_id": class_id, "name": "李小明", "phone": "13800000000"},
    )
    assert response.status_code == 422


def test_notes_validation_and_delete(client):
    class_id = create_class(client)["id"]
    student_id = create_student(client, class_id)["id"]

    created = client.post(
        f"/api/class-edu/students/{student_id}/notes",
        json={"kind": "observation", "detail": "主动帮同学讲题"},
    ).json()
    assert created["kind"] == "observation"
    assert created["detail"] == "主动帮同学讲题"

    communication = client.post(
        f"/api/class-edu/students/{student_id}/notes",
        json={"kind": "communication", "detail": "与家长沟通了作业习惯"},
    )
    assert communication.status_code == 200

    listing = client.get(f"/api/class-edu/students/{student_id}/notes").json()["items"]
    assert len(listing) == 2

    bad_kind = client.post(
        f"/api/class-edu/students/{student_id}/notes",
        json={"kind": "score", "detail": "单元测验 95 分"},
    )
    assert bad_kind.status_code == 400
    assert bad_kind.json()["error"]["code"] == "invalid_note_kind"

    too_short = client.post(
        f"/api/class-edu/students/{student_id}/notes",
        json={"kind": "evidence", "detail": "好"},
    )
    assert too_short.status_code == 400
    assert too_short.json()["error"]["code"] == "text_too_short"

    labelled = client.post(
        f"/api/class-edu/students/{student_id}/notes",
        json={"kind": "observation", "detail": "这个后进生今天又没交作业"},
    )
    assert labelled.status_code == 400
    assert labelled.json()["error"]["code"] == "label_forbidden"

    assert client.delete(f"/api/class-edu/notes/{created['id']}").json()["deleted"] is True
    assert len(client.get(f"/api/class-edu/students/{student_id}/notes").json()["items"]) == 1


def test_card_three_part_flow_and_reviews(client):
    class_id = create_class(client)["id"]
    student_id = create_student(client, class_id)["id"]

    same = client.post(
        f"/api/class-edu/students/{student_id}/cards",
        json={"observe": "小组讨论沉默", "evidence": "小组讨论沉默", "next_step": "安排一次主持"},
    )
    assert same.status_code == 400
    assert same.json()["error"]["code"] == "evidence_not_specific"

    created = client.post(
        f"/api/class-edu/students/{student_id}/cards",
        json={
            "observe": "小组讨论沉默",
            "evidence": "连续两天讨论环节未发言",
            "next_step": "下次课安排他做小组记录员",
        },
    ).json()
    assert created["state"] == "watching"
    assert created["evidence"].startswith("连续两天")

    listing = client.get(f"/api/class-edu/students/{student_id}/cards").json()["items"]
    assert [item["id"] for item in listing] == [created["id"]]
    assert client.get(f"/api/class-edu/cards?state=watching").json()["items"][0]["id"] == created["id"]

    no_note = client.post(
        f"/api/class-edu/cards/{created['id']}/review",
        json={"state": "acted", "note": ""},
    )
    assert no_note.status_code == 400
    assert no_note.json()["error"]["code"] == "text_too_short"

    acted = client.post(
        f"/api/class-edu/cards/{created['id']}/review",
        json={"state": "acted", "note": "课后已单独沟通"},
    ).json()
    assert acted["state"] == "acted"
    assert acted["reviews"][0]["note"] == "课后已单独沟通"

    again = client.post(
        f"/api/class-edu/cards/{created['id']}/review",
        json={"state": "acted", "note": "重复推进"},
    )
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "card_transition_not_allowed"

    closed = client.post(
        f"/api/class-edu/cards/{created['id']}/review",
        json={"state": "closed", "note": "已能主动发言，关闭跟进"},
    ).json()
    assert closed["state"] == "closed"
    assert closed["closed_on"]
    assert len(closed["reviews"]) == 2
    assert client.get("/api/class-edu/overview").json()["open_cards"] == 0

    missing = client.get("/api/class-edu/cards/missing")
    assert missing.status_code == 404


# ---- 作业与讲评 ----


def test_sample_label_rule():
    assert homework.sample_label(42, 24) == "非全班统计"
    assert homework.sample_label(42, 42) == "全班统计"
    assert homework.sample_label(0, 0) == "未填样本"
    assert homework.sample_label(42, 0) == "未填样本"


def test_assignment_sample_validation_and_class_snapshot(client):
    too_many = client.post(
        "/api/homework/assignments",
        json={"title": "练习", "sample_total": 40, "sample_count": 41},
    )
    assert too_many.status_code == 400
    assert too_many.json()["error"]["code"] == "count_exceeds_total"

    missing_total = client.post(
        "/api/homework/assignments",
        json={"title": "练习", "sample_total": 0, "sample_count": 5},
    )
    assert missing_total.status_code == 400
    assert missing_total.json()["error"]["code"] == "total_missing"

    missing_title = client.post("/api/homework/assignments", json={"title": "  "})
    assert missing_title.status_code == 400
    assert missing_title.json()["error"]["code"] == "missing_title"

    klass = create_class(client)
    assignment = create_assignment(client, klass["id"])
    assert assignment["class_name"] == klass["name"]
    assert assignment["sample_label"] == "非全班统计"
    assert assignment["scope_limited"] is True
    assert assignment["status"] == "draft"

    client.patch(f"/api/org/classes/{klass['id']}", json={"name": "五（3）班"})
    again = client.get(f"/api/homework/assignments/{assignment['id']}").json()
    assert again["class_name"] == "五（2）班"  # 创建时快照，不随班级改名变化

    listed = client.get("/api/homework/assignments?limit=50").json()["items"]
    assert [item["id"] for item in listed] == [assignment["id"]]
    assert listed[0]["sample_label"] == "非全班统计"

    assert client.get("/api/homework/assignments/missing").status_code == 404


def test_item_crud_and_bounds(client):
    class_id = create_class(client)["id"]
    assignment = create_assignment(client, class_id)

    missing_no = client.post(
        f"/api/homework/assignments/{assignment['id']}/items",
        json={"knowledge_point": "面积", "count": 3},
    )
    assert missing_no.status_code == 400
    assert missing_no.json()["error"]["code"] == "missing_no"

    too_many = client.post(
        f"/api/homework/assignments/{assignment['id']}/items",
        json={"no": "3", "knowledge_point": "面积", "count": 30},
    )
    assert too_many.status_code == 400
    assert too_many.json()["error"]["code"] == "count_exceeds_sample"

    first = add_item(client, assignment["id"])
    assert first["items"][0]["no"] == "3"
    assert first["item_count"] == 1

    # 旧契约路径 /errors 与 /items 等价
    second = client.post(
        f"/api/homework/assignments/{assignment['id']}/errors",
        json={"no": "5", "knowledge_point": "单位换算", "error_type": "漏写单位", "count": 4},
    ).json()
    assert len(second["items"]) == 2
    assert second["item_count"] == 2

    updated = client.patch(
        f"/api/homework/assignments/{assignment['id']}",
        json={"title": "第三单元练习（修订）"},
    ).json()
    assert updated["title"].endswith("（修订）")

    item_id = second["items"][0]["id"]
    assert client.delete(
        f"/api/homework/assignments/{assignment['id']}/items/{item_id}"
    ).json()["deleted"] is True
    assert len(client.get(f"/api/homework/assignments/{assignment['id']}").json()["items"]) == 1


def test_review_generation_orders_and_keeps_snapshot(client):
    assignment = create_assignment(client)
    add_item(client, assignment["id"], no="3", knowledge_point="面积与周长", error_type="概念混淆", count=9)
    add_item(client, assignment["id"], no="5", knowledge_point="面积与周长", error_type="漏写单位", count=4)
    add_item(client, assignment["id"], no="7", knowledge_point="分数加法", error_type="计算失误", count=12)

    generated = client.post(f"/api/homework/assignments/{assignment['id']}/review", json={}).json()
    assert generated["status"] == "reviewing"
    review = generated["review"]
    assert [step["count"] for step in review["steps"]] == [12, 9, 4]
    assert review["sample_scope"] == "20/40"
    assert review["sample_label"] == "非全班统计"
    assert review["origin"] == "rule"
    assert len(review["practice"]) == 4
    assert {item["knowledge_point"] for item in review["practice"]} == {"面积与周长", "分数加法"}

    # 讲评稿是快照：新增错因不会改掉已生成的内容
    before = client.get(f"/api/homework/assignments/{assignment['id']}").json()
    add_item(client, assignment["id"], no="6", knowledge_point="单位换算", error_type="漏写单位", count=5)
    after = client.get(f"/api/homework/assignments/{assignment['id']}").json()
    assert after["review"]["steps"] == before["review"]["steps"]

    regenerated = client.post(f"/api/homework/assignments/{assignment['id']}/review", json={}).json()
    assert len(regenerated["review"]["steps"]) == 4


def test_review_requires_items_and_sample(client):
    empty = create_assignment(client, sample_total=0, sample_count=0)
    no_items = client.post(f"/api/homework/assignments/{empty['id']}/review", json={})
    assert no_items.status_code == 400
    assert no_items.json()["error"]["code"] == "items_empty"

    with_item = add_item(client, empty["id"], count=0)
    assert with_item["item_count"] == 1
    missing_sample = client.post(f"/api/homework/assignments/{empty['id']}/review", json={})
    assert missing_sample.status_code == 400
    assert missing_sample.json()["error"]["code"] == "sample_missing"


def test_review_confirm_checks_close_todo_and_lock(client):
    assignment = create_assignment(client)
    add_item(client, assignment["id"])
    client.post(f"/api/homework/assignments/{assignment['id']}/review", json={})

    partial = client.post(
        f"/api/homework/assignments/{assignment['id']}/review/confirm",
        json={"manual": ["error_cause_accurate"]},
    )
    assert partial.status_code == 400
    assert partial.json()["error"]["code"] == "checks_incomplete"
    assert "补练" in partial.json()["error"]["message"]

    confirmed = client.post(
        f"/api/homework/assignments/{assignment['id']}/review/confirm",
        json={"manual": ["error_cause_accurate", "practice_fit"], "note": "课后讲评用"},
    )
    assert confirmed.status_code == 200, confirmed.text
    body = confirmed.json()
    assert body["status"] == "done"
    assert body["review"]["status"] == "confirmed"
    assert body["review"]["confirmed_at"]

    rows = client.app.state.db.query(
        "SELECT state FROM workflow_todos WHERE object_type = 'homework' AND object_id = ?",
        (assignment["id"],),
    )
    assert rows and all(row["state"] == "done" for row in rows)

    again = client.post(
        f"/api/homework/assignments/{assignment['id']}/review/confirm",
        json={"manual": ["error_cause_accurate", "practice_fit"]},
    )
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "review_confirmed"


def test_review_confirm_without_review_is_rejected(client):
    assignment = create_assignment(client)
    response = client.post(
        f"/api/homework/assignments/{assignment['id']}/review/confirm",
        json={"manual": ["error_cause_accurate", "practice_fit"]},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "review_missing"


# ---- 待办 ----


def test_manual_todo_visible_complete_archive(client):
    created = client.post(
        "/api/workflow/todos",
        json={"title": "批改周记", "note": "两个班"},
    ).json()
    assert created["state"] == "open"
    assert created["title"] == "批改周记"
    assert created["bucket"] == "today"

    listed = client.get("/api/workflow/todos?limit=20").json()["items"]
    assert any(item["id"] == created["id"] for item in listed)

    completed = client.post(f"/api/workflow/todos/{created['id']}/complete", json={}).json()
    assert completed["state"] == "done"
    assert completed["done_at"]

    assert client.get("/api/workflow/todos").json()["items"] == []
    done = client.get("/api/workflow/todos?include_done=true").json()["items"]
    assert done[0]["state"] == "done"

    second = client.post("/api/workflow/todos", json={"title": "整理错题"}).json()
    archived = client.post(f"/api/workflow/todos/{second['id']}/archive", json={}).json()
    assert archived["state"] == "archived"
    assert client.post("/api/workflow/todos/missing/complete", json={}).status_code == 404


def test_todo_reopen_and_daily_rollover(client):
    oneoff = client.post("/api/workflow/todos", json={"title": "一次性任务", "type": "oneoff.task"}).json()
    client.post(f"/api/workflow/todos/{oneoff['id']}/complete", json={})
    done = client.get("/api/workflow/todos?include_done=true").json()["items"]
    assert any(item["id"] == oneoff["id"] and item["state"] == "done" for item in done)
    reopened = client.post(f"/api/workflow/todos/{oneoff['id']}/reopen", json={}).json()
    assert reopened["state"] == "open" and reopened["done_at"] is None

    daily = client.post("/api/workflow/todos", json={"title": "每日整理", "type": "daily.task"}).json()
    client.post(f"/api/workflow/todos/{daily['id']}/complete", json={})
    db = client.app.state.db
    db.execute(
        "UPDATE workflow_todos SET done_at = ? WHERE id = ?",
        ((datetime.now(timezone.utc) - timedelta(days=2)).isoformat(), daily["id"]),
    )
    listed = client.get("/api/workflow/todos?include_done=true").json()["items"]
    assert any(item["id"] == daily["id"] and item["state"] == "open" for item in listed)

    client.post(f"/api/workflow/todos/{oneoff['id']}/complete", json={})
    db.execute(
        "UPDATE workflow_todos SET done_at = ? WHERE id = ?",
        ((datetime.now(timezone.utc) - timedelta(days=2)).isoformat(), oneoff["id"]),
    )
    listed = client.get("/api/workflow/todos?include_done=true").json()["items"]
    assert all(item["id"] != oneoff["id"] for item in listed)


def test_generated_todo_dedupes_and_closes_with_review(client):
    assignment = create_assignment(client)
    # 同一对象重复挂待办（例如重新提交）只保留一条开着的记录
    workflow.emit_todo(
        client.app.state.db,
        type="homework.review_pending",
        object_type="homework",
        object_id=assignment["id"],
        payload={"id": assignment["id"], "title": assignment["title"], "class_name": ""},
    )
    rows = client.app.state.db.query(
        "SELECT * FROM workflow_todos WHERE object_type = 'homework' AND object_id = ? AND state = 'open'",
        (assignment["id"],),
    )
    assert len(rows) == 1
    assert rows[0]["type"] == "homework.review_pending"

    # 夜间/周末生成的待办默认要顺延；include_deferred 用于核对与测试，不影响前端默认行为
    deferred = client.get("/api/workflow/todos?include_deferred=true").json()["items"]
    assert any(item["object_id"] == assignment["id"] for item in deferred)

    # 把交付时间拨到过去，验证默认列表的过滤与"完成"闭环
    client.app.state.db.execute(
        "UPDATE workflow_todos SET deliver_at = '2020-01-01T00:00:00+00:00' WHERE id = ?",
        (rows[0]["id"],),
    )
    visible = client.get("/api/workflow/todos").json()["items"]
    assert visible[0]["id"] == rows[0]["id"]
    client.post(f"/api/workflow/todos/{rows[0]['id']}/complete", json={})


def test_next_delivery_quiet_hours():
    tz = ZoneInfo("Asia/Shanghai")
    assert workflow.next_delivery(datetime(2026, 11, 13, 20, 0, tzinfo=tz)) == datetime(
        2026, 11, 16, 7, 30, tzinfo=tz
    )  # 周五晚 → 周一 7:30
    assert workflow.next_delivery(datetime(2026, 11, 14, 9, 0, tzinfo=tz)) == datetime(
        2026, 11, 16, 7, 30, tzinfo=tz
    )  # 周六 → 周一 7:30
    assert workflow.next_delivery(datetime(2026, 11, 10, 6, 0, tzinfo=tz)) == datetime(
        2026, 11, 10, 7, 30, tzinfo=tz
    )
    daytime = datetime(2026, 11, 10, 10, 0, tzinfo=tz)
    assert workflow.next_delivery(daytime) == daytime


def test_todo_snooze_bucket_and_backlog(client):
    created = client.post("/api/workflow/todos", json={"title": "整理教具"}).json()
    # 手工待办立即可见；把 due_at 拨到 8 天前，rollover 后应进 backlog、默认列表隐藏
    client.app.state.db.execute(
        "UPDATE workflow_todos SET due_at = '2020-01-01T00:00:00+00:00', deliver_at = '2020-01-01T00:00:00+00:00' WHERE id = ?",
        (created["id"],),
    )
    assert client.get("/api/workflow/todos").json()["items"] == []
    backlog = client.get("/api/workflow/todos?include_backlog=true").json()["items"]
    assert backlog[0]["bucket"] == "backlog"

    snoozed = client.post(f"/api/workflow/todos/{created['id']}/snooze", json={"days": 2}).json()
    assert snoozed["id"] == created["id"]


# ---- 审计 ----


def test_teaching_writes_are_audited_locally(client):
    class_id = create_class(client)["id"]
    client.post(
        f"/api/org/classes/{class_id}/timetable",
        json={"weekday": 1, "period": 2, "subject": "数学"},
    )
    student_id = create_student(client, class_id)["id"]
    client.post(
        f"/api/class-edu/students/{student_id}/notes",
        json={"kind": "observation", "detail": "主动帮同学讲题"},
    )
    card = client.post(
        f"/api/class-edu/students/{student_id}/cards",
        json={"observe": "小组讨论沉默", "evidence": "连续两天未发言", "next_step": "安排主持"},
    ).json()
    client.post(
        f"/api/class-edu/cards/{card['id']}/review",
        json={"state": "acted", "note": "课后已单独沟通"},
    )
    assignment = create_assignment(client, class_id)
    add_item(client, assignment["id"])
    client.post(f"/api/homework/assignments/{assignment['id']}/review", json={})
    manual = client.post("/api/workflow/todos", json={"title": "批改周记"}).json()
    client.post(f"/api/workflow/todos/{manual['id']}/complete", json={})

    audit = client.get("/api/audit?limit=100").json()
    actions = {item["action"] for item in audit["items"]}
    assert {
        "org.class_created",
        "org.timetable_updated",
        "class_edu.student_created",
        "class_edu.note_created",
        "class_edu.card_created",
        "class_edu.card_reviewed",
        "homework.assignment_created",
        "homework.item_added",
        "homework.review_generated",
        "workflow.todo_emitted",
        "workflow.todo_completed",
    } <= actions
    assert audit["pending_upload"] >= 1
