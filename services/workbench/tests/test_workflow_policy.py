"""待办：类型白名单校验；顺延天数独立累加；读列表不再改写待办。"""

from __future__ import annotations


def test_manual_todo_type_must_be_whitelisted(client):
    response = client.post("/api/workflow/todos", json={"title": "不明来路的待办", "type": "totally.unknown"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "unknown_event"


def test_snooze_days_accumulate_and_survive_reads(client):
    created = client.post("/api/workflow/todos", json={"title": "整理教具", "type": "oneoff.task"}).json()

    first = client.post(f"/api/workflow/todos/{created['id']}/snooze", json={"days": 2}).json()
    assert first["snooze_days"] == 2
    assert first["bucket"] == "snoozed"

    second = client.post(f"/api/workflow/todos/{created['id']}/snooze", json={"days": 1}).json()
    assert second["snooze_days"] == 3
    assert second["bucket"] == "overdue"

    # 读列表不再改写顺延天数：GET 不写库
    listed = client.get("/api/workflow/todos?include_backlog=true").json()["items"]
    row = client.app.state.db.query_one(
        "SELECT snooze_days FROM workflow_todos WHERE id = ?", (created["id"],)
    )
    assert row["snooze_days"] == 3
    assert any(item["id"] == created["id"] and item["snooze_days"] == 3 for item in listed)


def test_overdue_todo_is_bucketed_by_due_date(client):
    created = client.post("/api/workflow/todos", json={"title": "过期任务", "type": "oneoff.task"}).json()
    client.app.state.db.execute(
        "UPDATE workflow_todos SET due_at = '2020-01-01T00:00:00+00:00' WHERE id = ?",
        (created["id"],),
    )
    items = client.get("/api/workflow/todos?include_backlog=true").json()["items"]
    row = next(item for item in items if item["id"] == created["id"])
    assert row["bucket"] == "backlog"
    assert row["overdue_days"] > 7
