"""向量化：把文本块变成可比较的向量。

两种实现，切换只改部署配置：

- :class:`HashingEmbedder`：零依赖、确定性、离线可用。字符 2/3-gram 做特征哈希，
  L2 归一化。它带来的是"字面相近"的排序，不是真正的语义相似——用于没有 embedding
  服务的部署和测试，不能让学校误以为公共库具语义检索能力；控制台会显示当前模式。
- :class:`HttpEmbedder`：调用校内中心的 embedding 服务（NAS 上本地跑模型），
  协议是 ``POST {url} {"texts": [...]} -> {"vectors": [[...]]}``。

embedder 名称与维度写进每个向量块；换 embedder 后旧向量不再参与检索，
必须重建索引（:func:`app.domain.knowledge.service.reindex_all`）。混用两种向量
会算出没有意义的相似度，所以这里不提供自动降级。
"""

from __future__ import annotations

import hashlib
import math
from array import array
from dataclasses import dataclass
from typing import Protocol, Sequence

import httpx


class EmbeddingError(RuntimeError):
    """embedding 服务不可用或返回不合法数据。"""


class Embedder(Protocol):
    name: str
    dim: int

    def embed(self, texts: Sequence[str]) -> list[array]:
        """把一批文本变成 L2 归一化向量，顺序与输入一一对应。"""


@dataclass(frozen=True)
class HashingEmbedder:
    """字符 n-gram 特征哈希：零依赖、确定性。"""

    dim: int = 512
    ngrams: tuple[int, ...] = (2, 3)
    name: str = "hashing-v1"

    def embed(self, texts: Sequence[str]) -> list[array]:
        return [self._one(text) for text in texts]

    def _one(self, text: str) -> array:
        counts: dict[int, float] = {}
        clean = " ".join((text or "").split())
        for n in self.ngrams:
            if len(clean) < n:
                continue
            for start in range(len(clean) - n + 1):
                gram = clean[start : start + n]
                if gram.strip() == "":
                    continue
                digest = hashlib.blake2b(gram.encode("utf-8"), digest_size=8).digest()
                index = int.from_bytes(digest, "little") % self.dim
                counts[index] = counts.get(index, 0.0) + 1.0
        vector = array("f", [0.0]) * self.dim
        for index, count in counts.items():
            vector[index] = 1.0 + math.log(count)
        return _normalize(vector)


@dataclass(frozen=True)
class HttpEmbedder:
    """NAS 上的 embedding 服务。"""

    url: str
    dim: int
    timeout: float = 30.0
    name: str = "http-v1"

    def embed(self, texts: Sequence[str]) -> list[array]:
        if not texts:
            return []
        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(self.url, json={"texts": list(texts)})
                response.raise_for_status()
                payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise EmbeddingError(f"embedding 服务不可用：{type(exc).__name__}") from exc
        vectors = payload.get("vectors")
        if not isinstance(vectors, list) or len(vectors) != len(texts):
            raise EmbeddingError("embedding 服务返回的向量数量与输入不一致")
        result: list[array] = []
        for vector in vectors:
            if not isinstance(vector, list) or len(vector) != self.dim:
                raise EmbeddingError(f"embedding 服务返回的向量维度不是 {self.dim}")
            result.append(_normalize(array("f", [float(value) for value in vector])))
        return result


@dataclass(frozen=True)
class UnavailableEmbedder:
    """配置了外部服务但连接失败时的占位：写入会明确失败，而不是悄悄降级。"""

    reason: str
    dim: int = 0
    name: str = "unavailable"

    def embed(self, texts: Sequence[str]) -> list[array]:
        raise EmbeddingError(self.reason)


def build_embedder(*, url: str, dim: int, timeout: float) -> Embedder:
    if url:
        return HttpEmbedder(url=url, dim=dim, timeout=timeout)
    return HashingEmbedder(dim=dim)


def _normalize(vector: array) -> array:
    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0.0:
        return vector
    for index in range(len(vector)):
        vector[index] = vector[index] / norm
    return vector


def encode(vector: array) -> bytes:
    """float32 小端字节串，直接进 BLOB 列。"""
    copy = array("f", vector)
    if array("I", [1]).tobytes() != bytes([1, 0, 0, 0]):  # 大端机器：统一转小端
        copy.byteswap()
    return copy.tobytes()


def decode(raw: bytes) -> array:
    vector = array("f")
    vector.frombytes(raw)
    if array("I", [1]).tobytes() != bytes([1, 0, 0, 0]):
        vector.byteswap()
    return vector


def cosine(a: array, b: array) -> float:
    """两侧都已归一化，点积即余弦。"""
    total = 0.0
    for left, right in zip(a, b):
        total += left * right
    return total


__all__ = [
    "Embedder",
    "EmbeddingError",
    "HashingEmbedder",
    "HttpEmbedder",
    "UnavailableEmbedder",
    "build_embedder",
    "cosine",
    "decode",
    "encode",
]
