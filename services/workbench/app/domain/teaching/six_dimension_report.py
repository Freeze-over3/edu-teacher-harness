"""六维学情报告：作者只生成 ODT，最终 .docx 由 DSH 自带 LibreOffice 转换。

不使用 python-docx，也不自建 Word 库；转换调用 `@deepseek-ai/libreoffice-kit`。
"""

from __future__ import annotations

import subprocess
import tempfile
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from app.core.errors import AppError


def _p(text: str, style: str = "") -> str:
    attr = f' text:style-name="{style}"' if style else ""
    return f"<text:p{attr}>{escape(str(text))}</text:p>"


def _h(text: str, level: int = 1) -> str:
    return f'<text:h text:outline-level="{level}">{escape(str(text))}</text:h>'


def _table(rows: list[list[str]], widths: list[str] | None = None) -> str:
    if not rows:
        return ""
    # ODT 表格必须显式给出列定义，否则 LibreOffice 只保留每行第一格（实测会丢整张表的数据）。
    column_count = max(len(row) for row in rows) or 1
    if widths:
        columns = "<table:table-column " + " ".join(f'table:style-name="{name}"' for name in widths[:column_count]) + "/>"
    else:
        columns = "<table:table-column/>" * column_count
    body = []
    for row in rows:
        padded = list(row) + [""] * (column_count - len(row))
        cells = "".join(
            '<table:table-cell table:style-name="tbl-cell" office:value-type="string">' + _p(cell) + "</table:table-cell>"
            for cell in padded
        )
        body.append(f"<table:table-row>{cells}</table:table-row>")
    return f"<table:table>{columns}{''.join(body)}</table:table>"


def _dimension_value(item: dict) -> str:
    """D6 出风险等级不出分；其余维度缺数据标未计算。"""
    if item.get("key") == "D6":
        level = (item.get("detail") or {}).get("risk_level")
        return f"风险等级：{level}" if level else "未计算"
    return "未计算" if item.get("value") is None else str(item["value"])


def _describe(name: str, value) -> str | None:
    if value is None:
        return None
    score = float(value)
    if score >= 85:
        return f"{name}较扎实（{score:.0f} 分）"
    if score >= 75:
        return f"{name}处于中等偏上（{score:.0f} 分）"
    if score >= 60:
        return f"{name}处于中等水平（{score:.0f} 分）"
    return f"{name}偏弱（{score:.0f} 分）"


def _suspect(weakest: dict | None) -> tuple[str, str]:
    """把最弱的一项映射到错因四类，供教师复核。"""
    mapping = {
        "D1": ("概念性", "最薄弱的一项是知识掌握，常见于概念没有建立或前置知识有缺口"),
        "D2": ("程序性", "最薄弱的一项是认知与能力，常见于方法对但步骤不完整、迁移不熟练"),
        "D3": ("时间不足", "最薄弱的一项是学业表现与趋势，常见于作答速度、取舍策略或近期状态波动"),
        "D4": ("习惯性失误", "最薄弱的一项是学习行为与投入，常见于审题、订正闭环或作业提交不稳定"),
        "D5": ("方法性", "最薄弱的一项是情意态度，常见于投入方式与持续性不足"),
    }
    key = str((weakest or {}).get("key") or "")
    return mapping.get(key, ("待观察", "当前数据不足以判断主要错因"))


def _content(report: dict, *, student_name: str, class_name: str, month: str) -> str:
    dimensions = report.get("dimensions") or []
    scored = [d for d in dimensions if d.get("value") is not None and str(d.get("key")) != "D6"]
    weakest = report.get("weakest") or (min(scored, key=lambda d: float(d["value"])) if scored else None)
    strongest = max(scored, key=lambda d: float(d["value"])) if scored else None
    attempts = report.get("attempts", 0)

    parts = [
        _h("学生个体学情分析报告", 1),
        _p("本报告为 AI 辅助分析初稿，须经教师复核确认后方可用于教学决策。"),
        _p(f"学生：{student_name or '—'}    班级：{class_name or '—'}    周期：{month or '—'}"),
        _h("一、个体画像", 2),
        _p(f"本周期共记录 {attempts} 次作答，数据来自本机已授权的作业、成绩与课堂记录。"),
    ]
    lines = []
    for item in dimensions:
        if str(item.get("key")) == "D6":
            continue
        name = str(item.get("name") or "")
        desc = _describe(name, item.get("value"))
        lines.append(desc if desc else f"{name}本周期暂无可用记录")
    if lines:
        parts.append(_p("；".join(lines) + "。"))

    parts.append(_h("二、错因诊断（疑似）", 2))
    kind, basis = _suspect(weakest)
    if weakest:
        parts.append(_p(f"疑似错因：{kind}。依据：{basis}（当前 {weakest.get('name', '')} {weakest.get('value', '')} 分为最低一项）。"))
        parts.append(_p("教师确认：□同意　□修正　□推翻"))
    else:
        parts.append(_p("本周期数据不足，暂不做错因判断。"))

    parts.append(_h("三、优势与保护因素", 2))
    if strongest:
        parts.append(_p(f"{_describe(str(strongest.get('name') or ''), strongest.get('value'))}，可作为带动薄弱项的教学抓手，把这部分的方法迁移到最弱的一项。"))
    else:
        parts.append(_p("本周期尚未形成稳定的优势项。"))
    parts.append(_p("保护性因素（兴趣、支持关系、目标感）请教师结合课堂观察补充。"))

    parts.append(_h("四、个别化建议", 2))
    if weakest:
        parts.append(_p(f"1. 针对{weakest.get('name', '')}：把任务拆成 2–3 步示范，配 3–5 道同类变式；在课堂或作业环节完成，1–2 周内复测，复测正确率达到 70% 为达成。"))
        parts.append(_p("2. 每节课留一个具体反馈点（例如这一次的思路比上一次完整），以学生实际作答变化为验收，不公开排名。"))
    else:
        parts.append(_p("待数据补齐后再给出针对性建议。"))

    parts.append(_h("五、需要留意的信号", 2))
    risk = None
    for item in dimensions:
        if str(item.get("key")) == "D6":
            risk = (item.get("detail") or {}).get("risk_level")
    if risk and str(risk) not in ("无", "None", ""):
        parts.append(_p(f"本周期出现需留意的信号（{risk}）。仅作提示，不作定性。"))
    else:
        parts.append(_p("本周期未见明显风险信号，继续保持观察。"))

    parts.append(_h("六、与家长/学生沟通的建议话术", 2))
    focus = weakest.get("name", "最近的学习") if weakest else "最近的学习"
    parts.append(_p(f"可以这样说：“这次我们先看{focus}这一块，把步骤再过一遍，下一次只比这一次进步一点就很好。”"))
    parts.append(_p("不要用“粗心”“基础差”之类的概括，把问题具体到哪一步、哪一类题。"))
    return "".join(parts)


def _odt(report: dict, *, student_name: str, class_name: str, month: str, body_content: str | None = None) -> bytes:
    body = body_content if body_content is not None else _content(report, student_name=student_name, class_name=class_name, month=month)
    # 表格单元格加细边框：老师打印/投屏时能看清行列表格，不依赖外部模板。
    styles = (
        '<office:automatic-styles>'
        '<style:style style:name="tbl-cell" style:family="table-cell">'
        '<style:table-cell-properties fo:border="0.5pt solid #9a9a9a" fo:padding="0.08cm"/>'
        '</style:style>'
        '</office:automatic-styles>'
    )
    content = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
        'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
        'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
        'xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" '
        'xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0" office:version="1.2">'
        + styles +
        "<office:body><office:text>" + body + "</office:text></office:body></office:document-content>"
    )
    manifest = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2">'
        '<manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.text"/>'
        '<manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>'
        "</manifest:manifest>"
    )
    import io

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(zipfile.ZipInfo("mimetype"), "application/vnd.oasis.opendocument.text", compress_type=zipfile.ZIP_STORED)
        archive.writestr("content.xml", content, compress_type=zipfile.ZIP_DEFLATED)
        archive.writestr("META-INF/manifest.xml", manifest, compress_type=zipfile.ZIP_DEFLATED)
    return buffer.getvalue()


def _to_docx(odt_bytes: bytes) -> bytes:
    from app.domain.lesson_prep.preview_pdf import _find_cli, find_node

    cli = _find_cli(Path(__file__).resolve())
    node = find_node()
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "report.odt"
        target = Path(folder) / "report.docx"
        source.write_bytes(odt_bytes)
        completed = subprocess.run(
            [node, str(cli), "convert", "--input", str(source), "--output", str(target)],
            capture_output=True, text=True, timeout=180,
        )
        if completed.returncode != 0 or not target.is_file():
            detail = (completed.stderr or completed.stdout or "").strip()[-300:]
            raise AppError(500, "report_docx_failed", "生成 Word 报告失败：" + (detail or "未知错误"))
        return target.read_bytes()


def build(report: dict, *, student_name: str, class_name: str, month: str) -> tuple[bytes, str]:
    payload = _to_docx(_odt(report, student_name=student_name, class_name=class_name, month=month))
    filename = "学生个体学情分析报告_{0}.docx".format((month or "本期").replace("-", ""))
    return payload, filename



def _class_content(report: dict, *, class_name: str, month: str) -> str:
    structure = report.get("class_structure") or {}
    focus = report.get("focus_counts") or {}
    knowledge = report.get("knowledge_points") or []
    weakest = knowledge[0] if knowledge else None
    parts = [
        _h("班级学情分析报告", 1),
        _p(f"班级：{class_name or '—'}    周期：{month or '—'}"),
        _p("本报告为 AI 辅助分析初稿，须经教师复核确认后方可用于教学决策。"),
        _h("一、一屏结论", 2),
    ]
    if structure:
        parts.append(_p(f"本班 {structure.get('count', 0)} 人，最近一次成绩均分 {structure.get('mean', '—')}，标准差 {structure.get('std', '—')}；需重点关注 {focus.get('attention_total', 0)} 人。"))
    else:
        parts.append(_p("当前班级结构数据不足，先看六维维度与数据门禁。"))
    if weakest:
        parts.append(_p(f"当前最薄弱知识点：{weakest.get('kp', '—')}（掌握度 {weakest.get('mastery', '—')}%），建议作为下一阶段课堂补救的优先项。"))
    parts.append(_h("二、班级结构", 2))
    parts.append(_table([
        ["人数", "均分", "标准差", "考试周期"],
        [str(structure.get("count", "—")), str(structure.get("mean", "—")), str(structure.get("std", "—")), str(structure.get("exam_on", "—"))],
    ]))
    parts.append(_p("均分只描述整体位置，标准差用于判断班级分化程度；两者需要一起看。"))
    parts.append(_h("三、六维维度", 2))
    parts.append(_table([["维度", "得分", "置信度", "说明"]] + [
        [f"{item.get('key', '')} {item.get('name', '')}", _dimension_value(item), f"{round(float(item.get('conf') or 0) * 100)}%", str(item.get('note') or "")]
        for item in report.get("dimensions", [])
    ]))
    parts.append(_h("四、共性短板", 2))
    if knowledge:
        for item in knowledge[:5]:
            parts.append(_p(f"· {item.get('kp', '—')}：掌握度 {item.get('mastery', '—')}%"))
    else:
        parts.append(_p("知识点数据不足，暂不判定共性短板。"))
    parts.append(_p("共性 vs 分化：当前数据只支持班级聚合，不输出学生个人明细；分层补救由教师在掌握名单规模后决定。"))
    parts.append(_h("五、重点关注规模", 2))
    parts.append(_table([
        ["需重点关注", "距及格线", "距优秀线", "低分"],
        [str(focus.get("attention_total", 0)), str(focus.get("pass_near", 0)), str(focus.get("excellent_near", 0)), str(focus.get("low", 0))],
    ]))
    parts.append(_p("只给人数与占比入口，不点名、不公开排名。"))
    parts.append(_h("六、优势与保护因素", 2))
    parts.append(_p("本报告只基于结构性数据，优势板块与保护因素需要教师结合课堂观察补充；不要只报问题。"))
    parts.append(_h("七、干预建议", 2))
    if weakest:
        parts.append(_p(f"针对「{weakest.get('kp', '')}」：课堂补一个最小示范 → 同类变式练习 → 1–2 周内用 3–5 道题复测。"))
        parts.append(_p("环节：课堂 / 作业 / 个别辅导；负责人：任课教师；达标判据：复测正确率达到 70% 或学生作答出现可观察改进。"))
    else:
        parts.append(_p("待知识点数据补齐后再生成针对性建议。"))
    parts.append(_h("八、数据门禁与局限", 2))
    parts.append(_table([["条件", "状态"]] + [[str(gate.get("label", "")), "通过" if gate.get("ok") else "未通过"] for gate in report.get("gates", [])]))
    for item in report.get("limitations", []):
        parts.append(_p("· " + str(item)))
    return "".join(parts)


def build_class(report: dict, *, class_name: str, month: str) -> tuple[bytes, str]:
    body = _class_content(report, class_name=class_name, month=month)
    payload = _to_docx(_odt(report, student_name="", class_name=class_name, month=month, body_content=body))
    filename = "班级学情分析报告_{0}.docx".format((month or "本期").replace("-", ""))
    return payload, filename
