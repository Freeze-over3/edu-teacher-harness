"""从图片、Excel/CSV、Word 或 PDF 成绩表提取考试与逐题得分。

解析只返回教师端核对用的预览数据；真正的考试写入仍走
``POST /api/analysis/exam-papers``，避免上传文件直接落库。
"""

from __future__ import annotations

import base64
import binascii
import csv
import re
from io import BytesIO, StringIO
from pathlib import Path

from app.core.errors import AppError, BadRequest


MAX_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 20_000_000
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg"}
TABLE_EXTENSIONS = {".xlsx", ".csv", ".docx", ".pdf"}
IDENTITY_COLUMNS = {
    "student_no": ("学号", "考号", "编号", "学籍号", "student_no", "studentid"),
    "name": ("姓名", "名字", "学生", "name"),
}
SCORE_COLUMNS = {
    "total_score": ("总分", "总成绩", "合计", "成绩", "total"),
    "class_rank": ("班级排名", "班名", "班排", "班级名次", "class_rank", "班名次"),
    "grade_rank": ("年级排名", "级名", "年级名次", "grade_rank", "校名次"),
}
OCR_PROMPT = (
    "这是一张学生成绩表。请把图片中的表格转写为制表符分隔的 TSV 文本："
    "第一行保留原表头，之后每行一名学生；保留学号、姓名、总分、班级排名、"
    "年级排名和题目列。不要解释，不要 Markdown 代码块，不要编造看不清的数字。"
)


def _norm(value) -> str:
    text = str(value or "").strip().lower()
    return re.sub(r"\s+", "", text).replace("（", "(").replace("）", ")")


def _number(value):
    text = _norm(value)
    if not text or text in {"-", "—", "/", "无", "缺考", "未采集"}:
        return None
    text = text.replace("分", "").replace(",", "")
    if text.endswith("%"):
        try:
            return round(float(text[:-1]) / 100, 6)
        except ValueError:
            return None
    try:
        number = float(text)
    except ValueError:
        return None
    if number.is_integer():
        return int(number)
    return round(number, 3)


def _decode_file(filename: str, content_base64: str) -> tuple[bytes, str]:
    extension = Path(filename).suffix.lower() if isinstance(filename, str) else ""
    if extension not in IMAGE_EXTENSIONS | TABLE_EXTENSIONS:
        raise BadRequest("请选择 JPG/PNG 图片，或 .xlsx、.csv、.docx、.pdf 成绩表")
    if not isinstance(content_base64, str) or not content_base64:
        raise BadRequest("文件内容为空")
    limit = (MAX_BYTES + 2) // 3 * 4
    if len(content_base64) > limit:
        raise BadRequest("成绩表不能超过 8 MB")
    try:
        data = base64.b64decode(content_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise BadRequest("文件编码无效") from exc
    if not data:
        raise BadRequest("文件内容为空")
    return data, extension


def _csv_rows(data: bytes) -> list[list[str]]:
    for encoding in ("utf-8-sig", "gb18030", "utf-16"):
        try:
            text = data.decode(encoding)
            return [[str(cell).strip() for cell in row] for row in csv.reader(StringIO(text))]
        except (UnicodeDecodeError, csv.Error):
            continue
    raise BadRequest("CSV 编码无法识别，请另存为 UTF-8 后重试")


def _office_rows(data: bytes, extension: str) -> list[list[str]]:
    if extension == ".xlsx":
        from openpyxl import load_workbook

        try:
            book = load_workbook(BytesIO(data), read_only=True, data_only=True, keep_links=False)
        except Exception as exc:
            raise BadRequest("无法读取 Excel 文件，请检查文件完整性") from exc
        try:
            sheet = book.worksheets[0]
            sheet.reset_dimensions()
            return [[str(cell.value).strip() if cell.value is not None else ""
                     for cell in row] for row in sheet.iter_rows(max_col=40, values_only=False)]
        finally:
            book.close()
    from docx import Document

    try:
        tables = Document(BytesIO(data)).tables
    except Exception as exc:
        raise BadRequest("无法读取 Word 文件，请检查文件完整性") from exc
    if not tables:
        raise BadRequest("Word 文档中没有表格")
    table = tables[0]
    if len(table.rows) > 400 or len(table.columns) > 40:
        raise BadRequest("成绩表最多 400 行、40 列")
    return [[cell.text.strip() for cell in row.cells] for row in table.rows]


def _matrix_from_text(text: str) -> list[list[str]]:
    lines = [line.strip() for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    rows = []
    for line in lines:
        if not line or re.fullmatch(r"[`|\-\s:]+", line):
            continue
        if line.startswith("|") and line.endswith("|"):
            parts = [part.strip() for part in line.strip("|").split("|")]
        elif "\t" in line:
            parts = [part.strip() for part in line.split("\t")]
        else:
            parts = [part.strip() for part in re.split(r"\s{2,}|\s*\|\s*", line)]
            if len(parts) < 2:
                parts = line.split()
        parts = [part for part in parts if part != ""]
        if parts:
            rows.append(parts)
    return rows


def _vision_rows(settings, data: bytes, extension: str) -> tuple[list[list[str]], str]:
    text = ""
    try:
        from app.domain.center import Center

        result = Center(settings).post(
            "/api/vision/ocr",
            settings.token,
            json={"image_base64": base64.b64encode(data).decode(), "prompt": OCR_PROMPT},
            timeout=125,
        )
        if result.ok and isinstance((result.data or {}).get("text"), str):
            text = (result.data or {})["text"].strip()
    except Exception:
        text = ""
    if not text:
        try:
            from app.domain.teaching.homework_photo import windows_text

            text = windows_text(data, extension).strip()
        except Exception:
            text = ""
    if not text:
        raise AppError(502, "score_ocr_empty", "没有识别出成绩表文字，请换清晰图片或使用 Excel/CSV 文件")
    return _matrix_from_text(text), text


def _pdf_rows(settings, data: bytes) -> tuple[list[list[str]], str]:
    try:
        import fitz
    except ImportError as exc:  # pragma: no cover - runtime dependency
        raise BadRequest("当前环境不支持 PDF，请使用图片或 Excel 文件") from exc
    try:
        document = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise BadRequest("无法读取 PDF 文件，请检查文件完整性") from exc
    try:
        if document.page_count > 3:
            raise BadRequest("PDF 最多支持 3 页")
        text = "\n".join(page.get_text("text") for page in document)
        if len(text.strip()) >= 10:
            return _matrix_from_text(text), text
        pixmap = document[0].get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
        return _vision_rows(settings, pixmap.tobytes("png"), ".png")
    finally:
        document.close()


def _image_rows(settings, data: bytes, extension: str) -> tuple[list[list[str]], str]:
    from PIL import Image, UnidentifiedImageError

    try:
        with Image.open(BytesIO(data)) as image:
            image.verify()
        with Image.open(BytesIO(data)) as image:
            if image.width * image.height > MAX_PIXELS:
                raise BadRequest("图片最多支持 2000 万像素，请裁剪成绩表后重试")
            image.load()
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as exc:
        raise BadRequest("无法读取图像内容，请重新选择 JPG 或 PNG 图片") from exc
    return _vision_rows(settings, data, extension)


def _header_score(row: list[str]) -> int:
    score = 0
    for cell in row:
        key = _norm(cell)
        if any(alias in key for aliases in IDENTITY_COLUMNS.values() for alias in aliases):
            score += 1
        if any(alias in key for aliases in SCORE_COLUMNS.values() for alias in aliases):
            score += 1
    return score


def _question_header(cell: str):
    key = _norm(cell)
    if not key:
        return None
    match = re.fullmatch(
        r"(?:t|q|第)?\s*(\d{1,3})\s*(?:题)?(?:\s*[（(]\s*(\d+(?:\.\d+)?)\s*分?\s*[）)])?",
        key,
    )
    if not match:
        return None
    return match.group(1), (float(match.group(2)) if match.group(2) else None)


def _column_kind(cell: str) -> str | None:
    key = _norm(cell)
    for kind, aliases in IDENTITY_COLUMNS.items():
        if any(alias in key for alias in aliases):
            return kind
    for kind, aliases in SCORE_COLUMNS.items():
        if any(alias in key for alias in aliases):
            return kind
    return None


def _parse_matrix(matrix: list[list[str]]) -> dict:
    if not matrix:
        raise BadRequest("成绩表没有可读取的行")
    header_index = None
    for index, row in enumerate(matrix[:12]):
        if _header_score(row) >= 2:
            header_index = index
            break
    if header_index is None:
        raise BadRequest("没有找到表头，请让表格包含“学号/姓名”和“总分”列")
    headers = matrix[header_index]
    kinds: dict[str, int] = {}
    question_columns: list[dict] = []
    for index, cell in enumerate(headers):
        kind = _column_kind(cell)
        if kind:
            kinds.setdefault(kind, index)
            continue
        question = _question_header(cell)
        if question:
            question_columns.append({
                "index": index,
                "question_no": question[0],
                "full_score": question[1],
                "header": cell,
            })
    if "total_score" not in kinds and not question_columns:
        raise BadRequest("没有找到总分列或题目得分列，无法导入成绩")
    rows = []
    warnings = []
    for row in matrix[header_index + 1:]:
        if not any(str(cell).strip() for cell in row):
            continue
        label = _norm(" ".join(row[:2]))
        if any(word in label for word in ("平均分", "最高分", "最低分", "合计", "统计")):
            continue
        values = {kind: (row[index] if index < len(row) else "") for kind, index in kinds.items()}
        student_no = str(values.get("student_no") or "").strip()
        if re.fullmatch(r"\d+\.0", student_no):
            student_no = student_no[:-2]
        name = str(values.get("name") or "").strip()
        if not student_no and not name:
            fallback = next((str(cell).strip() for cell in row if str(cell).strip()), "")
            if not fallback:
                continue
            if _number(fallback) is None:
                name = fallback
            else:
                student_no = fallback
        total = _number(values.get("total_score"))
        class_rank = _number(values.get("class_rank"))
        grade_rank = _number(values.get("grade_rank"))
        question_scores = {}
        for item in question_columns:
            score = _number(row[item["index"]] if item["index"] < len(row) else "")
            if score is not None:
                question_scores[item["question_no"]] = score
        if total is None and question_scores:
            total = round(sum(question_scores.values()), 3)
        if total is None:
            continue
        rows.append({
            "student_no": student_no,
            "name": name,
            "total_score": total,
            "class_rank": class_rank,
            "grade_rank": grade_rank,
            "question_scores": question_scores,
        })
    if not rows:
        raise BadRequest("没有解析到学生成绩行，请检查表头和数字格式")
    questions = []
    for item in question_columns:
        scores = [row["question_scores"][item["question_no"]] for row in rows
                  if item["question_no"] in row["question_scores"]]
        full_score = item["full_score"]
        if full_score is None and scores:
            full_score = round(max(scores), 3)
            warnings.append(f"题目 {item['question_no']} 未标明满分，暂按列内最高分 {full_score} 处理")
        if not full_score:
            continue
        questions.append({
            "question_no": item["question_no"],
            "full_score": full_score,
            "header": item["header"],
        })
    if not warnings:
        warnings.append("请核对预览中的学生匹配与数字；确认后再导入。")
    return {"questions": questions, "rows": rows, "headers": headers, "warnings": warnings}


def parse_score_sheet(settings, filename: str, content_base64: str) -> dict:
    data, extension = _decode_file(filename, content_base64)
    raw_text = ""
    if extension in IMAGE_EXTENSIONS:
        matrix, raw_text = _image_rows(settings, data, extension)
        engine = "image"
    elif extension == ".pdf":
        matrix, raw_text = _pdf_rows(settings, data)
        engine = "pdf"
    elif extension == ".csv":
        matrix = _csv_rows(data)
        engine = "csv"
    else:
        matrix = _office_rows(data, extension)
        engine = "excel" if extension == ".xlsx" else "docx"
    parsed = _parse_matrix(matrix)
    return {
        "filename": filename,
        "engine": engine,
        **parsed,
        "raw_text": raw_text[:6000],
    }
