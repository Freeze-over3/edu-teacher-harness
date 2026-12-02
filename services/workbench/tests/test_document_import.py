"""多格式资料导入：文本与 Word 提取正文。"""

from __future__ import annotations

import base64
import io


def _post(client, filename: str, data: bytes):
    return client.post(
        "/api/knowledge/import-file",
        json={"filename": filename, "data": base64.b64encode(data).decode("ascii")},
    )


def test_import_text_file(client):
    response = _post(client, "教研记录.txt", "第一段\n第二段".encode("utf-8"))
    assert response.status_code == 200
    assert response.json()["title"] == "教研记录"
    assert "第一段" in response.json()["body"]


def test_import_docx_file(client):
    from docx import Document

    document = Document()
    document.add_heading("小数除法", level=1)
    document.add_paragraph("先估商，再计算。")
    buffer = io.BytesIO()
    document.save(buffer)
    response = _post(client, "小数除法.docx", buffer.getvalue())
    assert response.status_code == 200
    assert "小数除法" in response.json()["body"]
    assert "先估商" in response.json()["body"]


def test_import_rejects_unsupported_file(client):
    response = _post(client, "资料.exe", b"not a document")
    assert response.status_code == 400
