"""外部 RAG 后端：结果映射、失败语义、默认走内置。"""

from __future__ import annotations

from types import SimpleNamespace

import httpx
import pytest

from app.core.config import Settings
from app.core.errors import AppError
from app.domain.knowledge.backend import BuiltinBackend, HttpBackend, build_backend
from app.domain.knowledge.embedding import HashingEmbedder


def _principal() -> SimpleNamespace:
    return SimpleNamespace(teacher_id="t-1", is_admin=False)


def _backend(handler) -> HttpBackend:
    transport = httpx.MockTransport(handler)
    return HttpBackend("http://rag.invalid/retrieve", "rag-token", client_factory=lambda: httpx.Client(transport=transport))


def test_http_backend_maps_external_items():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer rag-token"
        return httpx.Response(
            200,
            json={
                "embedder": "st:bge",
                "items": [
                    {
                        "chunk_id": "c1",
                        "document_id": "d1",
                        "title": "校本资料",
                        "text": "勾股定理的导入方式",
                        "corpus": "school",
                        "permission": "school",
                        "score": 0.42,
                    }
                ],
            },
        )

    result = _backend(handler).retrieve(db=None, principal=_principal(), query="勾股", corpora=None, limit=3)
    assert result["hits"] == 1
    assert result["embedder"] == "st:bge"
    item = result["items"][0]
    assert item["chunk_id"] == "c1"
    assert item["excerpt"] == "勾股定理的导入方式"
    assert item["permission"] == "school"


def test_http_backend_unreachable_is_502():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom", request=request)

    with pytest.raises(AppError) as error:
        _backend(handler).retrieve(db=None, principal=_principal(), query="勾股", corpora=None, limit=3)
    assert error.value.status == 502
    assert error.value.code == "knowledge_backend_unreachable"


def test_http_backend_rejects_non_json():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="not json")

    with pytest.raises(AppError):
        _backend(handler).retrieve(db=None, principal=_principal(), query="勾股", corpora=None, limit=3)


def test_default_backend_is_builtin():
    backend = build_backend(Settings(), HashingEmbedder())
    assert isinstance(backend, BuiltinBackend)
    assert backend.name == "builtin"


def test_configured_backend_is_http():
    settings = Settings(knowledge_url="http://rag.invalid/retrieve", knowledge_token="t")
    backend = build_backend(settings, HashingEmbedder())
    assert isinstance(backend, HttpBackend)
    assert backend.name == "http"
