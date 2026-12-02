import base64
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

import pytest
from docx import Document
from openpyxl import Workbook

from app.core.errors import BadRequest
from app.domain.teaching.homework_import import parse_table


def encode_table(extension, rows):
    stream = BytesIO()
    if extension == "docx":
        doc = Document()
        table = doc.add_table(rows=0, cols=len(rows[0]))
        for row in rows:
            for cell, value in zip(table.add_row().cells, row):
                cell.text = str(value)
        doc.save(stream)
    else:
        book = Workbook()
        for row in rows:
            book.active.append(row)
        book.save(stream)
        book.close()
    return base64.b64encode(stream.getvalue()).decode()


@pytest.mark.parametrize("extension", ["docx", "xlsx"])
def test_preserves_order_answers_and_annotations(extension):
    data = encode_table(extension, [
        ["题干", "参考答案", "解析", "知识点", "难度", "题型"],
        ["得数？", 0, "相等", "减法", "易", "填空"],
        ["", "", "", "", "", ""],
        ["怎样计算？", "先计算括号", "按运算顺序", "顺序", "难", "解答题"],
    ])
    rows = parse_table("示例." + extension, data)["questions"]
    assert [(q["answer"], q["kind"], q["difficulty"]) for q in rows] == [
        ("0", "objective", "easy"), ("先计算括号", "subjective", "hard")]
    assert rows[1]["knowledge_point"] == "顺序"
    assert rows[0]["explanation"] == "相等"


@pytest.mark.parametrize(("rows", "message"), [
    ([["题目", "答案"], ["题干 A", "B"]], "表头"),
    ([["题干", "参考答案", "答案"]], "重复"),
    ([["题干", "答案"]], "没有题目"),
    ([["题干", "答案"], ["题干 A", ""]], "第 2 行"),
    ([["题干", "答案"], ["题干 A", "=1+1"]], "公式"),
    ([["题干", "答案"]] + [["题目", "选项"]] * 61, "60"),
])
def test_rejects_incorrect_excel(rows, message):
    with pytest.raises(BadRequest, match=message):
        parse_table("template.xlsx", encode_table("xlsx", rows))


def test_rejects_invalid_or_oversize_files():
    for name, encoded in [("macro.xlsm", "A"), ("broken.docx", "!"), ("large.docx", "A" * (4 * 1024 * 1024 + 1))]:
        with pytest.raises(BadRequest):
            parse_table(name, encoded)
    stream = BytesIO()
    with ZipFile(stream, "w", ZIP_DEFLATED) as package:
        package.writestr("large.bin", b"0" * (16 * 1024 * 1024 + 1))
    with pytest.raises(BadRequest, match="解包"):
        parse_table("large.xlsx", base64.b64encode(stream.getvalue()).decode())
