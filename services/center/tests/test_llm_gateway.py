"""学校模型网关：令牌校验、上游转发、流式透传。"""

from __future__ import annotations

import dataclasses

import httpx

from app.core.config import Settings


class _BodyStream(httpx.AsyncByteStream):
    """模拟真实网络流：未被读取过的字节流，才能走 aiter_raw。"""

    def __init__(self, payload: bytes) -> None:
        self._payload = payload

    async def __aiter__(self):
        yield self._payload


def _streaming(status: int, payload: bytes, content_type: str = "application/json") -> httpx.Response:
    return httpx.Response(
        status,
        headers={"content-type": content_type},
        stream=_BodyStream(payload),
    )


def _configured(client, *, base_url: str = "http://upstream.invalid/anthropic", key: str = "school-key"):
    client.app.state.settings = dataclasses.replace(
        client.app.state.settings, llm_base_url=base_url, llm_api_key=key
    )


def _mock(client, handler):
    transport = httpx.MockTransport(handler)
    client.app.state.llm_client_factory = lambda: httpx.AsyncClient(transport=transport)


def test_requires_teacher_token(client):
    response = client.post("/api/llm/v1/messages", json={"model": "x"})
    assert response.status_code == 401


def test_rejects_unknown_token(client):
    response = client.post(
        "/api/llm/v1/messages", json={"model": "x"}, headers={"x-api-key": "not-a-real-token"}
    )
    assert response.status_code == 401


def test_unconfigured_school_returns_503(client, teacher):
    response = client.post(
        "/api/llm/v1/messages", json={"model": "x"}, headers={"x-api-key": teacher["token"]}
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "llm_not_configured"


def test_forwards_with_school_key_and_streams(client, teacher):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["key"] = request.headers.get("x-api-key")
        seen["body"] = request.read().decode("utf-8")
        seen["version"] = request.headers.get("anthropic-version")
        return _streaming(200, b'event: message_start\ndata: {"type":"message_start"}\n\n', "text/event-stream")

    _configured(client)
    _mock(client, handler)

    response = client.post(
        "/api/llm/v1/messages",
        json={"model": "deepseek-flash", "messages": []},
        headers={"x-api-key": teacher["token"], "anthropic-version": "2023-06-01"},
    )
    assert response.status_code == 200
    assert "message_start" in response.text
    assert seen["url"] == "http://upstream.invalid/anthropic/v1/messages"
    assert seen["key"] == "school-key"  # 学校密钥被注入，教师令牌没有透传给上游
    assert seen["version"] == "2023-06-01"
    assert "deepseek-flash" in seen["body"]


def test_upstream_status_is_passed_through(client, teacher):
    _configured(client)
    _mock(client, lambda request: _streaming(429, b'{"error":"rate limited"}'))
    response = client.post(
        "/api/llm/v1/messages", json={"model": "x"}, headers={"x-api-key": teacher["token"]}
    )
    assert response.status_code == 429


def test_upstream_network_failure_is_502(client, teacher):
    _configured(client)

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom", request=request)

    _mock(client, handler)
    response = client.post(
        "/api/llm/v1/messages", json={"model": "x"}, headers={"x-api-key": teacher["token"]}
    )
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "llm_upstream_unreachable"


def test_files_path_also_forwards(client, teacher):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        return _streaming(200, b'{"id":"file_1"}')

    _configured(client)
    _mock(client, handler)
    response = client.post(
        "/api/llm/v1/files", json={"file": "x"}, headers={"x-api-key": teacher["token"]}
    )
    assert response.status_code == 200
    assert seen["url"].endswith("/v1/files")


def test_gzip_upstream_is_decoded(client, teacher):
    import gzip

    events = b'event: message_start\ndata: {"type":"message_start"}\n\nevent: message_stop\ndata: {"type":"message_stop"}\n\n'

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream", "content-encoding": "gzip"},
            stream=_BodyStream(gzip.compress(events)),
        )

    _configured(client)
    _mock(client, handler)
    response = client.post(
        "/api/llm/v1/messages", json={"model": "x"}, headers={"x-api-key": teacher["token"]}
    )
    assert response.status_code == 200
    assert b"message_stop" in response.content
    assert "gzip" not in response.headers.get("content-encoding", "")


def test_settings_helper_keeps_other_fields():
    settings = Settings(llm_base_url="", llm_api_key="")
    updated = dataclasses.replace(settings, llm_base_url="http://x")
    assert updated.llm_base_url == "http://x"
    assert updated.cookie_name == settings.cookie_name
