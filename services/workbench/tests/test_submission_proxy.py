"""投稿代理：教师端只打本机服务，由本机持令牌转给中心。"""

from __future__ import annotations

import pytest

from app.api.deps import CenterResult


class _FakeCenter:
    def __init__(self) -> None:
        self.calls = []

    def post(self, path, token, *, json=None):
        self.calls.append(("post", path, json))
        return CenterResult(True, {"id": "s1", "status": "pending"}, "")

    def get(self, path, token, *, params=None):
        self.calls.append(("get", path, None))
        return CenterResult(True, {"items": [{"id": "s1", "title": "投稿", "status": "pending"}]}, "")


def test_submit_is_forwarded_without_exposing_center(client):
    fake = _FakeCenter()
    client.app.state.center = fake
    response = client.post("/api/kb/submit", json={"corpus": "school", "title": "投稿", "body": "内容"})
    assert response.status_code == 200
    assert response.json()["status"] == "pending"
    method, path, payload = fake.calls[0]
    assert (method, path) == ("post", "/api/kb/submissions")
    assert payload["title"] == "投稿"


def test_mine_is_forwarded(client):
    fake = _FakeCenter()
    client.app.state.center = fake
    body = client.get("/api/kb/submissions/mine").json()
    assert body["items"][0]["title"] == "投稿"


def test_center_failure_is_reported(client):
    class _Down:
        def post(self, path, token, *, json=None):
            return CenterResult(False, None, "校内中心不可达")

        def get(self, path, token, *, params=None):
            return CenterResult(False, None, "校内中心不可达")

    client.app.state.center = _Down()
    response = client.post("/api/kb/submit", json={"corpus": "school", "title": "投稿", "body": "内容"})
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "center_unavailable"
