"""能力包：默认开启、学校可关、工具集与提示词随包走。"""

from __future__ import annotations

from app.domain import capabilities


def test_default_packs_are_listed(client, teacher):
    items = client.get("/api/capabilities", headers=teacher["headers"]).json()["items"]
    keys = {item["key"] for item in items}
    assert {"org", "lesson", "homework", "class_edu", "knowledge", "shared", "todo", "account"} <= keys
    lesson = next(item for item in items if item["key"] == "lesson")
    assert lesson["enabled"] is True
    assert "{grade}" in lesson["prompt"]
    assert "edu_save_lesson_plan" in lesson["tools"]


def test_admin_can_disable_a_pack_for_the_school(client, admin, teacher):
    response = client.put(
        "/api/school/capabilities/class_edu", json={"enabled": False}, headers=admin["headers"]
    )
    assert response.status_code == 200, response.text

    items = client.get("/api/capabilities", headers=teacher["headers"]).json()["items"]
    pack = next(item for item in items if item["key"] == "class_edu")
    assert pack["enabled"] is False
    assert pack["prompt"] == ""

    db = client.app.state.db
    tools = capabilities.enabled_tools(db, teacher["school"]["id"])
    assert "edu_add_student" not in tools
    assert "edu_list_classes" in tools


def test_required_packs_cannot_be_disabled(client, admin, teacher):
    response = client.put(
        "/api/school/capabilities/lesson", json={"enabled": False}, headers=admin["headers"]
    )
    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "capability_required"

    items = client.get("/api/capabilities", headers=teacher["headers"]).json()["items"]
    lesson = next(item for item in items if item["key"] == "lesson")
    assert lesson["enabled"] is True
    assert lesson["required"] is True
    assert "{grade}" in lesson["prompt"]


def test_required_pack_stays_enabled_even_with_a_stale_override(client, admin, teacher):
    db = client.app.state.db
    db.execute(
        """INSERT INTO school_capabilities (school_id, key, enabled, updated_at)
           VALUES (?, 'lesson', 0, datetime('now'))
           ON CONFLICT (school_id, key) DO UPDATE SET enabled = 0""",
        (teacher["school"]["id"],),
    )
    items = client.get("/api/capabilities", headers=teacher["headers"]).json()["items"]
    lesson = next(item for item in items if item["key"] == "lesson")
    assert lesson["enabled"] is True
    tools = capabilities.enabled_tools(db, teacher["school"]["id"])
    assert "edu_save_lesson_plan" in tools


def test_teacher_cannot_toggle_capabilities(client, teacher):
    response = client.put(
        "/api/school/capabilities/lesson", json={"enabled": False}, headers=teacher["headers"]
    )
    assert response.status_code == 403


def test_unknown_pack_is_rejected(client, admin):
    response = client.put(
        "/api/school/capabilities/nope", json={"enabled": True}, headers=admin["headers"]
    )
    assert response.status_code == 404
