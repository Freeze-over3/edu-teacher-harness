"""教师投稿与审核：教师只读，管理员批准后入库。"""

from __future__ import annotations


def _submit(client, teacher, **overrides) -> dict:
    payload = {"corpus": "school", "title": "勾股定理导入素材", "body": "用方格纸拼图导入勾股定理。", "source": ""}
    payload.update(overrides)
    response = client.post("/api/kb/submissions", json=payload, headers=teacher["headers"])
    assert response.status_code == 200, response.text
    return response.json()


def test_teacher_submits_and_sees_own_pending(client, teacher):
    item = _submit(client, teacher)
    assert item["status"] == "pending"
    mine = client.get("/api/kb/submissions/mine", headers=teacher["headers"]).json()["items"]
    assert [entry["id"] for entry in mine] == [item["id"]]


def test_pending_submission_is_not_searchable(client, teacher):
    _submit(client, teacher, title="未审核资料", body="勾股定理未审核内容甲。")
    found = client.post("/api/kb/retrieve", json={"query": "未审核内容甲"}, headers=teacher["headers"]).json()
    assert all(item["title"] != "未审核资料" for item in found["items"])


def test_teacher_cannot_list_or_approve(client, teacher):
    item = _submit(client, teacher)
    assert client.get("/api/kb/submissions", headers=teacher["headers"]).status_code == 403
    approved = client.post(
        f"/api/kb/submissions/{item['id']}/approve", json={"note": ""}, headers=teacher["headers"]
    )
    assert approved.status_code == 403


def test_admin_approves_and_content_enters_library(client, admin, teacher):
    item = _submit(client, teacher)
    pending = client.get("/api/kb/submissions?status=pending", headers=admin["headers"]).json()["items"]
    assert any(entry["id"] == item["id"] for entry in pending)

    approved = client.post(
        f"/api/kb/submissions/{item['id']}/approve",
        json={"note": "可用"},
        headers=admin["headers"],
    )
    assert approved.status_code == 200, approved.text
    body = approved.json()
    assert body["status"] == "approved"
    assert body["document_id"]

    found = client.post("/api/kb/retrieve", json={"query": "方格纸拼图"}, headers=teacher["headers"]).json()
    assert any(entry["document_id"] == body["document_id"] for entry in found["items"])

    rows = client.get("/api/audit?action=kb.submission_approved", headers=admin["headers"]).json()["items"]
    assert any(row["subject"] == item["id"] for row in rows)


def test_reject_requires_reason_and_keeps_content_out(client, admin, teacher):
    item = _submit(client, teacher, title="待驳回", body="勾股定理驳回测试内容乙。")
    missing = client.post(
        f"/api/kb/submissions/{item['id']}/reject", json={}, headers=admin["headers"]
    )
    assert missing.status_code == 400
    assert missing.json()["error"]["code"] == "missing_reason"

    rejected = client.post(
        f"/api/kb/submissions/{item['id']}/reject",
        json={"note": "与教材版本不一致"},
        headers=admin["headers"],
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"

    pending = client.get("/api/kb/submissions?status=pending", headers=admin["headers"]).json()["items"]
    assert all(entry["id"] != item["id"] for entry in pending)


def test_reviewed_submission_cannot_be_reviewed_again(client, admin, teacher):
    item = _submit(client, teacher)
    client.post(f"/api/kb/submissions/{item['id']}/reject", json={"note": "不行"}, headers=admin["headers"])
    again = client.post(f"/api/kb/submissions/{item['id']}/reject", json={"note": "再试"}, headers=admin["headers"])
    assert again.status_code == 409


def test_submission_requires_teacher_login(client):
    response = client.post("/api/kb/submissions", json={"title": "x", "body": "y"})
    assert response.status_code == 401


def test_other_teacher_cannot_read_submission(client, teacher, make_teacher):
    item = _submit(client, teacher)
    other = make_teacher("submit02", "别的老师")
    response = client.get(f"/api/kb/submissions/{item['id']}", headers=other["headers"])
    assert response.status_code == 403
