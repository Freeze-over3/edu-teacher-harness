"""临时授权：模型申请、教师批准、服务端发短期 grant。"""

from __future__ import annotations


def _controlled(client, admin, title="受控卷"):
    response = client.post(
        "/api/kb/documents",
        json={"corpus": "controlled", "title": title, "body": "受控内容：期末模拟卷一。"},
        headers=admin["headers"],
    )
    assert response.status_code == 200, response.text
    return response.json()["id"]


def _class_zone(client, admin, title="班级学情"):
    response = client.post(
        "/api/kb/documents",
        json={"corpus": "class", "title": title, "body": "班级学情内容。"},
        headers=admin["headers"],
    )
    assert response.status_code == 200, response.text
    return response.json()["id"]


def _hits(client, teacher, query="期末模拟卷"):
    response = client.post("/api/kb/retrieve", json={"query": query, "limit": 10, "purpose": "browse"}, headers=teacher["headers"])
    assert response.status_code == 200, response.text
    return {item["document_id"] for item in response.json()["items"]}


def test_controlled_request_requires_admin_approval(client, admin, teacher):
    doc = _controlled(client, admin)
    assert doc not in _hits(client, teacher)

    created = client.post(
        "/api/kb/access-requests",
        json={"document_ids": [doc], "reason": "备课时需要参考这份卷子", "ttl_hours": 8},
        headers=teacher["headers"],
    )
    assert created.status_code == 200, created.text
    request = created.json()
    assert request["status"] == "pending"
    assert doc not in _hits(client, teacher)

    # 受控库不能自批：教师审批自己的申请会被拒绝，内容保持隐藏。
    denied = client.post(f"/api/kb/access-requests/{request['id']}/approve", headers=teacher["headers"])
    assert denied.status_code == 403, denied.text
    assert denied.json()["error"]["code"] == "admin_approval_required"
    assert doc not in _hits(client, teacher)

    # 管理员审批后才签发 grant，教师才能检索到。
    approved = client.post(f"/api/kb/access-requests/{request['id']}/approve", headers=admin["headers"])
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "approved"
    assert doc in _hits(client, teacher)


def test_class_zone_request_can_be_self_approved(client, admin, teacher):
    """班级资料归教师本人，保留"教师一键批准"的便捷，不要求管理员。"""
    doc = _class_zone(client, admin)
    created = client.post(
        "/api/kb/access-requests",
        json={"document_ids": [doc], "reason": "讲评本班学情需要这份资料", "ttl_hours": 8},
        headers=teacher["headers"],
    )
    assert created.status_code == 200, created.text
    request = created.json()
    approved = client.post(f"/api/kb/access-requests/{request['id']}/approve", headers=teacher["headers"])
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "approved"


def test_reject_requires_note_and_keeps_content_hidden(client, admin, teacher):
    doc = _controlled(client, admin, "受控卷二")
    created = client.post(
        "/api/kb/access-requests",
        json={"document_ids": [doc], "reason": "讲评需要这份卷子"},
        headers=teacher["headers"],
    ).json()
    blank = client.post(f"/api/kb/access-requests/{created['id']}/reject", json={"note": ""}, headers=teacher["headers"])
    assert blank.status_code == 422
    rejected = client.post(
        f"/api/kb/access-requests/{created['id']}/reject", json={"note": "不必打开"}, headers=teacher["headers"]
    )
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["status"] == "rejected"
    assert doc not in _hits(client, teacher)


def test_public_documents_need_no_request(client, admin, teacher):
    response = client.post(
        "/api/kb/documents",
        json={"corpus": "public", "title": "公开课标", "body": "公开内容"},
        headers=admin["headers"],
    )
    doc = response.json()["id"]
    asked = client.post(
        "/api/kb/access-requests",
        json={"document_ids": [doc], "reason": "想申请公开资料"},
        headers=teacher["headers"],
    )
    assert asked.status_code == 400
    assert asked.json()["error"]["code"] == "not_restricted"
