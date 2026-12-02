from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(r"E:\MSfuture\edu-harness")
OUT = ROOT / "data" / "学情分析"
OUT.mkdir(parents=True, exist_ok=True)

report = json.loads((ROOT / "data" / "sixdim-report.json").read_text(encoding="utf-8"))
dims = {item["key"]: item for item in report["dimensions"]}


def setup(document: Document) -> None:
    style = document.styles["Normal"]
    style.font.name = "Microsoft YaHei"
    style.font.size = Pt(10.5)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    for section in document.sections:
        section.top_margin = Cm(2.2)
        section.bottom_margin = Cm(2.2)
        section.left_margin = Cm(2.4)
        section.right_margin = Cm(2.4)


def heading(document: Document, text: str, level: int = 1) -> None:
    paragraph = document.add_heading(text, level=level)
    for run in paragraph.runs:
        run.font.name = "Microsoft YaHei"
        run._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")


def bullet(document: Document, text: str) -> None:
    paragraph = document.add_paragraph(text, style="List Bullet")
    for run in paragraph.runs:
        run.font.name = "Microsoft YaHei"
        run._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")


def table(document: Document, headers: list[str], rows: list[list[str]]) -> None:
    grid = document.add_table(rows=1, cols=len(headers))
    grid.style = "Light Grid Accent 1"
    for index, text in enumerate(headers):
        cell = grid.rows[0].cells[index]
        cell.text = text
        for run in cell.paragraphs[0].runs:
            run.bold = True
            run.font.size = Pt(9)
    for row in rows:
        cells = grid.add_row().cells
        for index, text in enumerate(row):
            cells[index].text = str(text)
            for run in cells[index].paragraphs[0].runs:
                run.font.size = Pt(9)
    document.add_paragraph()


def cover(document: Document, title: str, subtitle: str) -> None:
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(title)
    run.bold = True
    run.font.size = Pt(20)
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(subtitle)
    run.font.size = Pt(10)
    run.font.color.rgb = RGBColor(0x60, 0x60, 0x60)
    document.add_paragraph()


# ============ 文档一：模拟数据说明 ============
doc = Document()
setup(doc)
cover(
    doc,
    "学情分析模拟数据说明",
    "测试对象：五年级（1）班 陈子涵　｜　用途：验证六维分析完整链路",
)

heading(doc, "一、这次模拟了什么")
doc.add_paragraph(
    "在教师工作台本机数据库中，为五年级（1）班陈子涵写入一学期的模拟学习记录，"
    "然后调用六维分析模块生成报告。目的是区分：哪些数据在真实使用中由系统自动产生，"
    "哪些需要教师补充录入。"
)

heading(doc, "二、自动产生的数据（真实使用时不需要教师手工填）")
table(
    doc,
    ["数据", "模拟量", "真实系统来源", "用途"],
    [
        ["作答明细 attempts", "30 条", "作业批改确认后自动写入", "D1 知识掌握、D2 能力素养、D3 难度结构"],
        ["知识点标签", "6 个", "题目自带知识点", "按知识点聚合掌握度"],
        ["难度", "1/2/3 三档", "题目难度", "D1 加权、D3 难度结构"],
        ["Bloom 认知层次", "1–6", "出题时自动标注 / 教师抽审", "D2 认知层次得分"],
        ["SOLO 层级", "0–4", "主观题自动标注", "D2 主观题结构得分"],
        ["情境类型", "常规/新情境", "出题时自动标注", "D2 迁移比"],
        ["对错与得分", "30 条", "作业批改", "掌握度、正确率"],
        ["作答时间", "30 条", "作业提交时间", "有效作答剔除、时间衰减"],
    ],
)
doc.add_paragraph(
    "说明：这次为了测试，attempts 直接写入数据库；真实系统中由‘作业批改 → 确认成绩’自动落库，"
    "教师不需要逐题录入。"
)

heading(doc, "三、教师手动补充的数据（真实使用时需要录入或导入）")
table(
    doc,
    ["数据", "模拟量", "录入位置", "用途"],
    [
        ["单元测验成绩", "6 次", "学情分析卡片 → 补充数据 → 导入成绩", "D3 趋势、稳定性、目标达成"],
        ["学习行为", "12 天", "学情分析卡片 → 补充数据 → 记录行为", "D4 时间投入、订正、任务、回顾"],
        ["情意量表", "4 类，α=0.82", "学情分析卡片 → 量表", "D5 自我效能、归因、思维、焦虑"],
        ["班级目标分", "85", "学情分析卡片 → 目标分", "D3 目标达成率"],
        ["知识点前置关系", "4 条", "学情分析卡片 → 前置关系", "D1 前置缺口 G"],
        ["历史六维快照", "4 期", "每期报告后点‘保存本期快照’", "D6 发展趋势"],
    ],
)
doc.add_paragraph(
    "其中成绩、行为、量表、目标分都是教师侧数据；前置关系可由教研组配置；"
    "快照是系统按周期保存，不需要教师填分数。"
)

heading(doc, "四、生成结果")
rows = []
for key in ("D1", "D2", "D3", "D4", "D5", "D6"):
    item = dims[key]
    rows.append([
        f"{key} {item['name']}",
        "未计算" if item["value"] is None else f"{item['value']:.1f}",
        f"{item['conf'] * 100:.0f}%",
        item.get("note") or "—",
    ])
table(doc, ["维度", "得分", "置信度", "备注"], rows)
doc.add_paragraph(
    f"本次最弱维度：{report['weakest']['name']}（{report['weakest']['value']:.1f} 分）。"
    "注意：六维报告是班级聚合视图，不输出学生排名或个人总分；本次班里只放入了陈子涵的作答，"
    "因此结果可理解为该生的学习画像。"
)

heading(doc, "五、门禁与限制")
for gate in report["gates"]:
    bullet(doc, f"{gate['label']}：{'通过' if gate['ok'] else '未通过'}")
for reason in report["reasons"]:
    bullet(doc, "未计算原因：" + reason)
bullet(doc, "D3 无年级常模，趋势用班内标准化替代；")
bullet(doc, "D6 置信度为 0，因为历史快照是模拟值，真实系统需要长期积累；")
bullet(doc, "D5 需要监护人授权；本次仅验证算法，未表示已取得授权。")

heading(doc, "六、复现方式")
bullet(doc, "数据脚本：scripts/seed_sixdim_simulation.py")
bullet(doc, "报告接口：GET /api/analysis/classes/{class_id}/six-dimension")
bullet(doc, "报告文件：data/sixdim-report.json")
bullet(doc, "界面上：班级育人 → 学情分析（六维）→ 生成六维报告")
doc.save(OUT / "01_学情分析模拟数据说明.docx")

# ============ 文档二：模块设计说明 ============
doc = Document()
setup(doc)
cover(
    doc,
    "学情分析模块设计说明",
    "位置、场景、数据流与使用方式　｜　一页看懂六维学情",
)

heading(doc, "一、它在哪里")
doc.add_paragraph("教师工作台 → 班级育人 → 选择班级 → 学情分析（六维）卡片。")
table(
    doc,
    ["界面区域", "功能"],
    [
        ["生成六维报告", "按当前数据计算 D1–D6，缺数据不出分"],
        ["保存本期快照", "把本期结果存入历史，供 D6 使用"],
        ["补充数据", "成绩导入、学习行为、量表、目标分、前置关系"],
        ["未计算原因 / 门禁", "告诉老师缺什么，不编造分数"],
        ["班级育人", "同时保留观察记录、沟通记录、跟进卡"],
    ],
)

heading(doc, "二、什么时候用")
table(
    doc,
    ["场景", "用途"],
    [
        ["开学 / 单元结束", "看班级整体掌握与最弱维度，调整教学"],
        ["期中 / 期末", "看趋势与稳定性，准备家长会"],
        ["个别学生跟进", "结合班级育人的观察记录做干预"],
        ["教研组复盘", "对比知识点与能力维度，改进作业设计"],
    ],
)

heading(doc, "三、数据怎么流动")
table(
    doc,
    ["来源", "落库", "计算", "输出"],
    [
        ["作业批改确认", "analysis_attempts", "D1 / D2 / D3 难度结构", "六维报告"],
        ["教师导入成绩", "analysis_exams", "D3 趋势、稳定性、目标达成", "六维报告"],
        ["教师记录行为", "analysis_behaviors", "D4 时间、订正、任务、回顾", "六维报告"],
        ["教师录入量表", "analysis_surveys", "D5 效能、归因、思维、焦虑", "六维报告"],
        ["目标分 / 前置关系", "analysis_targets / kp_graph", "D3 目标、D1 前置缺口", "六维报告"],
        ["保存快照", "analysis_snapshots", "D6 趋势", "下一期报告"],
    ],
)
doc.add_paragraph(
    "关键原则：作业批改是主数据源；教师只补系统拿不到的数据；任何缺数据的维度都显示未计算，"
    "不填默认分。"
)

heading(doc, "四、六个维度一句话")
table(
    doc,
    ["维度", "回答的问题", "主要数据"],
    [
        ["D1 知识掌握", "知识点会不会，前置缺口大不大", "作答 + 知识点 + 前置关系"],
        ["D2 能力素养", "是记不住，还是不会用、不会迁移", "Bloom、SOLO、情境"],
        ["D3 学业表现", "成绩趋势稳不稳，离目标多远", "6 次测验、难度结构、目标分"],
        ["D4 学习行为", "时间、订正、任务、回顾是否到位", "行为记录"],
        ["D5 情意态度", "效能、归因、思维、焦虑如何", "α≥0.7 的量表"],
        ["D6 发展趋势", "近几期在变好还是变差", "历史快照"],
    ],
)

heading(doc, "五、老师怎么用（5 步）")
bullet(doc, "1. 作业批改后确认成绩，系统自动写入作答明细；")
bullet(doc, "2. 在学情分析卡片导入本班测验成绩；")
bullet(doc, "3. 录入学习行为、量表、目标分；")
bullet(doc, "4. 点‘生成六维报告’，看最弱维度与未计算原因；")
bullet(doc, "5. 点‘保存本期快照’，为下次趋势分析积累数据。")

heading(doc, "六、边界与注意")
bullet(doc, "只输出班级聚合，不输出个人排名、不贴标签；")
bullet(doc, "背景变量（家庭、睡眠、班级氛围）永不打分；")
bullet(doc, "D5 需要监护人授权；D2 依赖题目标注质量；")
bullet(doc, "D3 没有年级常模时用班内标准化，结论只作校内参考；")
bullet(doc, "报告与教案里的‘学情分析’是两条线：教案侧是知识点导向，六维报告是独立量化。")

doc.save(OUT / "02_学情分析模块设计说明.docx")
print("saved", OUT)
