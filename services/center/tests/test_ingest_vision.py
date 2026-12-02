"""入库前视觉预处理：政策闸门与图片收集。"""

from __future__ import annotations

import io
import zipfile

from app.domain import ingest_vision


def _png() -> bytes:
    import base64

    return base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
    )


def _pptx_with_image() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("ppt/media/image1.png", _png())
        archive.writestr("ppt/slides/slide1.xml", "<xml/>")
    return buffer.getvalue()


def test_public_image_is_processed(monkeypatch):
    calls = []
    monkeypatch.setattr(ingest_vision.vision, "analyze", lambda s, b, p: calls.append(1) or {"text": "勾股定理 a²+b²=c²"})
    result = ingest_vision.prepare(object(), data=_png(), filename="page.png", zone="public", license_scope="open", approved=False)
    assert result["status"] == "processed"
    assert "勾股定理" in result["text"]
    assert len(calls) == 1


def test_sensitive_image_requires_approval(monkeypatch):
    monkeypatch.setattr(ingest_vision.vision, "analyze", lambda *args: (_ for _ in ()).throw(AssertionError("不应调用视觉模型")))
    for zone, license_scope in (("class", "school"), ("controlled", "open"), ("public", "textbook")):
        result = ingest_vision.prepare(object(), data=_png(), filename="page.png", zone=zone, license_scope=license_scope, approved=False)
        assert result["status"] == "skipped", (zone, license_scope)
        assert "教师批准" in result["note"]


def test_sensitive_image_with_approval_is_processed(monkeypatch):
    monkeypatch.setattr(ingest_vision.vision, "analyze", lambda *args: {"text": "班级学情图示"})
    result = ingest_vision.prepare(object(), data=_png(), filename="page.png", zone="class", license_scope="school", approved=True)
    assert result["status"] == "processed"
    assert "班级学情" in result["text"]


def test_pptx_images_are_collected(monkeypatch):
    monkeypatch.setattr(ingest_vision.vision, "analyze", lambda *args: {"text": "课件中的示意图"})
    result = ingest_vision.prepare(object(), data=_pptx_with_image(), filename="lesson.pptx", zone="school", license_scope="school", approved=False)
    assert result["status"] == "processed"
    assert result["images"] == 1
    assert "课件中的示意图" in result["text"]


def test_plain_text_file_has_no_images():
    result = ingest_vision.prepare(object(), data=b"hello", filename="notes.txt", zone="public", license_scope="open", approved=False)
    assert result["status"] == "no_images"
