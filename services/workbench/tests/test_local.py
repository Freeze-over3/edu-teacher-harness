"""本机服务的关键行为：检索降级、确认分档、审计队列。"""

from __future__ import annotations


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
