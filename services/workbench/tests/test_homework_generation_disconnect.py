"""向 FastAPI 发送真实 ASGI 断开事件，学校模型只用内存替身。"""
import asyncio
import json
from threading import Barrier, Event
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from app.core.errors import AppError, app_error_handler
from app.domain.teaching import homework_design_skill as skill
from app.domain.teaching import homework_processing_routes as routes


@pytest.fixture
def app(monkeypatch, tmp_path):
    api = FastAPI()
    api.add_exception_handler(AppError, app_error_handler)
    api.include_router(routes.router, prefix="/api")
    api.dependency_overrides[routes.get_settings] = lambda: SimpleNamespace(center_url="https://school.invalid")
    api.dependency_overrides[routes.get_db] = lambda: None
    monkeypatch.setattr(routes, "_teacher_model_context", lambda data, *_: (data["class_id"], "七年级"))
    (tmp_path / "SKILL.md").write_text("按题型出题。", encoding="utf8")
    bank = tmp_path / "bank.json"
    row = dict(id="f1", grade=7, subject="数学", type="填空题", topic="绝对值",
               stem="|-8|=____。", answer="8", explanation="到原点的距离。", difficulty="基础", source="测试题库")
    bank.write_text(json.dumps([row]), encoding="utf8")
    monkeypatch.setattr(skill, "ROOT", tmp_path)
    monkeypatch.setattr(skill, "BANK", bank)
    skill._resources.cache_clear()
    return api


async def preview(app, disconnected, teacher, use_skill):
    payload = dict(class_id=teacher, title="绝对值练习", scope="绝对值", subject="数学", difficulty="mixed",
                   count=8, question_type="fill", homework_skill=use_skill)
    scope = dict(type="http", method="POST", path="/api/homework/generate-questions", query_string=b"",
                 headers=[(b"content-type", b"application/json")])
    body = json.dumps(payload).encode()
    messages = []

    async def receive():
        nonlocal body
        if body:
            chunk, body = body, b""
            return {"type":"http.request", "body":chunk}
        if disconnected.is_set():
            return {"type":"http.disconnect"}
        await asyncio.Event().wait()

    async def send(message):
        messages.append(message)

    await app(scope, receive, send)
    return messages[0]["status"], json.loads(messages[1]["body"])


def reply(url, count, start=0, truncated=False):
    rows = [dict(type="填空题", stem=f"|-{i}|=____。", answer=str(i), kind="objective", difficulty="easy",
                 knowledge_point="绝对值", estimated_minutes=1, explanation="到原点的距离。")
            for i in range(start+1, start+count+1)]
    return httpx.Response(200, request=httpx.Request("POST", url), json={
        "stop_reason":"max_tokens" if truncated else "end_turn",
        "content":[{"type":"text", "text":json.dumps(rows)}]})


@pytest.mark.parametrize("use_skill", [False, True])
@pytest.mark.parametrize("phase", ["before", "batch", "truncated", "empty502", "connect", "read", "short"])
def test_disconnect_stops_generation(app, monkeypatch, use_skill, phase):
    disconnected = Event()
    if phase == "before":
        disconnected.set()
    calls = []

    def post(url, **kwargs):
        calls.append(url)
        disconnected.set()
        if phase == "empty502":
            return httpx.Response(502, request=httpx.Request("POST", url))
        if phase == "connect":
            raise httpx.ConnectTimeout("connect")
        if phase == "read":
            raise httpx.ReadTimeout("read")
        return reply(url, 0 if phase == "short" else 6, truncated=phase == "truncated")

    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.setattr(skill, "_bank_row", lambda q: pytest.fail("断开后仍尝试用题库补题"))
    status, data = asyncio.run(preview(app, disconnected, "a", use_skill))
    assert (status, data.get("error", {}).get("code")) == (499, "generation_cancelled")
    assert len(calls) == (0 if phase == "before" else 1)


def test_concurrent_teacher_is_not_cancelled(app, monkeypatch):
    stopped = Event()
    both_started = Barrier(2, timeout=5)
    calls = {"a":0, "b":0}

    def post(url, headers, **kwargs):
        teacher = headers["x-api-key"]
        calls[teacher] += 1
        if calls[teacher] == 1:
            both_started.wait()
            stopped.set()
            return reply(url, 6)
        return reply(url, 2, start=6)

    async def run():
        return await asyncio.gather(preview(app, stopped, "a", True), preview(app, Event(), "b", True))

    monkeypatch.setattr(httpx, "post", post)
    a, b = asyncio.run(run())
    assert a[0] == 499 and b[0] == 200 and len(b[1]["questions"]) == 8
    assert calls == {"a":1, "b":2}
