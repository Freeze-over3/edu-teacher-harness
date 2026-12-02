"""个人库临时解析与索引。

原始文件由教师端保存；中心只接收临时副本，解析/切块/向量后丢弃原始字节。
权限由调用方用中心 principal 校验，本模块只按 teacher_id 过滤。
"""

from __future__ import annotations

import hashlib
import io
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.core.db import Database
from app.core.config import Settings
from app.core.errors import BadRequest
from app.domain.knowledge.chunking import split
from app.domain.knowledge.embedding import Embedder, cosine, decode, encode

MAX_BYTES = 20 * 1024 * 1024
TEXT_SUFFIXES = {".txt", ".md", ".markdown", ".csv", ".tsv", ".json", ".log", ".xml", ".html", ".htm"}
MAX_EXCERPT = 180


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _text(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "replace")


def _pdf(data: bytes) -> list[dict]:
    import fitz
    pages: list[dict] = []
    with fitz.open(stream=data, filetype="pdf") as doc:
        for index, page in enumerate(doc, start=1):
            text = page.get_text("text").strip()
            if text:
                pages.append({"page": index, "text": text})
    return pages


def _docx(data: bytes) -> list[dict]:
    from docx import Document
    document = Document(io.BytesIO(data))
    blocks: list[str] = []
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if not text:
            continue
        style = (paragraph.style.name or "").lower()
        prefix = "# " if "heading 1" in style else "## " if "heading" in style else ""
        blocks.append(prefix + text)
    for table in document.tables:
        rows = ["| " + " | ".join(cell.text.strip().replace("\n", " ") for cell in row.cells) + " |" for row in table.rows]
        if rows:
            blocks.append("\n".join(rows))
    return [{"page": 0, "text": "\n\n".join(blocks)}] if blocks else []


def _pptx(data: bytes) -> list[dict]:
    from pptx import Presentation
    presentation = Presentation(io.BytesIO(data))
    pages: list[dict] = []
    for index, slide in enumerate(presentation.slides, start=1):
        lines: list[str] = []
        for shape in slide.shapes:
            if getattr(shape, "has_text_frame", False):
                text = shape.text_frame.text.strip()
                if text:
                    lines.append(text)
        if lines:
            pages.append({"slide": index, "text": "\n\n".join(lines)})
    return pages


def _xlsx(data: bytes) -> list[dict]:
    from openpyxl import load_workbook
    workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    pages: list[dict] = []
    for sheet in workbook.worksheets:
        rows: list[str] = []
        for row in sheet.iter_rows(values_only=True):
            cells = ["" if value is None else str(value) for value in row]
            if any(cells):
                rows.append("| " + " | ".join(cells) + " |")
        if rows:
            pages.append({"sheet": sheet.title, "text": "\n".join(rows)})
    return pages


def parse_file(filename: str, data: bytes) -> dict:
    if not data:
        raise BadRequest("文件为空", code="empty_file")
    if len(data) > MAX_BYTES:
        raise BadRequest("文件不能超过 20MB", code="file_too_large")
    name = Path(filename or "").name
    suffix = Path(name).suffix.lower()
    if suffix in TEXT_SUFFIXES:
        text = _text(data).strip()
        pages = [{"page": 0, "text": text}] if text else []
    elif suffix == ".pdf":
        pages = _pdf(data)
    elif suffix == ".docx":
        pages = _docx(data)
    elif suffix == ".pptx":
        pages = _pptx(data)
    elif suffix == ".xlsx":
        pages = _xlsx(data)
    else:
        raise BadRequest("暂不支持该格式：" + (suffix or "未知"), code="unsupported_format")
    pages = [page for page in pages if str(page.get("text", "")).strip()]
    if not pages:
        raise BadRequest("没有提取到可检索正文；扫描件/图片需要 VLM", code="needs_vlm")
    return {"filename": name, "title": Path(name).stem[:200] or name, "pages": pages}


def _chunks(pages: list[dict]) -> list[dict]:
    chunks: list[dict] = []
    for page in pages:
        for piece in split(str(page.get("text", ""))):
            chunks.append({
                "ordinal": len(chunks),
                "heading": piece.heading,
                "text": piece.text,
                "page": int(page.get("page") or 0),
                "slide": int(page.get("slide") or 0),
                "sheet": str(page.get("sheet") or ""),
                "bbox": "",
            })
    return chunks


def _excerpt(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()[:MAX_EXCERPT]


def _vision_pages(settings: Settings | None, data: bytes, filename: str) -> list[dict]:
    if settings is None:
        return []
    from app.domain import ingest_vision
    result = ingest_vision.prepare(settings, data=data, filename=filename, zone="school", license_scope="open", approved=True)
    status = str(result.get("status") or "")
    if status not in ("processed", "no_images", "empty"):
        return []
    blocks = result.get("blocks") or []
    pages: list[dict] = []
    for block in blocks:
        text = str(block.get("text") or "").strip()
        if text:
            pages.append({"page": int(block.get("index") or 0), "text": text})
    if not pages:
        text = str(result.get("text") or "").strip()
        if text:
            pages.append({"page": 1, "text": text})
    return pages


def ingest(db: Database, embedder: Embedder, *, school_id: str, teacher_id: str, filename: str, data: bytes, settings: Settings | None = None) -> dict:
    try:
        parsed = parse_file(filename, data)
    except BadRequest as exc:
        if exc.code not in ("needs_vlm", "unsupported_format"):
            raise
        pages = _vision_pages(settings, data, filename)
        if not pages:
            raise BadRequest("VLM 未识别出可用文字", code="vision_empty") from exc
        parsed = {"filename": Path(filename or "").name, "title": Path(filename or "").stem[:200] or "未命名资料", "pages": pages}
    digest = hashlib.sha256(data).hexdigest()
    existing = db.query_one(
        "SELECT id, title, chunk_count FROM personal_documents WHERE teacher_id = ? AND file_hash = ? AND deleted_at IS NULL",
        (teacher_id, digest),
    )
    if existing:
        return {"document_id": str(existing["id"]), "file_hash": digest, "title": str(existing["title"]), "chunks": int(existing["chunk_count"]), "deduped": True}
    pieces = _chunks(parsed["pages"])
    if not pieces:
        raise BadRequest("没有提取到可检索正文", code="empty_document")
    vectors = embedder.embed([piece["text"] for piece in pieces])
    if len(vectors) != len(pieces):
        raise BadRequest("向量数量与分块数量不一致", code="embedding_mismatch")
    stamp = _now()
    doc_id = uuid.uuid4().hex
    with db.transaction() as conn:
        conn.execute(
            """INSERT INTO personal_documents
                   (id, school_id, teacher_id, filename, mime, size, file_hash, title, status, chunk_count, created_at, updated_at)
               VALUES (?, ?, ?, ?, '', ?, ?, ?, 'active', ?, ?, ?)""",
            (doc_id, school_id, teacher_id, parsed["filename"], len(data), digest, parsed["title"], len(pieces), stamp, stamp),
        )
        for piece, vector in zip(pieces, vectors):
            conn.execute(
                """INSERT INTO personal_chunks
                       (id, document_id, teacher_id, ordinal, heading, text, page, slide, sheet, bbox, embedding, dim, embedder, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (uuid.uuid4().hex, doc_id, teacher_id, piece["ordinal"], piece["heading"], piece["text"], piece["page"], piece["slide"], piece["sheet"], piece["bbox"], encode(vector), len(vector), embedder.name, stamp),
            )
    return {
        "document_id": doc_id,
        "file_hash": digest,
        "title": parsed["title"],
        "chunks": len(pieces),
        "deduped": False,
        "text": "\n\n".join(str(page.get("text", "")) for page in parsed["pages"])[:200_000],
    }


def search(db: Database, embedder: Embedder, *, teacher_id: str, query: str, limit: int = 8) -> list[dict]:
    clean = (query or "").strip()
    if not clean:
        return []
    query_vector = embedder.embed([clean])[0]
    rows = db.query(
        """SELECT c.id AS chunk_id, c.document_id, c.text, c.page, c.slide, c.sheet, c.bbox, c.embedding, d.title
             FROM personal_chunks c JOIN personal_documents d ON d.id = c.document_id
            WHERE c.teacher_id = ? AND d.deleted_at IS NULL""",
        (teacher_id,),
    )
    scored: dict[str, dict] = {}
    for row in rows:
        score = cosine(query_vector, decode(row["embedding"]))
        if score > 0:
            scored[str(row["chunk_id"])] = {
                "document_id": str(row["document_id"]), "chunk_id": str(row["chunk_id"]),
                "title": str(row["title"]), "excerpt": _excerpt(str(row["text"])),
                "page": int(row["page"] or 0), "slide": int(row["slide"] or 0),
                "sheet": str(row["sheet"] or ""), "bbox": str(row["bbox"] or ""),
                "corpus": "personal", "permission": "private", "score": float(score),
            }
    return sorted(scored.values(), key=lambda item: item["score"], reverse=True)[:limit]


def delete(db: Database, *, teacher_id: str, document_id: str) -> bool:
    row = db.query_one("SELECT id FROM personal_documents WHERE id = ? AND teacher_id = ? AND deleted_at IS NULL", (document_id, teacher_id))
    if row is None:
        return False
    stamp = _now()
    with db.transaction() as conn:
        conn.execute("UPDATE personal_documents SET deleted_at = ?, updated_at = ? WHERE id = ?", (stamp, stamp, document_id))
        conn.execute("DELETE FROM personal_chunks WHERE document_id = ?", (document_id,))
    return True


__all__ = ["MAX_BYTES", "ingest", "parse_file", "search", "delete"]
