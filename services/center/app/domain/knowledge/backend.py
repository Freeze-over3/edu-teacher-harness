"""知识检索后端：内置实现，或交给外部 RAG（DeepTutor 式部署）。

为什么留这个接缝：DeepTutor 1.7 的发布包是 CLI/Agent 形态，没有稳定的对外检索
HTTP 接口；学校若已经跑了自己的 RAG（DeepTutor、LightRAG、WeKnora 等），
不应该为了接它重写检索逻辑。这里只约定一个很薄的结果契约：

```
POST <EDU_KNOWLEDGE_URL>
  {"query": "...", "top_k": 8, "corpora": ["public","school","controlled"],
   "teacher_id": "...", "is_admin": false}
-> {"items": [{"chunk_id": "...", "document_id": "...", "title": "...",
               "excerpt": "...", "corpus": "school", "permission": "school",
               "score": 0.12}]}
```

外部实现必须自己完成"受控库授权"的过滤——它拿得到 `teacher_id` 与 `is_admin`。
返回的 `permission` 进教师端的跨库合成，`controlled` 一律按不出云处理。
"""

from __future__ import annotations

from typing import Callable, Protocol

import httpx

from app.api.deps import Principal
from app.core.config import Settings
from app.core.db import Database
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app.core.errors import AppError
from app.domain.knowledge import service
from app.domain.knowledge.embedding import Embedder


class KnowledgeBackend(Protocol):
    name: str

    def retrieve(
        self,
        *,
        db: Database,
        principal: Principal,
        query: str,
        corpora: list[str] | None,
        limit: int | None,
        purpose: str = "",
    ) -> dict:
        """返回 ``{"items": [...], "embedder": "...", "hits": n}``。"""


class BuiltinBackend:
    """中心自带的向量 + 关键词混合检索。"""

    name = "builtin"

    def __init__(self, settings: Settings, embedder: Embedder) -> None:
        self.settings = settings
        self.embedder = embedder

    def retrieve(self, *, db, principal, query, corpora, limit, purpose: str = "", module: str = "") -> dict:
        return service.retrieve(
            db,
            self.settings,
            self.embedder,
            principal,
            query,
            corpora=corpora,
            limit=limit,
            purpose=purpose,
            module=module,
        )


class HttpBackend:
    """把检索交给外部 RAG；外部不可用时明确报错，不静默回退。"""

    name = "http"

    def __init__(
        self,
        url: str,
        token: str = "",
        *,
        timeout: float = 20.0,
        client_factory: Callable[[], httpx.Client] | None = None,
    ) -> None:
        self.url = url
        self.token = token
        self.timeout = timeout
        self._client_factory = client_factory or (lambda: httpx.Client(timeout=timeout))

    def retrieve(self, *, db, principal, query, corpora, limit, purpose: str = "", module: str = "") -> dict:
        payload = {
            "query": query,
            "top_k": int(limit or 8),
            "corpora": list(corpora or []),
            "teacher_id": principal.teacher_id,
            "is_admin": principal.is_admin,
            "purpose": purpose,
        }
        headers = {"content-type": "application/json"}
        if self.token:
            headers["authorization"] = f"Bearer {self.token}"
        try:
            with self._client_factory() as client:
                response = client.post(self.url, json=payload, headers=headers)
                response.raise_for_status()
                body = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise AppError(502, "knowledge_backend_unreachable", f"知识库服务不可用：{type(exc).__name__}") from exc

        items = [self._item(raw) for raw in body.get("items", []) if isinstance(raw, dict)]
        return {
            "items": items,
            "embedder": str(body.get("embedder", "external")),
            "hits": len(items),
        }

    @staticmethod
    def _item(raw: dict) -> dict:
        corpus = str(raw.get("corpus", "school"))
        return {
            "chunk_id": str(raw.get("chunk_id", "")),
            "document_id": str(raw.get("document_id", "")),
            "title": str(raw.get("title", "")),
            "corpus": corpus,
            "permission": str(raw.get("permission", "school")),
            "heading": str(raw.get("heading", "")),
            "excerpt": str(raw.get("excerpt", raw.get("text", "")))[:400],
            "score": float(raw.get("score", 0.0) or 0.0),
            "vector_score": float(raw.get("vector_score", 0.0) or 0.0),
            "keyword_score": float(raw.get("keyword_score", 0.0) or 0.0),
        }


class DeepTutorBackend:
    """用 DeepTutor 的 KB 检索：一区一库，中心负责权限与状态过滤。"""

    name = "deeptutor"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _search(self, kb: str, query: str) -> dict:
        if self.settings.deeptutor_api_url:
            # HTTP 封装优先：进程内已加载索引，省掉每次 CLI 冷启动。
            url = self.settings.deeptutor_api_url.rstrip("/") + "/search"
            try:
                with httpx.Client(timeout=120) as client:
                    response = client.post(url, json={"kb": kb, "query": query, "top_k": 30})
                    response.raise_for_status()
                    payload = response.json()
            except (httpx.HTTPError, ValueError) as exc:
                raise AppError(502, "knowledge_backend_unreachable", f"DeepTutor 检索服务不可用：{type(exc).__name__}") from exc
            return {"sources": payload.get("sources", [])}
        env = dict(os.environ)
        env.setdefault("DEEPSEEK_API_KEY", self.settings.llm_api_key)
        env.setdefault("EMBED_KEY", "dummy")
        command = [self.settings.deeptutor_cmd, "kb", "search", kb, query, "--format", "json"]
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=120,
            env=env,
            cwd=self.settings.deeptutor_home or None,
        )
        if completed.returncode != 0:
            raise AppError(502, "knowledge_backend_unreachable", (completed.stderr or "DeepTutor 检索失败").strip()[-300:])
        raw = completed.stdout
        start = raw.find("{")
        if start < 0:
            return {"sources": []}
        try:
            return json.loads(raw[start:])
        except ValueError as exc:
            raise AppError(502, "knowledge_backend_bad_response", "DeepTutor 返回了非 JSON 结果") from exc

    def retrieve(self, *, db, principal, query, corpora, limit, purpose: str = "", module: str = "") -> dict:
        from app.domain.knowledge import service

        selected = tuple(c for c in (corpora or service.ZONES) if c in service.ZONES)
        if module in service.MODULE_ZONES:
            selected = tuple(c for c in selected if c in service.MODULE_ZONES[module])
        if not selected:
            raise AppError(400, "no_corpus", "没有可检索的归属区")
        # 只查真正有正式资料的区：空库/仅暂存的区不必付索引加载成本。
        available = {
            str(row["zone"] or row["corpus"])
            for row in db.query(
                "SELECT DISTINCT zone, corpus FROM kb_documents WHERE deleted_at IS NULL AND status = 'active'"
            )
        }
        selected = tuple(zone for zone in selected if zone in available)
        if not selected:
            return {"items": [], "embedder": "deeptutor", "hits": 0}
        allowed = service._allowed_documents(db, principal)
        today = service.now_iso()[:10]
        top = max(1, min(limit or self.settings.retrieve_top_k, 30))
        items: dict[str, dict] = {}

        def search_zone(zone: str) -> dict:
            return self._search(f"{(self.settings.deeptutor_kb_prefix or 'edu')}-{zone}", query)

        # 每个 KB 是独立索引，分区并行，避免串行加载把一次检索拖到十几秒。
        with ThreadPoolExecutor(max_workers=len(selected) or 1) as pool:
            payloads = list(pool.map(search_zone, selected))
        for zone, payload in zip(selected, payloads):
            for source in payload.get("sources", []) or []:
                path = str(source.get("source") or "")
                doc_id = Path(path).stem if path else ""
                if not doc_id:
                    continue
                row = db.query_one("SELECT * FROM kb_documents WHERE id = ? AND deleted_at IS NULL", (doc_id,))
                if row is None:
                    continue
                if str(row["status"]) != "active":
                    continue
                if str(row["expires_at"] or "") and str(row["expires_at"]) < today:
                    continue
                if allowed is not None and doc_id not in allowed:
                    continue
                access = str(row["access_level"])
                real_zone = str(row["zone"] or row["corpus"])
                if real_zone not in selected:
                    continue
                license_scope = str(row["license"])
                cloud_allowed = license_scope != "textbook" and real_zone not in ("class", "controlled")
                if purpose != "browse" and not cloud_allowed:
                    continue
                content_type = str(row["content_type"])
                role = "constraint" if content_type in ("standard", "policy") else (
                    "adaptation" if real_zone == "class" or content_type == "learning" else "reference"
                )
                chunk_id = str(source.get("chunk_id") or "")
                items[chunk_id] = {
                    "chunk_id": chunk_id,
                    "document_id": doc_id,
                    "title": str(row["title"]),
                    "corpus": real_zone,
                    "zone": real_zone,
                    "access_level": access,
                    "permission": str(row["permission"]),
                    "license": license_scope,
                    "cloud_allowed": cloud_allowed,
                    "evidence_role": role,
                    "content_type": content_type,
                    "status": str(row["status"]),
                    "heading": "",
                    "excerpt": str(source.get("content") or "")[:400],
                    "score": float(source.get("score") or 0.0),
                    "vector_score": 0.0,
                    "keyword_score": 0.0,
                }
        ordered = sorted(items.values(), key=lambda item: item["score"], reverse=True)[:top]
        return {"items": ordered, "embedder": "deeptutor", "hits": len(ordered)}


def build_backend(settings: Settings, embedder: Embedder) -> KnowledgeBackend:
    if settings.knowledge_url:
        return HttpBackend(settings.knowledge_url, settings.knowledge_token, timeout=settings.knowledge_timeout)
    if getattr(settings, "kb_engine", "") == "deeptutor" and settings.deeptutor_cmd:
        return DeepTutorBackend(settings)
    return BuiltinBackend(settings, embedder)


__all__ = ["BuiltinBackend", "DeepTutorBackend", "HttpBackend", "KnowledgeBackend", "build_backend"]
