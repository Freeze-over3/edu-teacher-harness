"""MCP 协议层与工具行为。"""

from __future__ import annotations

import json

from edu_mcp.client import CloudError
from edu_mcp.server import PROTOCOL_VERSION, handle, serve
from edu_mcp.tools import TOOLS


class FakeClient:
    def __init__(self, routes: dict | None = None) -> None:
        self.routes = routes or {}
        self.calls: list[tuple] = []

    def get(self, path, params=None):
        self.calls.append(("GET", path, params))
        value = self.routes.get(path)
        if isinstance(value, Exception):
            raise value
        return value if value is not None else {}

    def post(self, path, payload):
        self.calls.append(("POST", path, payload))
        value = self.routes.get(path)
        if isinstance(value, Exception):
            raise value
        return value if value is not None else {}

    def get_bytes(self, path):
        self.calls.append(("GETBYTES", path))
        value = self.routes.get(path)
        if isinstance(value, Exception):
            raise value
        return value if isinstance(value, bytes) else b""


def test_initialize_negotiates_protocol():
    response = handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}}, None)
    assert response["result"]["protocolVersion"] == "2025-03-26"
    assert response["result"]["capabilities"]["tools"] == {"listChanged": False}


def test_unknown_protocol_falls_back():
    response = handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "1999-01-01"}}, None)
    assert response["result"]["protocolVersion"] == PROTOCOL_VERSION


def test_notifications_are_not_answered():
    assert handle({"jsonrpc": "2.0", "method": "notifications/initialized"}, None) is None


def test_tools_list_contains_save_tool():
    response = handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, None)
    names = [tool["name"] for tool in response["result"]["tools"]]
    assert "edu_save_lesson_plan" in names
    assert set(names) == {tool["name"] for tool in TOOLS}


def test_tool_call_returns_text_content():
    client = FakeClient({"/api/auth/me": {"teacher": {"name": "张老师"}, "school": {"name": "示例学校"}}})
    response = handle(
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "edu_whoami", "arguments": {}}},
        client,
    )
    text = response["result"]["content"][0]["text"]
    assert "张老师" in text
    assert response["result"]["isError"] is False


def test_tool_error_is_reported_as_tool_content():
    client = FakeClient({"/api/lesson-plans": CloudError(401, "unauthorized", "未登录或会话已过期")})
    response = handle(
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "edu_list_lesson_plans", "arguments": {}}},
        client,
    )
    assert response["result"]["isError"] is True
    assert "未登录" in response["result"]["content"][0]["text"]


def test_unknown_method_returns_error():
    response = handle({"jsonrpc": "2.0", "id": 5, "method": "resources/list"}, None)
    assert response["error"]["code"] == -32601


def test_capability_filter_hides_and_rejects_tools():
    listed = handle({"jsonrpc": "2.0", "id": 20, "method": "tools/list"}, None, {"edu_whoami"})
    names = [tool["name"] for tool in listed["result"]["tools"]]
    assert names == ["edu_whoami"]

    client = FakeClient({})
    refused = handle(
        {"jsonrpc": "2.0", "id": 21, "method": "tools/call", "params": {"name": "edu_list_classes", "arguments": {}}},
        client,
        {"edu_whoami"},
    )
    assert refused["result"]["isError"] is True
    assert "能力未开放" in refused["result"]["content"][0]["text"]
    assert client.calls == []


def test_knowledge_search_tool_forwards_query():
    client = FakeClient({"/api/knowledge/search": {"items": [{"doc_id": "d1", "title": "教材分析"}]}})
    response = handle(
        {
            "jsonrpc": "2.0",
            "id": 13,
            "method": "tools/call",
            "params": {"name": "edu_search_knowledge", "arguments": {"query": "平均分"}},
        },
        client,
    )
    assert response["result"]["isError"] is False
    method, path, params = client.calls[-1]
    assert (method, path) == ("GET", "/api/knowledge/search")
    assert params == {"q": "平均分", "limit": 8}


def test_save_lesson_plan_passes_document_through():
    client = FakeClient({"/api/lesson-plans": {"asset": {"id": "a1"}}})
    document = {"meta": {"grade": "三年级"}, "blocks": []}
    handle(
        {
            "jsonrpc": "2.0",
            "id": 6,
            "method": "tools/call",
            "params": {"name": "edu_save_lesson_plan", "arguments": {"document": document}},
        },
        client,
    )
    method, path, payload = client.calls[-1]
    assert (method, path) == ("POST", "/api/lesson-plans")
    assert payload["document"] == document


def test_confirm_tool_requires_string_checks():
    client = FakeClient({})
    response = handle(
        {
            "jsonrpc": "2.0",
            "id": 7,
            "method": "tools/call",
            "params": {"name": "edu_confirm_lesson_plan", "arguments": {"asset_id": "a1", "manual_checks": [1]}},
        },
        client,
    )
    assert response["result"]["isError"] is True

    ok = FakeClient({"/api/lesson-plans/a1/confirm": {"target": {"state": "confirmed"}}})
    handle(
        {
            "jsonrpc": "2.0",
            "id": 8,
            "method": "tools/call",
            "params": {
                "name": "edu_confirm_lesson_plan",
                "arguments": {"asset_id": "a1", "manual_checks": ["objective_match"]},
            },
        },
        ok,
    )
    method, path, payload = ok.calls[-1]
    assert (method, path) == ("POST", "/api/lesson-plans/a1/confirm")
    assert payload["checks"]["manual"] == ["objective_match"]


def test_org_and_todo_tools_hit_expected_routes():
    client = FakeClient({"/api/org/classes": {"items": []}, "/api/workflow/todos": {"items": []}})
    handle({"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "edu_list_classes", "arguments": {}}}, client)
    handle({"jsonrpc": "2.0", "id": 10, "method": "tools/call", "params": {"name": "edu_list_todos", "arguments": {}}}, client)
    paths = [call[1] for call in client.calls]
    assert "/api/org/classes" in paths
    assert "/api/workflow/todos" in paths


def test_class_edu_tools_send_only_allowed_fields():
    client = FakeClient({"/api/class-edu/students": {"id": "s1"}})
    handle(
        {
            "jsonrpc": "2.0",
            "id": 11,
            "method": "tools/call",
            "params": {
                "name": "edu_add_student",
                "arguments": {"class_id": "c1", "name": "李小满", "seat_no": "3"},
            },
        },
        client,
    )
    method, path, payload = client.calls[-1]
    assert (method, path) == ("POST", "/api/class-edu/students")
    assert set(payload) == {"class_id", "name", "student_no", "seat_no"}

    card = FakeClient({"/api/class-edu/students/s1/cards": {"id": "k1", "state": "watching"}})
    handle(
        {
            "jsonrpc": "2.0",
            "id": 12,
            "method": "tools/call",
            "params": {
                "name": "edu_create_followup_card",
                "arguments": {"student_id": "s1", "observe": "上课走神", "evidence": "低头 10 分钟", "next_step": "课后聊一次"},
            },
        },
        card,
    )
    method, path, payload = card.calls[-1]
    assert (method, path) == ("POST", "/api/class-edu/students/s1/cards")
    assert payload["evidence"] == "低头 10 分钟"


def test_serve_handles_stream_of_messages(tmp_path):
    client = FakeClient({"/api/auth/me": {"teacher": {"name": "李老师"}}})
    lines = [
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
        json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
        json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "edu_whoami", "arguments": {}}}),
    ]
    stdin = _Lines(lines)
    stdout = _Sink()
    assert serve(stdin, stdout, client) == 0
    responses = [json.loads(line) for line in stdout.lines]
    assert len(responses) == 2
    assert responses[1]["id"] == 2


class _Lines:
    def __init__(self, lines):
        self._lines = list(lines)

    def __iter__(self):
        return iter(self._lines)


class _Sink:
    def __init__(self):
        self.lines = []

    def write(self, text):
        self.lines.append(text)

    def flush(self):
        pass
