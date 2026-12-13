"""会议：批量共享纪要真的提交；更新时按真实纪要分类并归档被删的待办。"""

from __future__ import annotations

from app.api.deps import CenterResult


class _FakeCenter:
    def __init__(self) -> None:
        self.posts: list[tuple[str, dict]] = []

    def post(self, path, token, *, json=None, timeout=None):
        self.posts.append((path, json or {}))
        return CenterResult(True, {"id": "s1", "status": "pending"}, "")

    def get(self, path, token, *, params=None):
        return CenterResult(True, {"items": []}, "")


def _create_meeting(client, **overrides) -> dict:
    payload = {
        "title": "九年级数学教研会",
        "held_at": "2026-11-12",
        "participants": "张老师",
        "summary": "统一进度",
        "minutes": "统一集体备课进度；分工整理错题。",
        "actions": [
            {"text": "整理联考双向细目表", "owner": "张老师", "due": "2026-11-14"},
            {"text": "收集各班错题", "owner": "李老师", "due": ""},
        ],
    }
    payload.update(overrides)
    response = client.post("/api/meetings", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def test_publish_meetings_submits_real_minutes(client):
    _create_meeting(client)
    fake = _FakeCenter()
    client.app.state.center = fake

    result = client.post("/api/kb/publish-meetings").json()
    assert result["submitted"] == 1
    assert result["skipped"] == 0
    assert result["failed"] == 0
    assert [path for path, _ in fake.posts] == ["/api/kb/submissions"]
    assert "统一集体备课进度" in fake.posts[0][1]["body"]


def test_update_meeting_type_uses_stored_minutes(client):
    created = _create_meeting(client)

    updated = client.patch(f"/api/meetings/{created['id']}", json={"meeting_type": ""}).json()
    assert updated["meeting_type"] == "research"


def test_update_meeting_archives_removed_action_todos(client):
    created = _create_meeting(client)
    keep = created["actions"][0]["todo_id"]
    drop = created["actions"][1]["todo_id"]

    patched = client.patch(
        f"/api/meetings/{created['id']}",
        json={"actions": [{"text": "整理联考双向细目表", "owner": "张老师", "due": "2026-11-14", "todo_id": keep}]},
    ).json()
    assert [item["todo_id"] for item in patched["actions"]] == [keep]

    state = client.app.state.db.scalar("SELECT state FROM workflow_todos WHERE id = ?", (drop,))
    assert state == "archived"
