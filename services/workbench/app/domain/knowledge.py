"""个人知识库（本机）与"公共库语义 + 私有库关键词"的合并检索。

分工（ADR-0013 D3）：

- 个人资料留在本机，用 FTS5 trigram 关键词检索，永不出本机；
- 公共库与校本库由校内中心做向量 + 关键词混合检索；
- 两边结果合并后做权限合成：回答里含哪一档最严格的内容，就按那一档对待。

合并检索在中心不可用时明确降级为"只搜个人资料"，并在响应里带 ``center`` 状态，
界面据此显示"公共库暂不可用"，而不是假装搜过了。
"""

from __future__ import annotations

import re
import uuid
from pathlib import Path

from app.core.clock import now_iso
from app.core.db import Database
from app.core.errors import BadRequest, NotFound
from app.domain import audit, documents
from app.domain.center import Center

MAX_BODY_CHARS = 200_000
PERMISSIONS = ("public", "school", "private", "restricted", "controlled")
_RESTRICTIVENESS = {name: index for index, name in enumerate(PERMISSIONS)}


def most_restrictive(labels: list[str]) -> str:
    """权限合成唯一入口：返回最严格的一档，未知标签按最严格处理。"""
    strictest = "public"
    for label in labels:
        if label not in _RESTRICTIVENESS:
            return "controlled"
        if _RESTRICTIVENESS[label] > _RESTRICTIVENESS[strictest]:
            strictest = label
    return strictest


def outbound_class(labels: list[str]) -> str:
    """判断这批内容能不能出云：restricted/controlled 一律不出。"""
    composed = most_restrictive(labels)
    return "controlled" if composed in ("restricted", "controlled") else "private"


def list_docs(db: Database, *, limit: int = 100) -> list[dict]:
    rows = db.query(
        """SELECT id, title, length(body) AS chars, created_at, updated_at FROM knowledge_docs
            WHERE deleted_at IS NULL ORDER BY updated_at DESC LIMIT ?""",
        (max(1, min(limit, 500)),),
    )
    return [dict(row) for row in rows]


def personal_dir(workspace_root: Path, documents_dir: Path | None = None) -> Path:
    """Fixed local directory for the teacher's personal library.

    ``documents_dir`` is the structured, source-independent document root. The
    workspace fallback remains for old callers/tests and migration.
    """
    if documents_dir is not None:
        return documents.personal_library(documents_dir)
    path = workspace_root / "资源中心" / "个人库"
    path.mkdir(parents=True, exist_ok=True)
    return path


def migrate_personal_library(db: Database, workspace_root: Path, documents_dir: Path) -> int:
    """Copy old workspace personal files into the structured document root."""
    import shutil
    old = workspace_root / "资源中心" / "个人库"
    new = personal_dir(workspace_root, documents_dir)
    if not old.is_dir() or old.resolve() == new.resolve():
        return 0
    copied = 0
    for source in old.iterdir():
        if not source.is_file():
            continue
        target = new / source.name
        if not target.exists():
            shutil.copy2(source, target)
            copied += 1
    db.execute(
        "UPDATE personal_index_map SET local_path = replace(local_path, ?, ?) WHERE local_path LIKE ?",
        (str(old), str(new), str(old) + "%"),
    )
    return copied


def _safe_filename(title: str) -> str:
    name = re.sub(r'[\\/:*?"<>|]+', "_", title).strip().strip(".")
    return (name or "未命名资料")[:80]


def _write_personal_copy(store_dir: Path, *, doc_id: str, title: str, body: str) -> None:
    target = store_dir / f"{_safe_filename(title)}-{doc_id[:8]}.md"
    target.write_text(f"# {title}\n\n{body}\n", encoding="utf-8")


def create_doc(db: Database, *, title: str, body: str, store_dir: Path | None = None) -> dict:
    clean_title = (title or "").strip()
    clean_body = (body or "").strip()
    if not clean_title:
        raise BadRequest("缺少资料标题", code="missing_title")
    if not clean_body:
        raise BadRequest("资料内容为空", code="empty_body")
    if len(clean_body) > MAX_BODY_CHARS:
        raise BadRequest("资料过大", code="too_large")
    doc_id = uuid.uuid4().hex
    stamp = now_iso()
    db.execute(
        """INSERT INTO knowledge_docs (id, title, body, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?)""",
        (doc_id, clean_title, clean_body, stamp, stamp),
    )
    db.execute(
        "INSERT INTO knowledge_fts (doc_id, title, body) VALUES (?, ?, ?)",
        (doc_id, clean_title, clean_body),
    )
    if store_dir is not None:
        store_dir.mkdir(parents=True, exist_ok=True)
        _write_personal_copy(store_dir, doc_id=doc_id, title=clean_title, body=clean_body)
    audit.record(db, action="knowledge.created", subject=doc_id, detail={"chars": len(clean_body)})
    return get_doc(db, doc_id)


def get_doc(db: Database, doc_id: str) -> dict:
    row = db.query_one(
        "SELECT id, title, body, created_at, updated_at FROM knowledge_docs WHERE id = ? AND deleted_at IS NULL",
        (doc_id,),
    )
    if row is None:
        raise NotFound("资料")
    return dict(row)


def _remove_personal_copy(store_dir: Path, *, doc_id: str, title: str) -> None:
    """删资料时一并删掉个人库里的 .md 副本，不留孤儿文件。"""
    try:
        target = store_dir / f"{_safe_filename(title)}-{doc_id[:8]}.md"
        if target.is_file():
            target.unlink()
    except OSError:
        pass


def delete_doc(db: Database, doc_id: str, *, store_dir: Path | None = None) -> dict:
    doc = get_doc(db, doc_id)
    db.execute("UPDATE knowledge_docs SET deleted_at = ?, updated_at = ? WHERE id = ?", (now_iso(), now_iso(), doc_id))
    db.execute("DELETE FROM knowledge_fts WHERE doc_id = ?", (doc_id,))
    if store_dir is not None:
        _remove_personal_copy(store_dir, doc_id=doc_id, title=str(doc["title"]))
    audit.record(db, action="knowledge.deleted", subject=doc_id)
    return {"id": doc_id, "deleted": True}


def search_local(db: Database, query: str, *, limit: int = 6) -> list[dict]:
    clean = (query or "").strip()
    if not clean:
        return []
    hits: list[dict] = []
    if len(clean) >= 3:
        try:
            rows = db.query(
                """SELECT doc_id, title, snippet(knowledge_fts, 2, '[', ']', '…', 16) AS excerpt
                     FROM knowledge_fts WHERE knowledge_fts MATCH ? ORDER BY rank LIMIT ?""",
                ('"' + clean.replace('"', '""') + '"', max(1, min(limit, 30))),
            )
            hits = [_local_hit(row) for row in rows]
        except Exception:  # trigram 对特殊字符敏感；退回 LIKE，不把异常抛给教师
            hits = []
    if hits:
        return hits
    rows = db.query(
        """SELECT id AS doc_id, title, substr(body, 1, 160) AS excerpt FROM knowledge_docs
            WHERE deleted_at IS NULL AND (title LIKE ? ESCAPE '\\' OR body LIKE ? ESCAPE '\\')
            ORDER BY updated_at DESC LIMIT ?""",
        (_like(clean), _like(clean), max(1, min(limit, 30))),
    )
    return [_local_hit(row) for row in rows]


def search(db: Database, center: Center, token: str, query: str, *, limit: int = 8, purpose: str = "", module: str = "", corpus: str = "") -> dict:
    corpora = [corpus] if corpus in ("public", "school", "class", "controlled") else None
    center_state = {"ok": False, "error": "", "embedding": "", "semantic": False}
    if corpus == "own":
        result = center.post(
            "/api/kb/retrieve",
            token,
            json={"query": query, "scope": "personal", "limit": limit, "purpose": purpose, "module": module},
        )
        if result.ok and isinstance(result.data, dict) and result.data.get("scope") == "personal":
            center_state["ok"] = True
            center_state["embedding"] = str(result.data.get("embedder", ""))
            center_state["semantic"] = center_state["embedding"] not in ("", "hashing-v1")
            items = []
            for hit in result.data.get("items", []):
                if not isinstance(hit, dict):
                    continue
                document_id = str(hit.get("document_id", ""))
                local = db.query_one("SELECT local_path FROM personal_index_map WHERE document_id = ?", (document_id,))
                items.append({
                    "document_id": document_id,
                    "chunk_id": str(hit.get("chunk_id", "")),
                    "title": str(hit.get("title", "")),
                    "excerpt": str(hit.get("excerpt", "")),
                    "scope": "own",
                    "corpus": "private",
                    "permission": "private",
                    "score": float(hit.get("score", 0.0) or 0.0),
                    "page": int(hit.get("page", 0) or 0),
                    "slide": int(hit.get("slide", 0) or 0),
                    "sheet": str(hit.get("sheet", "") or ""),
                    "bbox": str(hit.get("bbox", "") or ""),
                    "local_path": str(local["local_path"]) if local else "",
                })
            return {
                "items": items,
                "center": center_state,
                "composed_permission": "private",
                "outbound_class": "private",
            }
        center_state["error"] = result.error
        items = search_local(db, query, limit=limit)
    else:
        items = search_local(db, query, limit=limit) if corpus in ("",) else []
    if corpus != "own":
        result = center.post("/api/kb/retrieve", token, json={"query": query, "limit": limit, "purpose": purpose, "module": module, "corpora": corpora or []})
        if result.ok and result.data is not None:
            center_state["ok"] = True
            center_state["embedding"] = str(result.data.get("embedder", ""))
            center_state["semantic"] = center_state["embedding"] not in ("", "hashing-v1")
            for hit in result.data.get("items", []):
                if not isinstance(hit, dict):
                    continue
                items.append(
                    {
                        "chunk_id": str(hit.get("chunk_id", "")),
                        "document_id": str(hit.get("document_id", "")),
                        "title": str(hit.get("title", "")),
                        "excerpt": str(hit.get("excerpt", "")),
                        "scope": str(hit.get("corpus", "school")),
                        "corpus": str(hit.get("corpus", "")),
                        "permission": str(hit.get("permission", "school")),
                        "score": float(hit.get("score", 0.0) or 0.0),
                    }
                )
        else:
            center_state["error"] = result.error
    permissions = [str(item.get("permission", "private")) for item in items]
    audit.record(
        db,
        action="knowledge.search",
        subject="",
        detail={"query_chars": len(query), "hits": len(items), "center_ok": center_state["ok"]},
    )
    return {
        "items": items,
        "center": center_state,
        "composed_permission": most_restrictive(permissions) if permissions else "public",
        "outbound_class": outbound_class(permissions) if permissions else "private",
    }


def _local_hit(row: dict) -> dict:
    return {
        "doc_id": str(row["doc_id"]),
        "document_id": str(row["doc_id"]),
        "title": str(row["title"]),
        "excerpt": str(row["excerpt"] or ""),
        "scope": "own",
        "corpus": "private",
        "permission": "private",
        "score": 0.0,
    }


def _like(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


__all__ = [
    "PERMISSIONS",
    "create_doc",
    "delete_doc",
    "get_doc",
    "list_docs",
    "most_restrictive",
    "outbound_class",
    "personal_dir",
    "search",
    "search_local",
]


def list_personal_files(workspace_root: Path, *, documents_dir: Path | None = None, limit: int = 200) -> list[dict]:
    """List original files in the fixed personal-library directory, newest first."""
    root = personal_dir(workspace_root, documents_dir)
    items: list[dict] = []
    # 文件随时可能被删：stat 失败就跳过，不让一次竞态变成 500。
    entries: list[tuple[float, Path]] = []
    for path in root.iterdir():
        try:
            mtime = path.stat().st_mtime
        except OSError:
            continue
        entries.append((mtime, path))
    for _mtime, path in sorted(entries, key=lambda item: item[0], reverse=True):
        if not path.is_file() or path.name.startswith("."):
            continue
        if re.search(r"-[0-9a-f]{8}\.md$", path.name, re.IGNORECASE):
            continue
        try:
            stat = path.stat()
        except OSError:
            continue
        items.append({
            "filename": path.name,
            "path": str(path),
            "size": int(stat.st_size),
            "updated_at": int(stat.st_mtime),
            "suffix": path.suffix.lower(),
        })
        if len(items) >= max(1, min(int(limit), 500)):
            break
    return items
