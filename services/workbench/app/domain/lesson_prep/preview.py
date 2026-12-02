"""教案/课件预览：把 .docx / .pptx 解析成可勾选的文本块，供教师预览与局部重生成。"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from app.core.errors import BadRequest


def extract(filename: str, body: bytes) -> dict:
    suffix = Path(filename).suffix.lower()
    if suffix == ".docx":
        return _docx(body, filename)
    if suffix == ".pptx":
        return _pptx(body, filename)
    raise BadRequest("只支持预览 .docx 与 .pptx", code="unsupported_preview")


def _docx(body: bytes, filename: str) -> dict:
    try:
        from docx import Document
    except ImportError as exc:
        raise BadRequest("未安装 python-docx，无法预览教案", code="preview_unavailable") from exc
    document = Document(BytesIO(body))
    blocks = []
    index = 0
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if not text:
            continue
        index += 1
        blocks.append({
            "id": f"p{index}",
            "kind": "paragraph",
            "text": text,
            "style": str(paragraph.style.name if paragraph.style is not None else ""),
        })
    return {"kind": "docx", "filename": filename, "blocks": blocks}


def _pptx(body: bytes, filename: str) -> dict:
    try:
        from pptx import Presentation
    except ImportError as exc:
        raise BadRequest("未安装 python-pptx，无法预览课件", code="preview_unavailable") from exc
    presentation = Presentation(BytesIO(body))
    blocks = []
    for number, slide in enumerate(presentation.slides, start=1):
        texts = []
        for shape in slide.shapes:
            if getattr(shape, "has_text_frame", False) and shape.text_frame is not None:
                text = shape.text_frame.text.strip()
                if text:
                    texts.append(text)
        if not texts:
            continue
        blocks.append({
            "id": f"s{number}",
            "kind": "slide",
            "text": "\n".join(texts),
            "style": f"第 {number} 页",
        })
    return {"kind": "pptx", "filename": filename, "blocks": blocks}


__all__ = ["extract"]
