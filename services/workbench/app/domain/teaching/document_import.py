"""教师资料文件导入：按格式提取可检索正文，并返回建议标题。"""

from __future__ import annotations

import base64
import io
import json
import re
import zipfile
from pathlib import Path

from app.core.errors import BadRequest

MAX_BYTES = 20 * 1024 * 1024
TEXT_SUFFIXES = {".txt", ".md", ".markdown", ".csv", ".tsv", ".json", ".log", ".xml", ".html", ".htm"}


def _decode_text(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "replace")


def _pdf(data: bytes) -> str:
    import fitz

    doc = fitz.open(stream=data, filetype="pdf")
    pages = []
    for index, page in enumerate(doc):
        text = page.get_text("text").strip()
        if text:
            pages.append(f"## 第 {index + 1} 页\n\n{text}")
    return "\n\n".join(pages)


def _docx(data: bytes) -> str:
    from docx import Document

    document = Document(io.BytesIO(data))
    blocks = []
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if not text:
            continue
        style = (paragraph.style.name or "").lower()
        blocks.append(("# " if "heading 1" in style else "## " if "heading" in style else "") + text)
    for table in document.tables:
        rows = []
        for row in table.rows:
            rows.append("| " + " | ".join(cell.text.strip().replace("\n", " ") for cell in row.cells) + " |")
        if rows:
            blocks.append("\n".join(rows))
    return "\n\n".join(blocks)


def _pptx(data: bytes) -> str:
    from pptx import Presentation

    prs = Presentation(io.BytesIO(data))
    slides = []
    for index, slide in enumerate(prs.slides):
        lines = [f"## 第 {index + 1} 页"]
        for shape in slide.shapes:
            if getattr(shape, "has_text_frame", False):
                text = shape.text_frame.text.strip()
                if text:
                    lines.append(text)
        slides.append("\n\n".join(lines))
    return "\n\n".join(slides)


def _xlsx(data: bytes) -> str:
    from openpyxl import load_workbook

    workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    blocks = []
    for sheet in workbook.worksheets:
        rows = []
        for row in sheet.iter_rows(values_only=True):
            cells = [("" if value is None else str(value)) for value in row]
            if any(cells):
                rows.append("| " + " | ".join(cells) + " |")
        blocks.append(f"## {sheet.title}\n\n" + "\n".join(rows))
    return "\n\n".join(blocks)


def import_file(filename: str, encoded: str) -> dict:
    name = Path(filename or "").name
    suffix = Path(name).suffix.lower()
    try:
        data = base64.b64decode(encoded or "", validate=False)
    except (ValueError, TypeError) as exc:
        raise BadRequest("文件内容不是有效的 base64", code="invalid_file") from exc
    if not data:
        raise BadRequest("文件为空", code="empty_file")
    if len(data) > MAX_BYTES:
        raise BadRequest("文件不能超过 20MB", code="file_too_large")
    if suffix in TEXT_SUFFIXES:
        body = _decode_text(data)
    elif suffix == ".pdf":
        body = _pdf(data)
    elif suffix == ".docx":
        body = _docx(data)
    elif suffix == ".pptx":
        body = _pptx(data)
    elif suffix == ".xlsx":
        body = _xlsx(data)
    else:
        raise BadRequest("暂不支持该格式：" + (suffix or "未知"), code="unsupported_format")
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    if not body:
        raise BadRequest("没有从文件中提取到可检索正文", code="empty_document")
    return {"filename": name, "title": Path(name).stem[:200], "body": body[:200_000], "chars": len(body)}


__all__ = ["import_file"]
