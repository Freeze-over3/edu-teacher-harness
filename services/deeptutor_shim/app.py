"""DeepTutor 知识库检索的薄 HTTP 封装。

`deeptutor serve`（1.7.2）只暴露知识库管理接口，没有检索端点；这里直接调用它
自己的 RAGService，提供 `POST /search`，让中心按知识库（归属区）检索。

只做检索，不做回答生成、不装业务逻辑；权限、状态、许可过滤仍在中心。
"""

from __future__ import annotations

import os
from functools import lru_cache

from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(title="deeptutor-kb-search", docs_url=None, redoc_url=None, openapi_url=None)


class SearchIn(BaseModel):
    kb: str = Field(min_length=1, max_length=80)
    query: str = Field(min_length=1, max_length=500)
    top_k: int = Field(default=8, ge=1, le=30)


@lru_cache(maxsize=1)
def _service():
    from deeptutor.services.rag.service import RAGService

    return RAGService()


@app.get("/health")
def health() -> dict:
    return {"ok": True, "service": "deeptutor-kb-search"}


@app.post("/search")
async def search(payload: SearchIn) -> dict:
    result = await _service().search(payload.query, payload.kb, rewrite=False)
    sources = result.get("sources") or []
    return {
        "sources": sources[: payload.top_k],
        "provider": result.get("provider", ""),
        "kb": payload.kb,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("DEEPTUTOR_SHIM_PORT", "8831")))
