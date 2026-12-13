"""从 Word 首个表格或 Excel 首张工作表读取试题，返回校对预览。"""

import base64
import binascii
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from app.core.errors import BadRequest
from app.domain.teaching.homework_set import score_fields


MAX_BYTES = 3 * 1024 * 1024
HEADERS = {"题干": "stem", "答案": "answer", "参考答案": "answer", "解析": "explanation",
           "知识点": "knowledge_point", "题型": "type", "难度": "difficulty",
           "分值": "score", "标签": "tags", "来源": "source"}
LIMITS = {"stem": 2000, "answer": 1000, "explanation": 1000, "knowledge_point": 120, "type": 16}
DIFFICULTIES = {"": "medium", "易": "easy", "中": "medium", "难": "hard",
                "easy": "easy", "medium": "medium", "hard": "hard"}


def _rows(data, extension):
    # docx / openpyxl 导入较慢，按需导入，避免拖慢本机服务冷启动。
    from docx import Document
    from openpyxl import load_workbook
    if extension == ".docx":
        tables = Document(BytesIO(data)).tables
        if not tables:
            raise BadRequest("Word 文档中没有表格")
        table = tables[0]
        if len(table.rows) > 200 or len(table.columns) > 20:
            raise BadRequest("模板最多 200 行、20 列")
        if table._tbl.xpath(".//w:gridSpan | .//w:vMerge"):
            raise BadRequest("请先取消 Word 表格的合并单元格")
        for row in table.rows:
            yield [cell.text for cell in row.cells]
    else:
        book = load_workbook(BytesIO(data), read_only=True, data_only=False, keep_links=False)
        try:
            sheet = book.worksheets[0]
            if (sheet.max_row or 0) > 200 or (sheet.max_column or 0) > 20:
                raise BadRequest("模板最多 200 行、20 列")
            # Ignore missing/understated worksheet dimensions from third-party writers.
            sheet.reset_dimensions()
            for index, row in enumerate(sheet.iter_rows(max_col=21), 1):
                if index > 200 or row[20].value is not None:
                    raise BadRequest("模板最多 200 行、20 列")
                if any(cell.data_type in ("f", "e") for cell in row):
                    raise BadRequest(f"第 {index} 行有 Excel 公式或错误值，请粘贴为普通文本或数值")
                yield [str(cell.value) if cell.value is not None else "" for cell in row[:20]]
        finally:
            book.close()


def parse_table(name: str, content_base64: str) -> dict:
    extension = Path(name).suffix.lower() if isinstance(name, str) else ""
    if extension not in (".xlsx", ".docx"):
        raise BadRequest("请选择 .xlsx 或 .docx 模板")
    if not isinstance(content_base64, str) or not content_base64:
        raise BadRequest("文件内容为空")
    if len(content_base64) > (MAX_BYTES + 2) // 3 * 4:
        raise BadRequest("单个文件不能超过 3 MB")
    try:
        data = base64.b64decode(content_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise BadRequest("文件编码无效") from exc
    try:
        with ZipFile(BytesIO(data)) as package:
            files = package.infolist()
            if len(files) > 512 or sum(item.file_size for item in files) > 16 * 1024 * 1024:
                raise BadRequest("文件解包后过大，请使用仅含试题表格的文档")
            if any(item.flag_bits & 1 or item.filename.lower().endswith("vbaproject.bin") for item in files):
                raise BadRequest("请使用未加密且不含宏的模板")
            if b"macroenabled" in package.read("[Content_Types].xml").lower():
                raise BadRequest("请使用不含宏的模板")
    except BadRequest:
        raise
    except Exception as exc:
        raise BadRequest("无法读取 Office 文件，请检查格式及文件完整性") from exc
    try:
        rows = _rows(data, extension)
        headers = [HEADERS.get(text.strip()) for text in next(rows, [])]
        if "stem" not in headers or "answer" not in headers:
            raise BadRequest("首行须包含“题干”和“答案”（或“参考答案”）表头")
        keys = [key for key in headers if key]
        if len(keys) != len(set(keys)):
            raise BadRequest("模板含有重复表头，请每种字段只保留一列")
        questions = []
        for number, row in enumerate(rows, 2):
            if not any(value.strip() for value in row):
                continue
            q = {key: value.strip() for key, value in zip(headers, row) if key}
            if not q.get("stem") or not q.get("answer"):
                raise BadRequest(f"第 {number} 行缺少题干或答案")
            if len(questions) >= 60:
                raise BadRequest("单次最多导入 60 道题")
            if any(len(q.get(key, "")) > limit for key, limit in LIMITS.items()):
                raise BadRequest(f"第 {number} 行字段超过套题长度限制")
            difficulty = q.get("difficulty", "").lower()
            if difficulty not in DIFFICULTIES:
                raise BadRequest(f"第 {number} 行难度请填易、中、难")
            q["difficulty"] = DIFFICULTIES[difficulty]
            q.update(score_fields(q))
            q["type"] = q.get("type") or "练习"
            q["kind"] = "objective" if q["type"] in ("选择", "选择题", "单选", "单选题", "多选", "多选题", "填空", "填空题", "判断", "判断题", "客观题") else "subjective"
            questions.append(q)
        if not questions:
            raise BadRequest("表格中没有题目，请在表头下填写一行试题")
        return {"questions": questions}
    except BadRequest:
        raise
    except Exception as exc:
        raise BadRequest("无法解析试题表，请检查文件类型、首个表格及单元格内容") from exc
    finally:
        rows.close()
