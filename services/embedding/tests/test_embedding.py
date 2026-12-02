"""embedding 服务的协议与确定性。"""

from __future__ import annotations

import math

from fastapi.testclient import TestClient

from app.embedder import HashingEmbedder
from app.main import create_app


def client(embedder=None) -> TestClient:
    return TestClient(create_app(embedder))


def test_health_reports_hashing_mode():
    body = client().get("/api/health").json()
    assert body["ok"] is True
    assert body["mode"] == "hashing"
    assert body["dim"] == 512
    assert body["model"] == "hashing-v1"


def test_embed_returns_normalized_vectors():
    response = client().post("/embed", json={"texts": ["勾股定理的导入", "完全平方公式"]})
    assert response.status_code == 200
    body = response.json()
    assert body["dim"] == 512
    assert len(body["vectors"]) == 2
    for vector in body["vectors"]:
        assert len(vector) == 512
        norm = math.sqrt(sum(value * value for value in vector))
        assert abs(norm - 1.0) < 1e-4


def test_embedding_is_deterministic():
    first = client().post("/embed", json={"texts": ["二次函数"]}).json()["vectors"][0]
    second = client().post("/embed", json={"texts": ["二次函数"]}).json()["vectors"][0]
    assert first == second


def test_dimension_follows_embedder():
    body = client(HashingEmbedder(dim=64)).get("/api/health").json()
    assert body["dim"] == 64


def test_empty_batch_is_rejected():
    assert client().post("/embed", json={"texts": []}).status_code == 422


def test_too_many_texts_is_rejected():
    response = client().post("/embed", json={"texts": ["x"] * 65})
    assert response.status_code == 422


def test_long_text_is_truncated_not_rejected():
    response = client().post("/embed", json={"texts": ["勾股" * 10_000]})
    assert response.status_code == 200
    assert len(response.json()["vectors"]) == 1
