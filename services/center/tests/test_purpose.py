"""许可维度：生成用途必须过滤 no_cloud 素材；教材类可申请临时授权阅读。"""

from __future__ import annotations


def _textbook(client, admin, title: str, body: str) -> str:
    created = client.post(
        "/api/kb/documents",
        json={"corpus": "public", "title": title, "body": body, "license": "textbook"},
        headers=admin["headers"],
    )
    assert created.status_code == 200, created.text
    return created.json()["id"]


def test_generation_blocks_textbook_and_empty_purpose(client, admin, teacher):
    _textbook(client, admin, "许可测试教材页", "这一页是教材正文，不允许进入云端生成上下文。")
    for purpose in ("", "generation"):
        found = client.post(
            "/api/kb/retrieve",
            json={"query": "许可测试教材页", "limit": 10, "purpose": purpose},
            headers=teacher["headers"],
        ).json()
        assert found["items"] == [], f"purpose={purpose!r} 不应返回教材正文"

    browsing = client.post(
        "/api/kb/retrieve",
        json={"query": "许可测试教材页", "limit": 10, "purpose": "browse"},
        headers=teacher["headers"],
    ).json()
    assert browsing["items"], "浏览用途应能看到教材页"


def test_textbook_can_request_temporary_read_access(client, admin, teacher):
    doc_id = _textbook(client, admin, "待申请教材页", "学校本地导入的教材页面。")
    requested = client.post(
        "/api/kb/access-requests",
        json={"document_ids": [doc_id], "reason": "备课时需要核对教材页码", "ttl_hours": 2},
        headers=teacher["headers"],
    )
    assert requested.status_code == 200, requested.text
    request_id = requested.json()["id"]
    approved = client.post(f"/api/kb/access-requests/{request_id}/approve", headers=teacher["headers"])
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "approved"
