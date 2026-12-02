"""教案/课件预览解析。"""

from __future__ import annotations

from io import BytesIO

from docx import Document
from pptx import Presentation

from app.domain.lesson_prep import preview


def _docx_bytes() -> bytes:
    document = Document()
    document.add_heading("测试教案", level=1)
    document.add_paragraph("知识与技能：理解概念。")
    document.add_paragraph("情境导入：用生活例子引入。")
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _pptx_bytes() -> bytes:
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[1])
    slide.shapes.title.text = "第一页"
    slide.placeholders[1].text = "导入：生活情境"
    buffer = BytesIO()
    presentation.save(buffer)
    return buffer.getvalue()


def test_docx_preview_blocks():
    result = preview.extract("教案.docx", _docx_bytes())
    assert result["kind"] == "docx"
    texts = [block["text"] for block in result["blocks"]]
    assert any("知识与技能" in text for text in texts)
    assert all(block["id"].startswith("p") for block in result["blocks"])


def test_pptx_preview_blocks():
    result = preview.extract("课件.pptx", _pptx_bytes())
    assert result["kind"] == "pptx"
    assert result["blocks"]
    assert "导入" in result["blocks"][0]["text"]
