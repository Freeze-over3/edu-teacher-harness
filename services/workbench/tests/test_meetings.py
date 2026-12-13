"""会议记录：本机存储、校验、列表排序与审计。

只走 HTTP（``TestClient``）；数据库只用来核对"纪要不进待上报队列"这类不对外暴露的事实。
不 mock 任何网络——会议记录本来就不发请求，这条用例链同时也是"没有任何中心调用"的证据。
"""

from __future__ import annotations

import json
from datetime import datetime
from zoneinfo import ZoneInfo

MINUTES = "1. 统一二次函数教学进度；2. 确认周五联考范围；3. 分工整理错题。"


def create_meeting(client, **overrides) -> dict:
    payload = {
        "title": "九年级数学备课组会",
        "held_at": "2026-11-12",
        "participants": "张老师、李老师",
        "summary": "统一进度与联考范围",
        "minutes": MINUTES,
        "actions": [
            {"text": "整理联考双向细目表", "owner": "张老师", "due": "2026-11-14"},
            {"text": "收集各班错题", "owner": "李老师", "due": ""},
        ],
        **overrides,
    }
    response = client.post("/api/meetings", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


# ---- 新建 / 列表 / 详情 ----


def test_create_list_and_detail(client):
    assert client.get("/api/meetings").json()["items"] == []

    created = create_meeting(client)
    assert created["title"] == "九年级数学备课组会"
    assert created["held_at"] == "2026-11-12"
    assert created["participants"] == "张老师、李老师"
    assert created["summary"] == "统一进度与联考范围"
    assert created["minutes"] == MINUTES
    assert created["action_count"] == 2
    assert created["actions"][0]["text"] == "整理联考双向细目表"
    assert created["actions"][0]["owner"] == "张老师"
    assert created["actions"][0]["due"] == "2026-11-14"
    assert created["actions"][0]["todo_id"]
    assert created["actions"][1]["due"] == ""
    assert created["actions"][1]["todo_id"]
    assert created["created_at"] and created["updated_at"]

    # 列表只带摘要字段：纪要全文与待办正文留给详情接口
    listed = client.get("/api/meetings?limit=50").json()["items"]
    assert [item["id"] for item in listed] == [created["id"]]
    assert listed[0]["action_count"] == 2
    assert set(listed[0]) == {
        "id",
        "title",
        "held_at",
        "participants",
        "meeting_type",
        "action_count",
        "created_at",
    }

    detail = client.get(f"/api/meetings/{created['id']}").json()
    assert detail["id"] == created["id"]
    assert detail["minutes"] == MINUTES
    assert len(detail["actions"]) == 2

    assert client.get("/api/meetings/missing").status_code == 404


def test_defaults_held_at_today_and_empty_actions(client):
    created = create_meeting(
        client,
        title="临时碰头",
        held_at="",
        participants="",
        summary="",
        actions=[],
    )
    today = datetime.now(ZoneInfo("Asia/Shanghai")).date().isoformat()
    assert created["held_at"] == today
    assert created["participants"] == ""
    assert created["summary"] == ""
    assert created["actions"] == []
    assert created["action_count"] == 0

    # 只给标题与纪要也能存：其余字段都有缺省
    minimal = client.post(
        "/api/meetings",
        json={"title": "十分钟站会", "minutes": "只同步一句：本周作业量减半。"},
    )
    assert minimal.status_code == 200, minimal.text
    assert minimal.json()["held_at"] == today


def test_create_validation_codes(client):
    missing_title = client.post("/api/meetings", json={"minutes": MINUTES})
    assert missing_title.status_code == 400
    assert missing_title.json()["error"]["code"] == "missing_title"

    blank_title = client.post("/api/meetings", json={"title": "   ", "minutes": MINUTES})
    assert blank_title.status_code == 400
    assert blank_title.json()["error"]["code"] == "missing_title"

    missing_minutes = client.post("/api/meetings", json={"title": "备课组会"})
    assert missing_minutes.status_code == 400
    assert missing_minutes.json()["error"]["code"] == "missing_minutes"

    blank_minutes = client.post("/api/meetings", json={"title": "备课组会", "minutes": "  "})
    assert blank_minutes.status_code == 400
    assert blank_minutes.json()["error"]["code"] == "missing_minutes"

    no_text = client.post(
        "/api/meetings",
        json={"title": "备课组会", "minutes": MINUTES, "actions": [{"owner": "张老师"}]},
    )
    assert no_text.status_code == 400
    assert no_text.json()["error"]["code"] == "bad_action"

    plain_string = client.post(
        "/api/meetings",
        json={"title": "备课组会", "minutes": MINUTES, "actions": ["整理错题"]},
    )
    assert plain_string.status_code == 400
    assert plain_string.json()["error"]["code"] == "bad_action"

    too_long = client.post(
        "/api/meetings",
        json={"title": "会" * 121, "minutes": MINUTES},
    )
    assert too_long.status_code == 400
    assert too_long.json()["error"]["code"] == "text_too_long"

    bad_date = client.post(
        "/api/meetings",
        json={"title": "备课组会", "minutes": MINUTES, "held_at": "下周三"},
    )
    assert bad_date.status_code == 400
    assert bad_date.json()["error"]["code"] == "bad_held_at"

    # 校验失败不留半条记录
    assert client.get("/api/meetings").json()["items"] == []


def test_list_order_and_limit(client):
    old = create_meeting(client, title="第一次月考分析", held_at="2026-11-10")
    new = create_meeting(client, title="联考布置", held_at="2026-11-13")
    middle = create_meeting(client, title="备课组常规会", held_at="2026-11-11")

    listed = client.get("/api/meetings?limit=10").json()["items"]
    assert [item["id"] for item in listed] == [new["id"], middle["id"], old["id"]]

    assert [item["id"] for item in client.get("/api/meetings?limit=1").json()["items"]] == [new["id"]]
    assert client.get("/api/meetings?limit=0").status_code == 422
    assert client.get("/api/meetings?limit=500").status_code == 422


def test_list_puts_newest_first_within_the_same_day(client):
    """同一天记两次会：后保存的在前面（时间戳带微秒，不靠数据库的实现细节）。"""
    first = create_meeting(client, title="上午的会")
    second = create_meeting(client, title="下午的会")

    listed = client.get("/api/meetings?limit=10").json()["items"]
    assert [item["id"] for item in listed] == [second["id"], first["id"]]


# ---- 更新 / 删除 ----


def test_update_fields_and_actions(client):
    created = create_meeting(client)

    updated = client.patch(
        f"/api/meetings/{created['id']}",
        json={
            "actions": [
                {"text": "整理联考双向细目表", "owner": "张老师", "due": "2026-11-15"},
                {"text": "把错题按知识点归类", "owner": "李老师", "due": "2026-11-16"},
                {"text": "周五放学前发出联考通知", "owner": "", "due": ""},
            ],
        },
    ).json()
    assert updated["action_count"] == 3
    assert updated["actions"][0]["due"] == "2026-11-15"
    assert updated["actions"][2]["text"] == "周五放学前发出联考通知"
    assert updated["title"] == created["title"]

    renamed = client.patch(
        f"/api/meetings/{created['id']}",
        json={"title": "九年级数学备课组会（修订）", "participants": "张老师、李老师、王老师"},
    ).json()
    assert renamed["title"].endswith("（修订）")
    assert renamed["participants"] == "张老师、李老师、王老师"
    assert renamed["action_count"] == 3

    # 显式传空时间 = 回到今天，而不是报错
    today = datetime.now(ZoneInfo("Asia/Shanghai")).date().isoformat()
    retimed = client.patch(f"/api/meetings/{created['id']}", json={"held_at": ""}).json()
    assert retimed["held_at"] == today

    # 空 PATCH 不制造一次空更新，原样返回
    untouched = client.patch(f"/api/meetings/{created['id']}", json={}).json()
    assert untouched["updated_at"] == retimed["updated_at"]

    no_title = client.patch(f"/api/meetings/{created['id']}", json={"title": "  "})
    assert no_title.status_code == 400
    assert no_title.json()["error"]["code"] == "missing_title"

    no_minutes = client.patch(f"/api/meetings/{created['id']}", json={"minutes": ""})
    assert no_minutes.status_code == 400
    assert no_minutes.json()["error"]["code"] == "missing_minutes"

    bad_action = client.patch(
        f"/api/meetings/{created['id']}",
        json={"actions": [{"text": "", "owner": "张老师"}]},
    )
    assert bad_action.status_code == 400
    assert bad_action.json()["error"]["code"] == "bad_action"

    assert client.patch("/api/meetings/missing", json={"title": "x"}).status_code == 404


def test_delete_removes_meeting(client):
    keep = create_meeting(client, title="保留的会")
    gone = create_meeting(client, title="删掉的会")

    deleted = client.delete(f"/api/meetings/{gone['id']}").json()
    assert deleted == {"id": gone["id"], "deleted": True}
    assert client.get(f"/api/meetings/{gone['id']}").status_code == 404
    assert [item["id"] for item in client.get("/api/meetings").json()["items"]] == [keep["id"]]
    assert client.delete(f"/api/meetings/{gone['id']}").status_code == 404


# ---- 审计 ----


def test_meeting_writes_are_audited_locally(client):
    created = create_meeting(client)
    client.patch(f"/api/meetings/{created['id']}", json={"actions": []})
    client.delete(f"/api/meetings/{created['id']}")

    audit = client.get("/api/audit?limit=100").json()
    meetings = [item for item in audit["items"] if item["action"].startswith("meeting.")]
    assert [item["action"] for item in meetings] == [
        "meeting.deleted",
        "meeting.updated",
        "meeting.saved",
    ]
    assert all(item["subject"] == created["id"] for item in meetings)

    saved = next(item for item in meetings if item["action"] == "meeting.saved")
    saved_detail = json.loads(saved["detail"])
    assert saved_detail["title"] == "九年级数学备课组会"
    assert saved_detail["action_count"] == 2
    assert "minutes" not in saved_detail
    assert audit["pending_upload"] >= 3

    # 纪要与参会人姓名不进待上报队列：审计只留元数据
    outbox = client.app.state.db.query("SELECT payload FROM audit_outbox")
    payloads = "\n".join(str(row["payload"]) for row in outbox)
    assert "meeting.saved" in payloads
    assert MINUTES not in payloads
    assert "张老师、李老师" not in payloads


# ---- 冒烟：建 → 列 → 开 → 改待办 → 删 ----


def test_meeting_smoke_flow(client):
    created = create_meeting(client, title="期中质量分析会")
    meeting_id = created["id"]

    listed = client.get("/api/meetings?limit=20").json()["items"]
    assert meeting_id in [item["id"] for item in listed]
    assert listed[0]["action_count"] == 2

    opened = client.get(f"/api/meetings/{meeting_id}").json()
    assert opened["minutes"] == MINUTES

    changed = client.patch(
        f"/api/meetings/{meeting_id}",
        json={"actions": [{"text": "汇总各班均分与失分点", "owner": "张老师", "due": "2026-11-15"}]},
    ).json()
    assert changed["action_count"] == 1
    assert changed["actions"][0]["text"] == "汇总各班均分与失分点"

    assert client.delete(f"/api/meetings/{meeting_id}").json()["deleted"] is True
    assert client.get(f"/api/meetings/{meeting_id}").status_code == 404

    actions = {item["action"] for item in client.get("/api/audit?limit=100").json()["items"]}
    assert {"meeting.saved", "meeting.updated", "meeting.deleted"} <= actions


def test_suggest_title_uses_content_without_date_prefix():
    from app.domain.meetings import suggest_title

    title = suggest_title(
        "今天召开消防安全培训会议。会议强调消防通道不能堆放杂物，并安排下周演练。",
        held_at="2026-11-28",
    )
    assert not title.startswith("2026-11-28")
    assert "消防" in title


def test_retitle_legacy_meetings(client):
    created = create_meeting(
        client,
        title="note 2026-11-19_20-24-27.",
        summary="",
        minutes="今天召开消防安全培训会议。会议强调消防通道不能堆放杂物，并安排下周演练。",
    )
    result = client.post("/api/meetings/retitle").json()
    assert result["updated"] >= 1
    detail = client.get(f"/api/meetings/{created['id']}").json()
    assert detail["title"] != "note 2026-11-19_20-24-27."
    assert "消防" in detail["title"]


def test_action_category_creates_grouped_todos(client):
    created = create_meeting(
        client,
        actions=[
            {"text": "学校层面：统一月考评卷安排", "category": "school"},
            {"text": "班级层面：跟进错题订正", "category": "class"},
        ],
    )
    assert created["actions"][0]["category"] == "school"
    assert created["actions"][1]["category"] == "class"
    todos = client.get("/api/workflow/todos?limit=20").json()["items"]
    by_title = {item["title"]: item for item in todos}
    assert by_title["学校层面：统一月考评卷安排"]["type"] == "school.meeting.action"
    assert by_title["班级层面：跟进错题订正"]["type"] == "class.meeting.action"

    # 更新分类时，已有待办的类型同步改变
    updated = client.patch(
        f"/api/meetings/{created['id']}",
        json={"actions": [
            {"text": "学校层面：统一月考评卷安排", "category": "class", "todo_id": created["actions"][0]["todo_id"]},
            {"text": "班级层面：跟进错题订正", "category": "class", "todo_id": created["actions"][1]["todo_id"]},
        ]},
    )
    assert updated.status_code == 200, updated.text
    by_title = {item["title"]: item for item in client.get("/api/workflow/todos?limit=20").json()["items"]}
    assert by_title["学校层面：统一月考评卷安排"]["type"] == "class.meeting.action"


# ---- 摘要要点截止日期 ----

def test_point_due_inferred_from_minutes(client):
    """生成要点时按纪要里的时间词推断截止日期；推断不出就留空，表示无截止。"""
    created = create_meeting(client, summary_points=["周五前交分层作业设计稿", "整理错题本"])
    assert created["point_due"] == {"周五前交分层作业设计稿": "2026-11-13"}


def test_point_due_can_be_set_and_cleared(client):
    """教师可以改截止日期，也可以清空成无截止。"""
    created = create_meeting(client, summary_points=["整理错题本"])
    meeting_id = created["id"]
    patched = client.patch(f"/api/meetings/{meeting_id}", json={"point_due": {"整理错题本": "2026-11-20"}})
    assert patched.status_code == 200, patched.text
    assert patched.json()["point_due"] == {"整理错题本": "2026-11-20"}
    cleared = client.patch(f"/api/meetings/{meeting_id}", json={"point_due": {"整理错题本": ""}})
    assert cleared.json()["point_due"] == {}


def test_action_inherits_point_due(client):
    """把要点加入待办时，待办直接继承这条要点的截止日期。"""
    created = create_meeting(client, summary_points=["下周一对教案"])
    assert created["point_due"]["下周一对教案"] == "2026-11-16"
    patched = client.patch(f'/api/meetings/{created["id"]}', json={"actions": [{"text": "下周一对教案", "category": "class"}]})
    assert patched.json()["actions"][0]["due"] == "2026-11-16"

def test_update_points_reinfers_and_drops_renamed_keys(client):
    """改要点文案后按新文本重新推断，旧文本的截止日期不残留。"""
    created = create_meeting(client, summary_points=["下周一对教案"])
    meeting_id = created["id"]
    assert created["point_due"]["下周一对教案"] == "2026-11-16"
    patched = client.patch(f"/api/meetings/{meeting_id}", json={"summary_points": ["下周三交教案"]})
    assert patched.status_code == 200, patched.text
    assert patched.json()["point_due"] == {"下周三交教案": "2026-11-18"}


def test_point_due_ignores_non_dates_and_past_dates(client):
    """「3-4 课时」不是日期；写成过去的日期按无截止处理。"""
    created = create_meeting(client, summary_points=["备课 3-4 课时", "10月20日交材料", "12月20日交材料"])
    assert created["point_due"] == {"12月20日交材料": "2026-12-20"}