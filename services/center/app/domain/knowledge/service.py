"""公共库与校本库：入库、分块、向量化、混合检索。

检索是"向量 + 关键词"融合排序（RRF），不是单纯向量：

- 中文短查询（"勾股定理 导入"）靠关键词就能命中，向量反而不稳；
- 向量补的是同义改写（"直角三角形三边关系"）；
- 两路各自排名后融合，任一路漏掉的靠另一路补上。

检索结果带 `chunk_id`、`corpus` 与 `permission`：教师端要把"公共库/校本库/个人库"
的权限标签做最严格合成，再决定内容能不能进模型、能不能出云（ADR-0013 不变式 5）。
"""

from __future__ import annotations

import hashlib
import threading
import uuid
from array import array
from typing import Iterable

from app.api.deps import Principal
from app.core.clock import now_iso
from app.core.config import Settings
from app.core.db import Database
from app.core.errors import BadRequest, Conflict, NotFound
from app.domain import audit
from app.domain.knowledge import chunking, grants, indexer
from app.domain.knowledge.embedding import Embedder, EmbeddingError, cosine, decode, encode

MAX_BODY_CHARS = 400_000
CORPORA = ("public", "school", "controlled")
ZONES = ("public", "school", "class", "controlled")
ZONE_CORPUS = {"public": "public", "school": "school", "class": "controlled", "controlled": "controlled"}
ACCESS_LEVELS = ("public", "school", "private", "controlled")
STATUSES = ("staging", "active", "archived")
EVIDENCE_ROLES = ("constraint", "reference", "adaptation")
MODULE_ZONES = {
    "lesson": ("public", "school", "class"),
    "homework": ("public", "school", "class"),
    "class-edu": ("school", "class", "controlled"),
    "meeting": ("school", "controlled"),
}
PERMISSIONS = ("public", "school", "controlled", "restricted")
LICENSE_SCOPES = ("open", "school", "textbook")
RRF_K = 60
VECTOR_WEIGHT = 1.0
KEYWORD_WEIGHT = 1.0
VECTOR_CANDIDATES = 50

def _default_access(corpus: str) -> str:
    return {"public": "public", "school": "school"}.get(corpus, "controlled")


_CACHE_LOCK = threading.Lock()
_VECTORS: dict[str, array] = {}


def create_document(
    db: Database,
    embedder: Embedder,
    principal: Principal,
    *,
    corpus: str,
    title: str,
    body: str,
    source: str = "",
    permission: str = "",
    license: str = "",
    access_level: str = "",
    status: str = "active",
    content_type: str = "material",
    scene: str = "",
    owner_teacher_id: str = "",
    review_status: str = "approved",
    effective_from: str = "",
    effective_to: str = "",
    expires_at: str = "",
) -> dict:
    clean_title = (title or "").strip()
    clean_body = (body or "").strip()
    if corpus not in ZONES:
        raise BadRequest("归属区只能是 public/school/class/controlled", code="bad_corpus")
    stored_corpus = ZONE_CORPUS[corpus]
    if permission and permission not in PERMISSIONS:
        raise BadRequest("权限标签不合法", code="bad_permission")
    clean_access = (access_level or "").strip() or _default_access(corpus)
    if clean_access not in ACCESS_LEVELS:
        raise BadRequest("访问级别只能是 public/school/private/controlled", code="bad_access")
    if status not in STATUSES:
        raise BadRequest("状态只能是 staging/active/archived", code="bad_status")
    clean_license = (license or "").strip() or ("open" if corpus == "public" else "school")
    if clean_license not in LICENSE_SCOPES:
        raise BadRequest("许可范围只能是 open/school/textbook", code="bad_license")
    if not clean_title:
        raise BadRequest("缺少资料标题", code="missing_title")
    if not clean_body:
        raise BadRequest("资料内容为空", code="empty_body")
    if len(clean_body) > MAX_BODY_CHARS:
        raise BadRequest(f"资料过大（上限 {MAX_BODY_CHARS} 字）", code="too_large")

    doc_id = uuid.uuid4().hex
    stamp = now_iso()
    checksum = hashlib.sha256(clean_body.encode("utf-8")).hexdigest()
    db.execute(
        """INSERT INTO kb_documents
               (id, corpus, zone, title, source, permission, body, checksum, created_at, updated_at, license,
                access_level, status, content_type, scene, owner_teacher_id, review_status,
                effective_from, effective_to, expires_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            doc_id,
            stored_corpus,
            corpus,
            clean_title,
            (source or "").strip(),
            permission or grants.CORPUS_PERMISSION[corpus],
            clean_body,
            checksum,
            stamp,
            stamp,
            clean_license,
            clean_access,
            status,
            content_type or "material",
            scene or "",
            owner_teacher_id or "",
            review_status or "approved",
            effective_from or "",
            effective_to or "",
            expires_at or "",
        ),
    )
    try:
        indexed = index_document(db, embedder, doc_id)
    except EmbeddingError:
        db.execute("DELETE FROM kb_documents WHERE id = ?", (doc_id,))
        raise
    audit.record(
        db,
        school_id=principal.school_id,
        teacher_id=principal.teacher_id,
        action="kb.document_created",
        subject=doc_id,
        detail={"corpus": corpus, "chunks": indexed, "chars": len(clean_body), "access": clean_access, "status": status},
    )
    return get_document(db, doc_id, with_body=False)


def update_document(
    db: Database,
    embedder: Embedder,
    principal: Principal,
    doc_id: str,
    *,
    title: str | None = None,
    body: str | None = None,
    corpus: str | None = None,
    permission: str | None = None,
    source: str | None = None,
) -> dict:
    row = _require_document(db, doc_id)
    if corpus is not None and corpus not in CORPORA:
        raise BadRequest("语料只能是 public 或 school", code="bad_corpus")
    if permission is not None and permission not in PERMISSIONS:
        raise BadRequest("权限标签不合法", code="bad_permission")

    fields: list[str] = []
    params: list[object] = []
    if title is not None and title.strip() and title.strip() != str(row["title"]):
        fields.append("title = ?")
        params.append(title.strip())
    if corpus is not None and corpus != str(row["corpus"]):
        fields.append("corpus = ?")
        params.append(corpus)
    if permission is not None and permission != str(row["permission"]):
        fields.append("permission = ?")
        params.append(permission)
    if source is not None and source.strip() != str(row["source"]):
        fields.append("source = ?")
        params.append(source.strip())
    if body is not None:
        clean = body.strip()
        if not clean:
            raise BadRequest("资料内容为空", code="empty_body")
        if len(clean) > MAX_BODY_CHARS:
            raise BadRequest(f"资料过大（上限 {MAX_BODY_CHARS} 字）", code="too_large")
        if clean != str(row["body"]):
            fields.append("body = ?")
            params.append(clean)
            fields.append("checksum = ?")
            params.append(hashlib.sha256(clean.encode("utf-8")).hexdigest())

    if fields:
        changed = [field.split(" = ?")[0] for field in fields]
        fields.append("updated_at = ?")
        params.extend([now_iso(), doc_id])
        db.execute(f"UPDATE kb_documents SET {', '.join(fields)} WHERE id = ?", params)
        # 标题也参与向量输入，任何字段变化都重建该文档的块，保证索引与正文一致。
        index_document(db, embedder, doc_id)
        audit.record(
            db,
            school_id=principal.school_id,
            teacher_id=principal.teacher_id,
            action="kb.document_updated",
            subject=doc_id,
            detail={"fields": changed},
        )
    return get_document(db, doc_id, with_body=False)


def delete_document(db: Database, principal: Principal, doc_id: str) -> dict:
    _require_document(db, doc_id)
    db.execute("UPDATE kb_documents SET deleted_at = ?, updated_at = ? WHERE id = ?", (now_iso(), now_iso(), doc_id))
    _drop_chunks(db, doc_id)
    audit.record(
        db,
        school_id=principal.school_id,
        teacher_id=principal.teacher_id,
        action="kb.document_deleted",
        subject=doc_id,
    )
    return {"id": doc_id, "deleted": True}


def get_document(db: Database, doc_id: str, *, with_body: bool) -> dict:
    row = _require_document(db, doc_id)
    view = {
        "id": str(row["id"]),
        "corpus": str(row["corpus"]),
        "zone": str(row["zone"] or row["corpus"]),
        "access_level": str(row["access_level"]),
        "status": str(row["status"]),
        "content_type": str(row["content_type"]),
        "scene": str(row["scene"]),
        "review_status": str(row["review_status"]),
        "effective_from": str(row["effective_from"]),
        "effective_to": str(row["effective_to"]),
        "expires_at": str(row["expires_at"]),
        "title": str(row["title"]),
        "source": str(row["source"]),
        "permission": str(row["permission"]),
        "license": str(row["license"]),
        "cloud_allowed": str(row["license"]) != "textbook",
        "chars": len(str(row["body"])),
        "indexed_at": row["indexed_at"],
        "created_at": str(row["created_at"]),
        "updated_at": str(row["updated_at"]),
    }
    if with_body:
        view["body"] = str(row["body"])
    return view


def read_document(db: Database, principal: Principal, doc_id: str) -> dict:
    """教师只读正文：仅限可见、已转正、非 restricted 的资料。"""
    row = _require_document(db, doc_id)
    if str(row["status"]) != "active":
        raise NotFound("资料")
    if str(row["permission"]) == "restricted":
        raise NotFound("资料")
    allowed = _allowed_documents(db, principal)
    if allowed is not None and doc_id not in allowed:
        raise NotFound("资料")
    audit.record(
        db,
        school_id=principal.school_id,
        teacher_id=principal.teacher_id,
        action="kb.document_read",
        subject=doc_id,
        detail={"corpus": str(row["corpus"])},
    )
    return {
        "id": str(row["id"]),
        "title": str(row["title"]),
        "source": str(row["source"]),
        "zone": str(row["zone"] or row["corpus"]),
        "license": str(row["license"]),
        "updated_at": str(row["updated_at"]),
        "body": str(row["body"]),
        "readonly": True,
    }


def promote_document(db: Database, principal: Principal, doc_id: str) -> dict:
    """暂存转正：staging → active；写审核人并留审计。"""
    row = _require_document(db, doc_id)
    if str(row["status"]) != "staging":
        raise Conflict("只有暂存资料可以转正", code="not_staging")
    db.execute(
        """UPDATE kb_documents
              SET status = 'active', review_status = 'approved', reviewed_by = ?, updated_at = ?
            WHERE id = ?""",
        (principal.teacher_id, now_iso(), doc_id),
    )
    audit.record(
        db,
        school_id=principal.school_id,
        teacher_id=principal.teacher_id,
        action="kb.document_promoted",
        subject=doc_id,
        detail={"corpus": str(row["corpus"]), "zone": str(row["zone"] or row["corpus"])},
    )
    return get_document(db, doc_id, with_body=False)


def list_documents(
    db: Database, *, corpus: str | None = None, limit: int = 100, principal: Principal | None = None
) -> list[dict]:
    sql = """SELECT id, corpus, title, source, permission, license, access_level, status, content_type, scene, review_status, effective_from, effective_to, expires_at, length(body) AS chars,
                    indexed_at, created_at, updated_at
               FROM kb_documents WHERE deleted_at IS NULL"""
    params: list[object] = []
    if corpus:
        sql += " AND corpus = ?"
        params.append(corpus)
    sql += " ORDER BY updated_at DESC LIMIT ?"
    params.append(max(1, min(limit, 500)))
    rows = db.query(sql, params)
    if principal is not None and not principal.is_admin:
        allowed = _allowed_documents(db, principal) or set()
        rows = [row for row in rows if str(row["id"]) in allowed]
    return [
        {
            "id": str(row["id"]),
            "corpus": str(row["corpus"]),
            "zone": str(row["corpus"]),
            "access_level": str(row["access_level"]),
            "status": str(row["status"]),
            "content_type": str(row["content_type"]),
            "scene": str(row["scene"]),
            "review_status": str(row["review_status"]),
            "title": str(row["title"]),
            "source": str(row["source"]),
            "permission": str(row["permission"]),
            "license": str(row["license"]),
            "cloud_allowed": str(row["license"]) != "textbook",
            "chars": int(row["chars"]),
            "indexed_at": row["indexed_at"],
            "created_at": str(row["created_at"]),
            "updated_at": str(row["updated_at"]),
        }
        for row in rows
    ]


def stats(db: Database) -> dict:
    rows = db.query(
        """SELECT corpus, COUNT(*) AS documents, SUM(length(body)) AS chars
             FROM kb_documents WHERE deleted_at IS NULL GROUP BY corpus"""
    )
    chunks = int(db.scalar("SELECT COUNT(*) FROM kb_chunks") or 0)
    embedders = [
        {"embedder": str(row["embedder"]), "dim": int(row["dim"]), "chunks": int(row["chunks"])}
        for row in db.query(
            "SELECT embedder, dim, COUNT(*) AS chunks FROM kb_chunks GROUP BY embedder, dim"
        )
    ]
    return {
        "corpora": {str(row["corpus"]): {"documents": int(row["documents"]), "chars": int(row["chars"] or 0)} for row in rows},
        "chunks": chunks,
        "embedders": embedders,
    }


def index_document(db: Database, embedder: Embedder, doc_id: str) -> int:
    row = _require_document(db, doc_id)
    body = str(row["body"])
    title = str(row["title"])
    pieces = chunking.split(body)
    if not pieces:
        _drop_chunks(db, doc_id)
        db.execute("UPDATE kb_documents SET indexed_at = ? WHERE id = ?", (now_iso(), doc_id))
        return 0
    texts = [_embed_input(title, piece.heading, piece.text) for piece in pieces]
    try:
        vectors = embedder.embed(texts)
    except EmbeddingError:
        raise
    _drop_chunks(db, doc_id)
    stamp = now_iso()
    with db.transaction() as conn:
        for piece, vector in zip(pieces, vectors):
            chunk_id = uuid.uuid4().hex
            conn.execute(
                """INSERT INTO kb_chunks
                       (id, document_id, ordinal, heading, text, embedding, dim, embedder, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    chunk_id,
                    doc_id,
                    piece.ordinal,
                    piece.heading,
                    piece.text,
                    encode(vector),
                    len(vector),
                    embedder.name,
                    stamp,
                ),
            )
            conn.execute(
                """INSERT INTO kb_chunks_fts (chunk_id, document_id, heading, text)
                   VALUES (?, ?, ?, ?)""",
                (chunk_id, doc_id, piece.heading, piece.text),
            )
        conn.execute("UPDATE kb_documents SET indexed_at = ? WHERE id = ?", (stamp, doc_id))
    return len(pieces)


def reindex_all(db: Database, embedder: Embedder) -> dict:
    docs = db.query("SELECT id FROM kb_documents WHERE deleted_at IS NULL")
    total = 0
    failed: list[dict] = []
    for row in docs:
        try:
            total += index_document(db, embedder, str(row["id"]))
        except EmbeddingError as exc:
            failed.append({"document_id": str(row["id"]), "error": str(exc)})
    return {"documents": len(docs), "chunks": total, "failed": failed}


def retrieve(
    db: Database,
    settings: Settings,
    embedder: Embedder,
    principal: Principal,
    query: str,
    *,
    corpora: Iterable[str] | None = None,
    limit: int | None = None,
    purpose: str = "",
    module: str = "",
) -> dict:
    clean = (query or "").strip()
    if not clean:
        return {"items": [], "embedder": embedder.name, "hits": 0}
    selected = tuple(c for c in (corpora or ZONES) if c in ZONES)
    if module in MODULE_ZONES:
        selected = tuple(c for c in selected if c in MODULE_ZONES[module])
    if not selected:
        raise BadRequest("没有可检索的语料", code="no_corpus")
    top = max(1, min(limit or settings.retrieve_top_k, 30))

    vector_rank = _vector_ranking(db, embedder, clean, selected, principal)
    keyword_rank = _keyword_ranking(db, clean, selected)
    # 先多取一些再按权限过滤：受控库资料被挡掉时，返回条数不该跟着变少。
    fused = _fuse(vector_rank, keyword_rank, top * 3, settings.retrieve_min_score)
    items = [_item(db, chunk_id, scores) for chunk_id, scores in fused]
    allowed = _allowed_documents(db, principal)
    if allowed is not None:
        # 权限标签是检索的硬边界：受控资料未授权时不进教师结果，也不进后续的出云判断。
        items = [item for item in items if item["document_id"] in allowed]
    if indexer.enabled(settings):
        # 未完成索引（或改过还没重推）的文档不返回，避免搜到旧正文。
        indexed = {
            str(row["id"])
            for row in db.query(
                "SELECT id FROM kb_documents WHERE external_ref != '' AND indexed_checksum = checksum"
            )
        }
        items = [item for item in items if item["document_id"] in indexed]
    today = now_iso()[:10]
    items = [
        item
        for item in items
        if item.get("status") == "active"
        and item.get("zone") in selected
        and (not item.get("expires_at") or item["expires_at"] >= today)
        and (not item.get("effective_from") or item["effective_from"] <= today)
        and (not item.get("effective_to") or item["effective_to"] >= today)
    ]
    if purpose != "browse":
        # 教材正文、班级/学生资料、受控资料强制本地：不进入任何云端 prompt。
        items = [item for item in items if item.get("cloud_allowed")]
    items = items[:top]
    audit.record(
        db,
        school_id=principal.school_id,
        teacher_id=principal.teacher_id,
        action="kb.retrieve",
        subject="",
        detail={
            "query_chars": len(clean),
            "corpora": list(selected),
            "hits": len(items),
            "chunk_ids": [item["chunk_id"] for item in items],
        },
    )
    return {"items": items, "embedder": embedder.name, "hits": len(items)}


def _vector_ranking(
    db: Database, embedder: Embedder, query: str, corpora: tuple[str, ...], principal: Principal
) -> list[tuple[str, float]]:
    candidates = _candidates(db, embedder, corpora, principal)
    query_vector = embedder.embed([query])[0]
    scored = [(chunk_id, cosine(query_vector, vector)) for chunk_id, vector in candidates]
    # 零相似度与噪声（短查询撞哈希桶）不该进融合排序，否则每篇资料都会被排进来。
    scored = [pair for pair in scored if pair[1] > 0]
    scored.sort(key=lambda pair: pair[1], reverse=True)
    return scored[:VECTOR_CANDIDATES]


def _keyword_ranking(db: Database, query: str, corpora: tuple[str, ...]) -> list[tuple[str, float]]:
    placeholders = ", ".join("?" for _ in corpora)
    sql = f"""SELECT c.id AS chunk_id, bm25(kb_chunks_fts) AS score
                FROM kb_chunks_fts
                JOIN kb_documents d ON d.id = kb_chunks_fts.document_id
                JOIN kb_chunks c ON c.id = kb_chunks_fts.chunk_id
               WHERE kb_chunks_fts MATCH ? AND d.deleted_at IS NULL AND d.corpus IN ({placeholders})
               ORDER BY score LIMIT 50"""
    try:
        rows = db.query(sql, ('"' + query.replace('"', '""') + '"', *corpora))
    except Exception:  # trigram 对特殊字符敏感；退回 LIKE 由调用方按"无关键词命中"处理
        return []
    return [(str(row["chunk_id"]), -float(row["score"])) for row in rows]


def _fuse(
    vector_rank: list[tuple[str, float]],
    keyword_rank: list[tuple[str, float]],
    limit: int,
    min_score: float,
) -> list[tuple[str, dict]]:
    scores: dict[str, dict] = {}
    for rank, (chunk_id, value) in enumerate(vector_rank):
        if min_score and value < min_score:
            continue
        entry = scores.setdefault(chunk_id, {"vector": 0.0, "keyword": 0.0, "score": 0.0})
        entry["vector"] = value
        entry["score"] += VECTOR_WEIGHT / (RRF_K + rank + 1)
    for rank, (chunk_id, value) in enumerate(keyword_rank):
        entry = scores.setdefault(chunk_id, {"vector": 0.0, "keyword": 0.0, "score": 0.0})
        entry["keyword"] = value
        entry["score"] += KEYWORD_WEIGHT / (RRF_K + rank + 1)
    ranked = sorted(scores.items(), key=lambda pair: pair[1]["score"], reverse=True)
    return ranked[:limit]


def _allowed_documents(db: Database, principal: Principal) -> set[str] | None:
    """教师可见的文档集合；管理员返回 ``None`` 表示不限制。"""
    if principal.is_admin:
        return None
    granted = grants.granted_document_ids(db, principal.teacher_id)
    rows = db.query("SELECT id, corpus, permission FROM kb_documents WHERE deleted_at IS NULL")
    allowed: set[str] = set()
    for row in rows:
        if str(row["permission"]) == "restricted":
            continue
        if str(row["corpus"]) == "controlled" and str(row["id"]) not in granted:
            continue
        allowed.add(str(row["id"]))
    return allowed


def _item(db: Database, chunk_id: str, scores: dict) -> dict:
    row = db.query_one(
        """SELECT c.id, c.document_id, c.heading, c.text, d.title, d.corpus, d.zone, d.permission, d.license,
                  d.access_level, d.status, d.content_type, d.scene, d.owner_teacher_id,
                  d.review_status, d.effective_from, d.effective_to, d.expires_at
             FROM kb_chunks c JOIN kb_documents d ON d.id = c.document_id
            WHERE c.id = ?""",
        (chunk_id,),
    )
    text = str(row["text"])
    heading = str(row["heading"])
    excerpt = (heading + " · " if heading else "") + text[:240] + ("…" if len(text) > 240 else "")
    corpus = str(row["corpus"])
    zone = str(row["zone"] or corpus)
    access = str(row["access_level"])
    content_type = str(row["content_type"])
    role = "constraint" if content_type in ("standard", "policy") else (
        "adaptation" if zone == "class" or content_type == "learning" else "reference"
    )
    return {
        "chunk_id": str(row["id"]),
        "document_id": str(row["document_id"]),
        "title": str(row["title"]),
        "corpus": corpus,
        "zone": zone,
        "permission": str(row["permission"]),
        "access_level": access,
        "status": str(row["status"]),
        "content_type": content_type,
        "scene": str(row["scene"]),
        "owner_teacher_id": str(row["owner_teacher_id"]),
        "review_status": str(row["review_status"]),
        "license": str(row["license"]),
        "cloud_allowed": str(row["license"]) != "textbook" and zone not in ("class", "controlled"),
        "evidence_role": role,
        "effective_from": str(row["effective_from"]),
        "effective_to": str(row["effective_to"]),
        "expires_at": str(row["expires_at"]),
        "heading": heading,
        "excerpt": excerpt,
        "score": round(float(scores["score"]), 6),
        "vector_score": round(float(scores["vector"]), 6),
        "keyword_score": round(float(scores["keyword"]), 6),
    }


def _candidates(
    db: Database, embedder: Embedder, corpora: tuple[str, ...], principal: Principal
) -> list[tuple[str, array]]:
    placeholders = ", ".join("?" for _ in corpora)
    permission_clause = "" if principal.is_admin else " AND d.permission != 'restricted'"
    rows = db.query(
        f"""SELECT c.id, c.embedding FROM kb_chunks c
              JOIN kb_documents d ON d.id = c.document_id
             WHERE d.deleted_at IS NULL AND d.corpus IN ({placeholders})
               AND c.embedder = ? AND c.dim = ? AND c.embedding IS NOT NULL{permission_clause}""",
        (*corpora, embedder.name, embedder.dim),
    )
    result: list[tuple[str, array]] = []
    with _CACHE_LOCK:
        for row in rows:
            chunk_id = str(row["id"])
            vector = _VECTORS.get(chunk_id)
            if vector is None:
                vector = decode(bytes(row["embedding"]))
                _VECTORS[chunk_id] = vector
            result.append((chunk_id, vector))
    return result


def _embed_input(title: str, heading: str, text: str) -> str:
    parts = [part for part in (title, heading, text) if part]
    return "\n".join(parts)


def _require_document(db: Database, doc_id: str):
    row = db.query_one("SELECT * FROM kb_documents WHERE id = ? AND deleted_at IS NULL", (doc_id,))
    if row is None:
        raise NotFound("资料")
    return row


def _drop_chunks(db: Database, doc_id: str) -> None:
    chunk_ids = [str(row["id"]) for row in db.query("SELECT id FROM kb_chunks WHERE document_id = ?", (doc_id,))]
    with _CACHE_LOCK:
        for chunk_id in chunk_ids:
            _VECTORS.pop(chunk_id, None)
    db.execute("DELETE FROM kb_chunks_fts WHERE document_id = ?", (doc_id,))
    db.execute("DELETE FROM kb_chunks WHERE document_id = ?", (doc_id,))


__all__ = [
    "CORPORA",
    "read_document",
    "promote_document",
    "PERMISSIONS",
    "create_document",
    "delete_document",
    "get_document",
    "index_document",
    "list_documents",
    "reindex_all",
    "retrieve",
    "stats",
    "update_document",
]
