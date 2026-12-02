"""校内 embedding 服务：中心用它把公共库与校本库向量化。

为什么单独一个进程：模型加载吃内存、推理吃 CPU，放在中心进程里会让登录、检索、
模型网关一起变慢；单独进程还能按需重启、单独限制并发。

协议（中心 `HttpEmbedder` 的实现对着它）：

```
POST /embed   {"texts": ["…", "…"]}      -> {"vectors": [[…], …], "dim": 512, "model": "hashing-v1"}
GET  /health                             -> {"ok": true, "model": "…", "dim": 512, "mode": "hashing|model"}
```

启动即失败的情形：配置了 `EDU_EMBEDDING_MODEL` 但缺少 `sentence-transformers`。
不允许"悄悄退回哈希"——那会让学校以为自己在用语义检索。
"""

from __future__ import annotations

import logging
import os

from fastapi import FastAPI
from pydantic import BaseModel, Field

from app import __version__
from app.embedder import Embedder, build_embedder

logger = logging.getLogger(__name__)

MAX_TEXTS = 64
MAX_CHARS = 8000


class EmbedIn(BaseModel):
    texts: list[str] = Field(min_length=1, max_length=MAX_TEXTS)

class OpenAIEmbedIn(BaseModel):
    input: str | list[str]
    model: str = ""


def create_app(embedder: Embedder | None = None) -> FastAPI:
    resolved = embedder or build_embedder(
        model=os.environ.get("EDU_EMBEDDING_MODEL", "").strip(),
        dim=int(os.environ.get("EDU_EMBEDDING_DIM", "512")),
    )
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s %(message)s")
    app = FastAPI(
        title="教师工作台 · embedding 服务",
        version=__version__,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )
    app.state.embedder = resolved

    @app.get("/api/health")
    def health() -> dict:
        return {
            "ok": True,
            "app": "教师工作台 embedding 服务",
            "version": __version__,
            "model": resolved.name,
            "dim": resolved.dim,
            "mode": "hashing" if resolved.name.startswith("hashing") else "model",
        }

    @app.post("/embed")
    def embed(payload: EmbedIn) -> dict:
        texts = [" ".join(text.split())[:MAX_CHARS] for text in payload.texts]
        vectors = resolved.embed(texts)
        return {"vectors": vectors, "dim": resolved.dim, "model": resolved.name}

    @app.post("/v1/embeddings")
    def openai_embeddings(payload: OpenAIEmbedIn) -> dict:
        """OpenAI 兼容入口：DeepTutor 等外部组件按这个协议接入。"""
        texts = [payload.input] if isinstance(payload.input, str) else list(payload.input)
        if not texts or len(texts) > MAX_TEXTS:
            raise ValueError(f"input 数量必须在 1..{MAX_TEXTS}")
        cleaned = [" ".join(text.split())[:MAX_CHARS] for text in texts]
        vectors = resolved.embed(cleaned)
        return {
            "object": "list",
            "data": [
                {"object": "embedding", "index": index, "embedding": vector}
                for index, vector in enumerate(vectors)
            ],
            "model": resolved.name,
            "usage": {"prompt_tokens": 0, "total_tokens": 0},
        }

    @app.get("/v1/models")
    def openai_models() -> dict:
        return {"object": "list", "data": [{"id": resolved.name, "object": "model", "owned_by": "edu"}]}

    logger.info("embedding 服务就绪：%s（%d 维）", resolved.name, resolved.dim)
    return app


app = create_app()

__all__ = ["create_app"]
