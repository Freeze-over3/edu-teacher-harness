"""embedding 实现：默认哈希，可选句向量模型。

哈希模式不是"语义检索"，它只是让没有模型的部署也能跑通全链路；生产要接
`EDU_EMBEDDING_MODEL`（如 `BAAI/bge-small-zh-v1.5`）并在中心重建索引。

两种模式的输出必须同为 L2 归一化向量：中心的检索只做点积。
"""

from __future__ import annotations

import hashlib
import math
from array import array
from dataclasses import dataclass
from typing import Protocol, Sequence


class Embedder(Protocol):
    name: str
    dim: int

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """把一批文本变成 L2 归一化向量。"""


@dataclass(frozen=True)
class HashingEmbedder:
    """字符 2/3-gram 特征哈希：零依赖、确定性。"""

    dim: int = 512
    ngrams: tuple[int, ...] = (2, 3)
    name: str = "hashing-v1"

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [_normalized(self._one(text)) for text in texts]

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
        return vector


class ModelEmbedder:
    """sentence-transformers 句向量；模型在进程内加载一次。"""

    def __init__(self, model: str) -> None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:  # 配置了模型却没装依赖：启动即失败，不悄悄降级
            raise RuntimeError(
                "配置了 EDU_EMBEDDING_MODEL，但缺少 sentence-transformers；"
                "请执行 pip install -e \".[model]\""
            ) from exc
        self._model = SentenceTransformer(model)
        self.dim = int(self._model.get_sentence_embedding_dimension())
        self.name = f"st:{model}"

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        vectors = self._model.encode(list(texts), normalize_embeddings=True)
        return [[float(value) for value in vector] for vector in vectors]


class FastEmbedEmbedder:
    """fastembed（ONNX）句向量：不依赖 torch，适合校内小机器。"""

    def __init__(self, model: str) -> None:
        try:
            from fastembed import TextEmbedding
        except ImportError as exc:
            raise RuntimeError(
                "配置了 EDU_EMBEDDING_MODEL，但缺少 fastembed；请 pip install fastembed"
            ) from exc
        self._model = TextEmbedding(model_name=model)
        probe = next(iter(self._model.embed(["维度探测"])))
        self.dim = int(len(list(probe)))
        self.name = f"fastembed:{model}"

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        vectors = list(self._model.embed(list(texts), batch_size=16))
        result: list[list[float]] = []
        for vector in vectors:
            values = [float(value) for value in vector]
            norm = math.sqrt(sum(value * value for value in values)) or 1.0
            result.append([value / norm for value in values])
        return result


def _normalized(vector: array) -> list[float]:
    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0.0:
        return [float(value) for value in vector]
    return [float(value) / norm for value in vector]


def build_embedder(model: str, dim: int) -> Embedder:
    if model:
        try:
            return FastEmbedEmbedder(model)
        except RuntimeError:
            return ModelEmbedder(model)
    return HashingEmbedder(dim=dim)


__all__ = ["Embedder", "FastEmbedEmbedder", "HashingEmbedder", "ModelEmbedder", "build_embedder"]
