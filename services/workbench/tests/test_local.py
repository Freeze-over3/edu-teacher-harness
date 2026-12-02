"""本机服务的关键行为：课程包、成品文件、检索降级、确认分档、审计队列。"""

from __future__ import annotations

import base64

import pytest


def package(**overrides) -> dict:
    document = {
        "meta": {
            "grade": "八年级",
            "subject": "数学",
            "lesson_title": "勾股定理",
            "duration_total": 40,
        },
        "blocks": [
            {"type": "objective", "text": "理解勾股定理并会用它计算"},
            {"type": "activity", "name": "拼图导入", "duration_min": 8},
            {"type": "check", "method": "课堂练习", "criteria": "三题全对"},
        ],
    }
    document.update(overrides)
    return document


def test_health_reports_offline_center(client):
    body = client.get("/api/health").json()
    assert body["ok"] is True
    assert body["center_configured"] is False
    assert body["center_reachable"] is False


def test_whoami_uses_launch_identity(client):
    body = client.get("/api/auth/me").json()
    assert body["teacher"]["name"] == "张老师"
    assert body["school"]["code"] == "demo"
    assert body["source"] == "env"


def test_settings_workspace_roundtrip(client):
    assert client.get("/api/settings").json()["workspace_dir"] == ""
    client.put("/api/settings/workspace", json={"workspace_dir": "D:/教育/工作区"})
    assert client.get("/api/settings").json()["workspace_dir"] == "D:/教育/工作区"


def _attach_pair(client, workspace, plan_id: str) -> None:
    """备齐两份成品：回检要求 .docx 与 .pptx 都在，才能确认。"""
    for name in ("勾股定理-教案.docx", "勾股定理-课件.pptx"):
        path = workspace / name
        path.write_bytes(b"PK\x03\x04" + name.encode("utf-8"))
        response = client.post(f"/api/lesson-plans/{plan_id}/files", json={"path": str(path)})
        assert response.status_code == 200, response.text


def test_lesson_plan_save_and_confirm(client, workspace):
    created = client.post("/api/lesson-plans", json={"document": package()}).json()
    plan_id = created["asset"]["id"]
    assert created["asset"]["status"] == "draft"
    assert created["document"]["meta"]["lesson_title"] == "勾股定理"

    listed = client.get("/api/lesson-plans").json()["items"]
    assert [item["id"] for item in listed] == [plan_id]

    rejected = client.post(
        f"/api/lesson-plans/{plan_id}/confirm",
        json={"checks": {"manual": ["objective_match"]}},
    )
    assert rejected.status_code == 400
    assert rejected.json()["error"]["code"] == "checks_incomplete"

    # 回检：成品不全时先拦住，而不是让"只有教案没有课件"的课程包被确认。
    blocked = client.post(
        f"/api/lesson-plans/{plan_id}/confirm",
        json={"checks": {"manual": ["objective_match", "answer_correct", "activity_feasible"]}},
    )
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "readiness_blocked"
    assert "pptx" in blocked.json()["error"]["message"]

    _attach_pair(client, workspace, plan_id)
    ready = client.get(f"/api/lesson-plans/{plan_id}/readiness").json()
    assert ready["decision"] in ("ready", "manual_review")
    assert ready["has_docx"] is True and ready["has_pptx"] is True

    confirmed = client.post(
        f"/api/lesson-plans/{plan_id}/confirm",
        json={
            "checks": {
                "manual": ["objective_match", "answer_correct", "activity_feasible"],
                "note": "已核对",
            }
        },
    ).json()
    assert confirmed["asset"]["status"] == "confirmed"
    assert confirmed["asset"]["confirmed_at"]


def test_readiness_reports_missing_deliverables(client, workspace):
    plan_id = client.post("/api/lesson-plans", json={"document": package()}).json()["asset"]["id"]
    signals = client.get(f"/api/lesson-plans/{plan_id}/readiness").json()
    assert signals["decision"] == "needs_revision"
    assert signals["reasons"] == ["缺 .docx 教案", "缺 .pptx 课件"]
    assert signals["files"] == 0

    docx = workspace / "只有教案.docx"
    docx.write_bytes(b"PK\x03\x04docx")
    client.post(f"/api/lesson-plans/{plan_id}/files", json={"path": str(docx)})
    partial = client.get(f"/api/lesson-plans/{plan_id}/readiness").json()
    assert partial["has_docx"] is True
    assert partial["has_pptx"] is False
    assert partial["reasons"] == ["缺 .pptx 课件"]


def test_lesson_plan_rejects_invalid_document(client):
    response = client.post("/api/lesson-plans", json={"document": {"meta": {}, "blocks": []}})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "lesson_plan_invalid"


def test_version_after_revision_returns_to_draft(client, workspace):
    created = client.post("/api/lesson-plans", json={"document": package()}).json()
    plan_id = created["asset"]["id"]
    _attach_pair(client, workspace, plan_id)
    client.post(
        f"/api/lesson-plans/{plan_id}/confirm",
        json={"checks": {"manual": ["objective_match", "answer_correct", "activity_feasible"]}},
    )
    revised = client.post(
        f"/api/lesson-plans/{plan_id}/versions",
        json={"document": package(), "note": "调整导入时长"},
    ).json()
    assert revised["asset"]["version"] == 2
    assert revised["asset"]["status"] == "draft"


def test_attach_lesson_file_from_workspace(client, workspace):
    plan_id = client.post("/api/lesson-plans", json={"document": package()}).json()["asset"]["id"]
    source = workspace / "勾股定理-课件.pptx"
    source.write_bytes(b"PK\x03\x04fake-pptx")

    attached = client.post(f"/api/lesson-plans/{plan_id}/files", json={"path": str(source)}).json()
    assert attached["filename"] == "勾股定理-课件.pptx"

    listing = client.get(f"/api/lesson-plans/{plan_id}/files").json()["items"]
    assert len(listing) == 1

    blocked = client.get(f"/api/lesson-plans/{plan_id}/files/{attached['id']}")
    assert blocked.status_code == 409
    client.patch(f"/api/lesson-plans/{plan_id}/files/{attached['id']}/confirm")
    download = client.get(f"/api/lesson-plans/{plan_id}/files/{attached['id']}")
    assert download.status_code == 200
    assert download.content == b"PK\x03\x04fake-pptx"
    assert "attachment" in download.headers["content-disposition"]


def test_attach_rejects_file_outside_workspace(client, tmp_path):
    plan_id = client.post("/api/lesson-plans", json={"document": package()}).json()["asset"]["id"]
    outside = tmp_path / "elsewhere.docx"
    outside.write_bytes(b"PK\x03\x04")
    response = client.post(f"/api/lesson-plans/{plan_id}/files", json={"path": str(outside)})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "outside_workspace"


def test_attach_rejects_wrong_type(client, workspace):
    plan_id = client.post("/api/lesson-plans", json={"document": package()}).json()["asset"]["id"]
    source = workspace / "备注.txt"
    source.write_text("hello", encoding="utf-8")
    response = client.post(f"/api/lesson-plans/{plan_id}/files", json={"path": str(source)})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "bad_file_type"


def test_attach_accepts_base64_content(client):
    plan_id = client.post("/api/lesson-plans", json={"document": package()}).json()["asset"]["id"]
    response = client.post(
        f"/api/lesson-plans/{plan_id}/files",
        json={
            "filename": "教案.docx",
            "content_base64": base64.b64encode(b"PK\x03\x04docx").decode("ascii"),
        },
    )
    assert response.status_code == 200
    assert response.json()["filename"] == "教案.docx"


def test_private_knowledge_search_works_without_center(client):
    client.post("/api/knowledge", json={"title": "勾股定理导入素材", "body": "用拼图法导入，先算面积再发现关系"})

    listing = client.get("/api/knowledge").json()
    assert len(listing["own"]) == 1
    assert listing["shared"] == []

    result = client.get("/api/knowledge/search", params={"q": "勾股定理"}).json()
    assert result["center"]["ok"] is False
    assert result["items"][0]["scope"] == "own"
    assert result["composed_permission"] == "private"


def test_confirmation_high_risk_requires_acknowledgement(client):
    created = client.post(
        "/api/confirmations",
        json={
            "kind": "external_send",
            "title": "把班级成绩发给家长群",
            "risk": "high",
            "payload": {"rationale": "含学生成绩"},
        },
    ).json()
    assert created["risk"] == "high"

    refused = client.post(f"/api/confirmations/{created['id']}/confirm", json={})
    assert refused.status_code == 400
    assert refused.json()["error"]["code"] == "risk_ack_required"

    approved = client.post(
        f"/api/confirmations/{created['id']}/confirm",
        json={"acknowledge_risk": True},
    ).json()
    assert approved["status"] == "approved"


def test_confirmation_batch_skips_high_risk(client):
    low = client.post("/api/confirmations", json={"title": "保存课程包", "risk": "low"}).json()
    high = client.post(
        "/api/confirmations",
        json={"title": "外发成绩", "risk": "high", "payload": {"rationale": "含成绩"}},
    ).json()
    result = client.post("/api/confirmations/batch-confirm", json={"ids": [low["id"], high["id"]]}).json()
    assert [item["id"] for item in result["approved"]] == [low["id"]]
    assert result["blocked"] == [{"id": high["id"], "reason": "high_risk_requires_single"}]


def test_low_risk_confirmation_can_be_undone(client):
    item = client.post("/api/confirmations", json={"title": "删除草稿", "risk": "low"}).json()
    client.post(f"/api/confirmations/{item['id']}/confirm", json={})
    undone = client.post(f"/api/confirmations/{item['id']}/undo").json()
    assert undone["status"] == "pending"


def test_high_risk_confirmation_cannot_be_undone(client):
    item = client.post(
        "/api/confirmations",
        json={"title": "外发成绩", "risk": "high", "payload": {"rationale": "含成绩"}},
    ).json()
    client.post(f"/api/confirmations/{item['id']}/confirm", json={"acknowledge_risk": True})
    response = client.post(f"/api/confirmations/{item['id']}/undo")
    assert response.status_code == 409


def test_audit_records_locally_and_queues_for_upload(client):
    client.post("/api/knowledge", json={"title": "资料", "body": "内容"})
    audit = client.get("/api/audit").json()
    actions = [item["action"] for item in audit["items"]]
    assert "knowledge.created" in actions
    assert audit["pending_upload"] >= 1

    flush = client.post("/api/audit/flush").json()
    assert flush["sent"] == 0
    assert flush["pending"] >= 1
    assert "未配置校内中心" in flush["error"] or "缺少教师令牌" in flush["error"]


def test_bootstrap_marks_offline_when_center_missing(client):
    body = client.get("/api/bootstrap").json()
    assert body["offline"] is True
    assert body["center"]["configured"] is False
    assert body["teacher"]["name"] == "张老师"
    assert body["capabilities"] == []


def test_unknown_knowledge_document_returns_404(client):
    response = client.get("/api/knowledge/missing")
    assert response.status_code == 404


def test_knowledge_search_can_limit_to_personal(client):
    client.post("/api/knowledge", json={"title": "平行四边形面积", "body": "底乘高"})
    own = client.get("/api/knowledge/search", params={"q": "平行四边形", "corpus": "own"}).json()
    assert own["items"] and all(item["scope"] == "own" for item in own["items"])

    public = client.get("/api/knowledge/search", params={"q": "平行四边形", "corpus": "public"}).json()
    assert public["items"] == []
    assert public["center"]["ok"] is False


def test_writing_polish_rejects_short_text(client):
    response = client.post("/api/writing/polish", json={"text": "太短"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "text_too_short"
