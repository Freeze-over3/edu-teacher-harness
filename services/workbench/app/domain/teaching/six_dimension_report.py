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
    columns = ""
    if widths:
        columns = "<table:table-column " + " ".join(f'table:style-name="{name}"' for name in widths) + "/>"
    body = []
    for row in rows:
        cells = "".join(
            '<table:table-cell office:value-type="string">' + _p(cell) + "</table:table-cell>"
            for cell in row
        )
        body.append(f"<table:table-row>{cells}</table:table-row>")
    return f"<table:table>{columns}{''.join(body)}</table:table>"


def _dimension_value(item: dict) -> str:
    """D6 出风险等级不出分；其余维度缺数据标未计算。"""
    if item.get("key") == "D6":
        level = (item.get("detail") or {}).get("risk_level")
        return f"风险等级：{level}" if level else "未计算"
    return "未计算" if item.get("value") is None else str(item["value"])


def _content(report: dict, *, student_name: str, class_name: str, month: str) -> str:
    title = "六维学情分析报告"
    parts = [
        _h(title, 1),
        _p(f"学生：{student_name or '—'}    班级：{class_name or '—'}    周期：{month or '—'}"),
        _h("一、基本信息", 2),
        _table([
            ["报告类型", "学生个人六维学情分析"],
            ["学生 / 班级", f"{student_name or '—'} / {class_name or '—'}"],
            ["统计周期", month or "—"],
            ["计算标准", "《学情分析六维量化规格》"],
            ["数据范围", "仅本机已授权的作业、成绩、行为与量表数据"],
        ]),
        _h("二、数据来源与统计口径", 2),
        _p(f"作答数：{report.get('attempts', 0)}；置信度：{round(float(report.get('conf') or 0) * 100)}%；"
           f"有效用时校验：{'已执行' if report.get('valid_time_checked') else '未执行'}。"),
        _p("缺数据的维度不出分，不填默认分；背景变量不打分；不输出单一总分与排名。"),
        _h("三、六维得分表", 2),
    _table([["维度", "得分", "置信度", "说明"]] + [
        [f"{item.get('key', '')} {item.get('name', '')}",
         _dimension_value(item),
         f"{round(float(item.get('conf') or 0) * 100)}%",
         str(item.get("note") or "")]
        for item in report.get("dimensions", [])
    ]),
        _h("四、强弱项与归因", 2),
    ]
    weakest = report.get("weakest")
    if weakest:
        parts.append(_p(f"当前最弱维度：{weakest.get('name', '')}（{weakest.get('value', '')} 分）。"))
    else:
        parts.append(_p("数据不足，暂不判定最弱维度。"))
    dimensions = report.get("dimensions") or []
    scored = [d for d in dimensions if d.get("value") is not None and d.get("key") != "D6"]
    strongest = max(scored, key=lambda d: d["value"]) if scored else None
    if strongest and (weakest is None or strongest["key"] != weakest["key"]):
        parts.append(_p(f"相对优势维度：{strongest.get('name', '')}（{strongest.get('value', '')} 分），可作为教学抓手与正向反馈锚点。"))
    parts.append(_p("保护性因素（兴趣、支持关系、目标感）请教师补充观察记录，不参与打分。"))
    reasons = report.get("reasons") or []
    if reasons:
        for reason in reasons:
            parts.append(_p("· " + str(reason)))
    parts.append(_p("归因仅依据已记录的作答、错题、行为与量表事实，不贴标签、不做能力定性。"))

    parts.append(_h("五、干预建议（带落地槽位）", 2))
    if weakest:
        parts.append(_p(f"针对「{weakest.get('name', '')}」（{weakest.get('value', '')} 分）："))
        parts.append(_p("· 动作：降低任务难度并给出示范 → 同类变式练习 → 3–5 道题复测"))
        parts.append(_p("· 环节：课堂 / 作业 / 个别辅导（由教师择一）"))
        parts.append(_p("· 重测时点：1–2 周内"))
        parts.append(_p("· 达标判据：复测正确率 ≥ 70%，或以学生实际作答变化为验收，不以外部分数排名评价"))
    else:
        parts.append(_p("待数据补齐后再生成针对性建议。"))
    parts.append(_p("背景变量只作为解释上下文，不参与打分。"))

    parts.append(_h("六、未计算维度与原因", 2))
    if reasons:
        for reason in reasons:
            parts.append(_p("· " + str(reason)))
    else:
        parts.append(_p("无。"))

    parts.append(_h("七、启用闸门核对", 2))
    parts.append(_table([["条件", "状态"]] + [
        [str(gate.get("label", "")), "通过" if gate.get("ok") else "未通过"]
        for gate in report.get("gates", [])
    ]))

    parts.append(_h("八、合规与红线", 2))
    for line in [
        "学生个人数据仅在本机使用，不用于排名、评优、公开比较或标签化。",
        "教案第 4 行「学情分析」针对本课知识点独立撰写，与本报告六维结果无关联。",
        "背景变量永不打分；报告不输出可识别个人的明细给无关方。",
        "不提供拍照搜题直接出答案功能；只做诊断、反馈与教学建议。",
    ]:
        parts.append(_p("· " + line))

    parts.append(_h("九、局限与待核对项", 2))
    for item in report.get("limitations", []):
        parts.append(_p("· " + str(item)))
    return "".join(parts)


def _odt(report: dict, *, student_name: str, class_name: str, month: str, body_content: str | None = None) -> bytes:
    body = body_content if body_content is not None else _content(report, student_name=student_name, class_name=class_name, month=month)
    content = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
        'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
        'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" office:version="1.2">'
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
    from app.domain.lesson_prep.preview_pdf import _find_cli

    cli = _find_cli(Path(__file__).resolve())
    node = "node"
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
    filename = "六维学情报告_{0}_{1}.docx".format(student_name or "学生", month or "本期")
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
    filename = "班级学情报告_{0}_{1}.docx".format(class_name or "班级", month or "本期")
    return payload, filename
