"""作业文件：把题目排成 Word 文档，供学校通知以文件发送。"""

from __future__ import annotations

import io
import re

# python-docx / lxml 导入较慢（~0.3s），改为按需导入，避免拖慢本机服务冷启动。
# 只有生成作业 Word 文档的接口才会触发导入。


def _math_node(tag, *children):
    from docx.oxml import OxmlElement
    node = OxmlElement("m:" + tag)
    node.extend(children)
    return node


def _equation(expression):
    """生成 Word 可编辑的分式、根式与上下标，结构与取题编辑器一致。"""
    tokens = iter(re.findall(r"\\[A-Za-z]+|[a-zA-Z]|\d+(?:\.\d+)?|[^\s]", expression))
    token = next(tokens, "")
    symbols = {r"\times":"×",r"\div":"÷",r"\pm":"±",r"\le":"≤",r"\ge":"≥",r"\pi":"π"}

    def pop():
        nonlocal token
        current, token = token, next(tokens, "")
        return current

    def atom(depth):
        from docx.oxml.ns import qn
        if depth > 24 or not token:
            raise ValueError
        current = pop()
        if current == "{":
            result = row(depth + 1)
            if pop() != "}":
                raise ValueError
            return result
        if current == r"\frac":
            return [_math_node("f", _math_node("num", *atom(depth+1)), _math_node("den", *atom(depth+1)))]
        if current == r"\sqrt":
            hide = _math_node("degHide")
            hide.set(qn("m:val"),"1")
            return [_math_node("rad", _math_node("radPr", hide), _math_node("deg"), _math_node("e", *atom(depth+1)))]
        value = _math_node("t")
        value.text = symbols.get(current,current)
        return [_math_node("r",value)]

    def row(depth):
        result = []
        while token and token != "}":
            base = atom(depth)
            while token in ("^","_"):
                tag, part = ("sSup","sup") if pop()=="^" else ("sSub","sub")
                base = [_math_node(tag, _math_node("e",*base), _math_node(part,*atom(depth+1)))]
            result.extend(base)
        return result

    result = row(0)
    if token:
        raise ValueError
    return _math_node("oMath", *result)


def add_homework_text(paragraph, text):
    for part in re.split(r"(\$[^$\n]+\$)", text):
        if len(part) >= 3 and part.startswith("$") and part.endswith("$"):
            try:
                paragraph._p.append(_equation(part[1:-1]))
                continue
            except ValueError:
                pass
        if part:
            paragraph.add_run(part)
    return paragraph


def figure_reader(db, settings):
    from app.core.errors import BadRequest
    from app.domain import state
    from app.domain.teaching import homework_figures

    def read(key):
        who = state.identity(db, settings)
        png = homework_figures.get_local(db, (who["school_code"], who["account"]), key)
        if png is None:
            raise BadRequest("该配图无法读取，请在教师账号中重新选择这道题。")
        return png
    return read


def build_docx(delivery: dict) -> tuple[bytes, str]:
    from docx import Document
    from docx.shared import Pt
    document = Document()
    style = document.styles["Normal"]
    style.font.name = "Microsoft YaHei"
    style.font.size = Pt(11)
    document.add_heading(str(delivery.get("title") or "作业"), level=1)
    meta = "班级：{0}    学科：{1}    范围：{2}".format(
        delivery.get("class_name") or "—",
        delivery.get("subject") or "—",
        delivery.get("scope") or "—",
    )
    document.add_paragraph(meta)
    document.add_paragraph("请完成以下题目；完成后拍照发给班主任。")
    if delivery.get("extra_scope"):
        document.add_paragraph("教师补充作业范围：" + str(delivery.get("extra_scope")))
    for question in delivery.get("questions") or []:
        stem = str(question.get("stem") or "").strip()
        if not stem:
            continue
        exam = delivery.get("document_kind") == "exam" or delivery.get("title") == "试卷"
        points = f"（{question['score']:g} 分）" if exam and isinstance(question.get("score"),(int,float)) else ""
        add_homework_text(document.add_paragraph(), f"{question.get('no')}. {points}{stem}")
        if question.get("figure_id"):
            # Fit within the printable page while preserving the original aspect ratio.
            from docx.shared import Inches
            png = delivery["read_figure"](question["figure_id"])
            shape = document.add_picture(io.BytesIO(png))
            scale = min(1, Inches(6)/shape.width, Inches(4.5)/shape.height)
            shape.width, shape.height = round(shape.width*scale), round(shape.height*scale)
    buffer = io.BytesIO()
    document.save(buffer)
    subject = str(delivery.get("subject") or "作业")
    scope = str(delivery.get("scope") or "").strip()
    filename = (("试卷_" if delivery.get("document_kind")=="exam" or delivery.get("title")=="试卷" else "作业_") + subject + "_" + scope).strip("_")[:80] + ".docx"
    return buffer.getvalue(), filename
