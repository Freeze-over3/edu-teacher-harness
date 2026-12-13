"""学校模型故障时只允许用符合条件的本地题目补缺。"""
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.core.errors import AppError
from app.domain.teaching import homework_design_skill as skill


@pytest.fixture
def generate(tmp_path, monkeypatch):
    (tmp_path / "SKILL.md").write_text("按指定题型出题。", encoding="utf8")
    bank = tmp_path / "bank.json"
    row = dict(id="c1", grade=7, subject="数学", type="选择题", topic="绝对值",
               stem="|-8|等于多少？A.8 B.-8", answer="A", explanation="到原点的距离是8。",
               difficulty="基础", source="测试题库")
    bank.write_text(json.dumps([row]), encoding="utf8")
    monkeypatch.setattr(skill, "ROOT", tmp_path)
    monkeypatch.setattr(skill, "BANK", bank)
    skill._resources.cache_clear()

    def run(error, question_type, **flags):
        payload = dict(title="绝对值练习", scope="绝对值", subject="数学", difficulty="easy",
                       count=1, question_type=question_type, **flags)
        return skill.design(SimpleNamespace(center_url="https://school.invalid"), "qa", "七年级",
                            payload, Mock(side_effect=error), set())
    return run


@pytest.mark.parametrize("status,code", [(502, "model_failed"), (502, "model_unreachable"),
                                         (504, "generation_timeout")])
def test_no_matching_fallback_preserves_model_error(generate, status, code):
    error = AppError(status, code, "学校模型请求失败，请稍后重试。")
    with pytest.raises(AppError) as caught:
        generate(error, "fill")
    assert caught.value is error


def test_matching_fallback_still_discloses_model_failure(generate):
    error = AppError(502, "model_failed", "学校模型服务返回 502，请稍后重试。")
    result = generate(error, "choice")
    assert result["source"] == "bank"
    assert [q["type"] for q in result["questions"]] == ["选择题"]
    assert error.message in result["warning"] and "补入 1 题" in result["warning"]


def test_ai_only_does_not_substitute_matching_local_question(generate):
    error = AppError(502, "model_unreachable", "学校模型服务未响应。")
    with pytest.raises(AppError) as caught:
        generate(error, "choice", ai_only=True)
    assert caught.value is error
    with pytest.raises(AppError) as caught:
        generate([[], [], []], "choice", ai_only=True)
    assert caught.value.code=="invalid_generation" and "校验" in caught.value.message


@pytest.mark.parametrize("proxy", [None,"http://proxy.invalid"])
def test_third_connection_restores_default_transport(monkeypatch, proxy):
    import httpx
    from app.domain.teaching import homework_generation as generation
    monkeypatch.setattr(generation, "os", SimpleNamespace(name="nt",getenv=lambda key:proxy))
    routes = []
    def send(url, **kwargs):
        routes.append(kwargs.get("trust_env", True))
        request = httpx.Request("POST", url)
        if len(routes)==1:
            return httpx.Response(502, request=request)
        if len(routes)==2:
            raise httpx.ConnectTimeout("connect")
        return httpx.Response(200, request=request, json={"content":[{"type":"text","text":"[]"}]})
    monkeypatch.setattr(httpx, "post", send)
    generation._model_json(SimpleNamespace(center_url="http://school.invalid"), "qa", {"stream":False})
    assert routes==[True, bool(proxy), True]


def test_auth_failure_bypasses_matching_fallback(generate):
    error = AppError(401, "unauthorized", "教师登录已过期。")
    with pytest.raises(AppError) as caught:
        generate(error, "choice")
    assert caught.value is error


@pytest.mark.parametrize("failure", ["connect", "empty502", "empty502_connect", "read", "auth", "json502"])
def test_generation_transient_failure(monkeypatch, failure):
    import httpx
    from app.domain.teaching import homework_generation as generation
    calls = []

    def send(url, **kwargs):
        calls.append(kwargs)
        request = httpx.Request("POST", url)
        if len(calls) == 1:
            if failure == "connect":
                raise httpx.ConnectTimeout("connect")
            if failure == "read":
                raise httpx.ReadTimeout("read")
            return httpx.Response(401 if failure == "auth" else 502, request=request,
                                  content=b'{"error":"failed"}' if failure == "json502" else b"")
        if failure=="empty502_connect" and len(calls)==2:
            raise httpx.ConnectTimeout("connect")
        return httpx.Response(200, request=request, json={"content":[{"type":"text","text":"[]"}]})

    monkeypatch.setattr(httpx, "post", send)
    args = (SimpleNamespace(center_url="http://school.invalid"), "qa", {"stream":False})
    if failure in ("connect", "empty502", "empty502_connect"):
        assert generation._model_json(*args) == []
        assert len(calls) == (3 if failure=="empty502_connect" else 2)
        assert calls[-1]["timeout"].read <= calls[0]["timeout"].read
        assert calls[1]["json"] == calls[0]["json"]
    else:
        with pytest.raises(AppError):
            generation._model_json(*args)
        assert len(calls) == 1


def test_truncated_batch_retries_smaller_and_preserves_order(generate):
    calls = []

    def model(settings, token, body, **kwargs):
        spec = json.loads(body["messages"][0]["content"])
        calls.append(spec["题号"])
        if len(calls) == 1:
            raise AppError(502, "generation_truncated", "截断")
        return [dict(type="填空题", stem=f"|−{n}|=____", answer=str(n), explanation="到原点的距离。",
                     estimated_minutes=1, difficulty="easy", knowledge_point="绝对值") for n in spec["题号"]]

    payload = dict(title="绝对值练习", scope="绝对值", subject="数学", difficulty="easy",
                   count=6, question_type="fill")
    result = skill.design(SimpleNamespace(center_url="http://school.invalid"), "qa", "七年级", payload, model, set())
    assert calls == [[1,2,3,4,5,6], [1,2,3], [4,5,6]]
    assert [q["answer"] for q in result["questions"]] == list("123456")


@pytest.mark.parametrize("failure",["reset","eof","connect"])
def test_stale_school_connection_and_bad_proxy_use_fresh_connection(monkeypatch, failure):
    import httpx
    from app.domain.teaching import homework_generation as generation
    calls=[]
    def pooled(method, url, **kwargs):
        calls.append("pooled")
        raise {"reset":httpx.ReadError,"eof":httpx.RemoteProtocolError,
               "connect":httpx.ConnectTimeout}[failure]("closed")
    def send(url,**kwargs):
        request=httpx.Request("POST",url)
        if kwargs.get("trust_env",True):
            calls.append("proxy")
            return httpx.Response(502,request=request)
        calls.append("fresh")
        assert 6 < kwargs["timeout"].connect <= 12
        return httpx.Response(200,request=request,json={"content":[{"type":"text","text":"[]"}]})
    monkeypatch.setattr(generation,"prefer_school_direct",lambda url:True)
    monkeypatch.setattr(generation,"school_direct",pooled)
    monkeypatch.setattr(httpx,"post",send)
    assert generation._model_json(SimpleNamespace(center_url="http://school.invalid"),"qa",{})==[]
    assert calls==["pooled","proxy","fresh"]
