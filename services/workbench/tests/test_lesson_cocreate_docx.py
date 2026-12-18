"""备课共创：生成的教案文件结尾干净，每个教学环节都带时间估计。"""

from __future__ import annotations

import json
import re

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

from app.domain.teaching import lesson_cocreate

MINUTES_PATTERN = re.compile(r"预计用时：(\d+) 分钟")


def _install_fake_llm(monkeypatch):
    def fake(settings, system, prompt, max_tokens=1600):
        if "请从下列文章类型" in prompt:
            return "叙事类现代文"
        if "当前环节" in prompt:
            return json.dumps([
                {"text": "这个环节要让学生完成什么动作？", "options": ["先说出依据", "圈出关键句"]},
            ], ensure_ascii=False)
        return "已完成。"

    monkeypatch.setattr(lesson_cocreate, "_llm_text", fake)


def _create(client, **extra):
    payload = {"topic": "背影", "subject": "语文", "grade": "八年级", "duration_min": 45, "layer": 1}
    payload.update(extra)
    response = client.post("/api/lesson-cocreate", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def _answer_and_draft(client, lesson, sid):
    section = next(item for item in lesson["sections"] if int(item["id"]) == int(sid))
    answered = client.post("/api/lesson-cocreate/" + lesson["id"] + "/answers", json={
        "question_id": section["questions"][0]["id"],
        "answer": "先承接前课。",
        "expected_revision": lesson["revision"],
    })
    assert answered.status_code == 200, answered.text
    drafted = client.post("/api/lesson-cocreate/" + lesson["id"] + "/sections/" + str(sid) + "/draft", json={
        "expected_revision": answered.json()["revision"],
    })
    assert drafted.status_code == 200, drafted.text
    return drafted.json()


def _draft_every_section(client, lesson):
    for _ in range(10):
        sid = int(lesson["meta"]["current_section"])
        lesson = _answer_and_draft(client, lesson, sid)
        if sid >= 9:
            break
        advanced = client.post("/api/lesson-cocreate/" + lesson["id"] + "/advance", json={
            "expected_revision": lesson["revision"],
        })
        assert advanced.status_code == 200, advanced.text
        lesson = advanced.json()
    return lesson


def _generate(client, lesson, override=True):
    response = client.post("/api/lesson-cocreate/" + lesson["id"] + "/generate", json={
        "override": override, "override_reason": "教案文件回归测试",
    })
    assert response.status_code == 200, response.text
    return response.json()["output"]["path"]


def _body_items(document):
    """正文顺序：段落与表格按文档里的真实先后返回。"""
    items = []
    for child in document.element.body.iterchildren():
        tag = child.tag.split("}")[-1]
        if tag == "p":
            items.append(("p", Paragraph(child, document)))
        elif tag == "tbl":
            items.append(("tbl", Table(child, document)))
    return items


def _unique_cells(row):
    cells = []
    seen = set()
    for cell in row.cells:
        key = id(cell._tc)
        if key in seen:
            continue
        seen.add(key)
        cells.append(cell)
    return cells


def _process_rows(table):
    """教学过程行：表头「教学环节」之后、板书设计之前。"""
    rows = []
    started = False
    for row in table.rows:
        cells = _unique_cells(row)
        label = cells[0].text if cells else ""
        if "教学环节" in label:
            started = True
            continue
        if not started:
            continue
        if any(word in label for word in ("板书", "作业", "反思")):
            break
        rows.append(cells)
    return rows


def _cell_text(table, label):
    for row in table.rows:
        cells = _unique_cells(row)
        if cells and cells[0].text.strip() == label:
            return cells[-1].text
    return ""


def test_generated_lesson_plan_keeps_template_without_added_title(client, monkeypatch):
    """默认模板没有标题段：不凭空加标题，正文以模板表格开头、表格收尾，末尾不留重复或占位内容。"""
    _install_fake_llm(monkeypatch)
    lesson = _draft_every_section(client, _create(client))
    document = Document(_generate(client, lesson))

    items = _body_items(document)
    assert items, "教案正文不能为空"
    kind, first = items[0]
    assert kind == "tbl", "默认模板没有标题段，正文应直接以模板表格开头"
    assert not any((paragraph.style.name or "").lower().startswith("title") for paragraph in document.paragraphs), "模板没有标题段时不要凭空新增 Title 段落"
    assert not any("《背影》教学设计" in (paragraph.text or "") for paragraph in document.paragraphs), "不要在模板外凭空生成教学设计大标题"

    table_index = 0
    tail = [item.text.strip() for item_kind, item in items[table_index + 1:] if item_kind == "p" and item.text.strip()]
    assert not tail, "教案表格之后不该再出现正文内容：%s" % tail

    table = first
    assert _cell_text(table, "教学反思") == "（课后补写）", "教学反思格子里不该留模板的空行"
    assert "（分钟）" not in " ".join(cell.text for row in table.rows for cell in row.cells), "模板的分钟占位符没填掉"


def test_draft_notice_stays_away_from_the_end_of_the_file(client, monkeypatch):
    """强制导出的复核提示写在正文最前面，不写进文件末尾。"""
    _install_fake_llm(monkeypatch)
    lesson = _create(client)
    document = Document(_generate(client, lesson))

    items = _body_items(document)
    texts = [item.text.strip() for item_kind, item in items if item_kind == "p"]
    notice = [text for text in texts if text.startswith("草稿导出")]
    assert notice, "硬门禁未通过时要写复核提示"
    assert texts.index(notice[0]) < next(index for index, (kind, _) in enumerate(items) if kind == "tbl"), "复核提示不能排在文件末尾"


def test_every_process_segment_has_time_estimate(client, monkeypatch):
    """每个教学环节都要写时间估计，各环节相加等于课时长度。"""
    _install_fake_llm(monkeypatch)
    lesson = _draft_every_section(client, _create(client))
    document = Document(_generate(client, lesson))
    table = document.tables[0]

    rows = _process_rows(table)
    assert rows, "教案里要有教学过程行"
    total = 0
    for cells in rows:
        label = cells[0].text
        match = MINUTES_PATTERN.search(label)
        assert match, "每个教学环节都要写时间估计：%r" % label
        total += int(match.group(1))
    assert total == 45, "各环节时间相加要等于课时长度，当前为 %d 分钟" % total


def test_process_segments_follow_lesson_duration(client, monkeypatch):
    """课时不是 45 分钟时，环节时间跟着缩放，合计仍然等于课时。"""
    _install_fake_llm(monkeypatch)
    lesson = _draft_every_section(client, _create(client, duration_min=40))
    document = Document(_generate(client, lesson))
    rows = _process_rows(document.tables[0])

    total = 0
    for cells in rows:
        match = MINUTES_PATTERN.search(cells[0].text)
        assert match, "每个教学环节都要写时间估计：%r" % cells[0].text
        total += int(match.group(1))
    assert total == 40, "各环节时间相加要等于课时长度，当前为 %d 分钟" % total


def test_process_row_count_follows_segment_count(client, monkeypatch):
    """教学过程的行数按环节数增减，不留模板的空行。"""
    _install_fake_llm(monkeypatch)
    lesson = _draft_every_section(client, _create(client))
    document = Document(_generate(client, lesson))
    table = document.tables[0]

    rows = _process_rows(table)
    assert len(rows) == len(lesson_cocreate.DEFAULT_PROCESS_SEGMENTS)
    for cells in rows:
        assert cells[0].text.strip(), "教学环节行不能是空的"
        assert cells[1].text.strip(), "教学环节的内容不能是空的"


def test_fewer_segments_keep_the_rest_of_the_table(client, monkeypatch):
    """环节比模板行数少时，多出来的模板行要删掉，表格后面的模块不能被清掉。"""

    def fake(settings, system, prompt, max_tokens=1600):
        if "请从下列文章类型" in prompt:
            return "叙事类现代文"
        if "当前环节" in prompt:
            return json.dumps([
                {"text": "这个环节要让学生完成什么动作？", "options": ["先说出依据"]},
            ], ensure_ascii=False)
        if "写作要求：" in prompt:
            return "导入（5 分钟）：抛情境或问题。\n\n探究（10 分钟）：学生动手摆。\n\n收束（5 分钟）：留一个问题。"
        return "已完成。"

    monkeypatch.setattr(lesson_cocreate, "_llm_text", fake)
    lesson = _create(client)
    for _ in range(10):
        sid = int(lesson["meta"]["current_section"])
        section = next(item for item in lesson["sections"] if int(item["id"]) == sid)
        answered = client.post("/api/lesson-cocreate/" + lesson["id"] + "/answers", json={
            "question_id": section["questions"][0]["id"],
            "answer": "先承接前课。",
            "expected_revision": lesson["revision"],
        })
        assert answered.status_code == 200, answered.text
        drafted = client.post("/api/lesson-cocreate/" + lesson["id"] + "/sections/" + str(sid) + "/draft", json={
            "use_ai": True,
            "expected_revision": answered.json()["revision"],
        })
        assert drafted.status_code == 200, drafted.text
        lesson = drafted.json()
        if sid >= 9:
            break
        advanced = client.post("/api/lesson-cocreate/" + lesson["id"] + "/advance", json={
            "expected_revision": lesson["revision"],
        })
        assert advanced.status_code == 200, advanced.text
        lesson = advanced.json()

    document = Document(_generate(client, lesson))
    table = document.tables[0]
    rows = _process_rows(table)
    assert len(rows) == 3, "教学过程行数要跟着环节数走，当前为 %d 行" % len(rows)
    for cells in rows:
        assert MINUTES_PATTERN.search(cells[0].text), "每个教学环节都要写时间估计：%r" % cells[0].text
    assert _cell_text(table, "板书设计").strip(), "板书设计不能被清掉"
    assert _cell_text(table, "作业设计").strip(), "作业设计不能被清掉"
    assert _cell_text(table, "教学反思").strip(), "教学反思不能被清掉"


def test_split_activity_evaluation_keeps_contingency_plan():
    activity, evaluation = lesson_cocreate._split_activity_evaluation(
        "学生独立圈画细节并写批注，教师巡视；评价方式为看每名学生是否圈出至少两处细节；全班卡住时退到只圈两个词。"
    )
    assert "全班卡住" in activity and "评价方式" not in activity
    assert evaluation == "看每名学生是否圈出至少两处细节" and "全班卡住" not in evaluation
    activity, evaluation = lesson_cocreate._split_activity_evaluation("教师巡视指导。评价：看学生能否说出依据，说不出的看图片。")
    assert activity == "教师巡视指导"
    assert "看学生能否说出依据" in evaluation
    activity, evaluation = lesson_cocreate._split_activity_evaluation("学生齐读课文。")
    assert activity == "学生齐读课文。" and evaluation == ""


def test_normalize_core_literacy_filters_unknown_and_marks_all_dimensions():
    dims = lesson_cocreate._core_literacy_dimensions("语文")
    assert lesson_cocreate._normalize_core_literacy("☑ 语言运用　☑ 思维能力　☑ 想象", dims) == "□ 文化自信　☑ 语言运用　☑ 思维能力　□ 审美创造"
    assert lesson_cocreate._normalize_core_literacy("随便写写", dims) == ""


def test_core_literacy_row_is_filled_with_checkbox_line(client, monkeypatch):
    _install_fake_llm(monkeypatch)
    lesson = _draft_every_section(client, _create(client))
    document = Document(_generate(client, lesson))
    text = _cell_text(document.tables[0], "对应核心素养")
    assert text.strip(), "对应核心素养行不能空白"
    for dim in ("文化自信", "语言运用", "思维能力", "审美创造"):
        assert dim in text
    assert text.startswith(("☑ ", "□ ")) and "　" in text


def test_process_evaluation_focus_is_per_segment_and_concise(client, monkeypatch):
    def fake(settings, system, prompt, max_tokens=1600):
        if "请从下列文章类型" in prompt:
            return "叙事类现代文"
        if "当前环节" in prompt:
            return json.dumps([
                {"text": "这个环节要让学生完成什么动作？", "options": ["先说出依据"]},
            ], ensure_ascii=False)
        if "按顺序的环节数组" in prompt:
            return json.dumps([
                {"name": "导入", "minutes": 5, "activity": "学生看图片猜课题，教师板书课题。", "evaluation": "看学生能否结合图片说出课题。"},
                {"name": "独处", "minutes": 20, "activity": "学生独立圈画母亲动作并写批注，教师巡视不说话。", "evaluation": "看每名学生是否圈出至少两处细节并批注有依据。"},
                {"name": "收束", "minutes": 20, "activity": "学生写一句我读懂了母亲的什么，教师组织分享。", "evaluation": "看学生能否写出结合细节的一句完整的话。"},
            ], ensure_ascii=False)
        return "已完成。"

    monkeypatch.setattr(lesson_cocreate, "_llm_text", fake)
    lesson = _create(client)
    for _ in range(10):
        sid = int(lesson["meta"]["current_section"])
        section = next(item for item in lesson["sections"] if int(item["id"]) == sid)
        answered = client.post("/api/lesson-cocreate/" + lesson["id"] + "/answers", json={
            "question_id": section["questions"][0]["id"],
            "answer": "学生先独立圈画，再同桌互说依据。",
            "expected_revision": lesson["revision"],
        })
        assert answered.status_code == 200, answered.text
        drafted = client.post("/api/lesson-cocreate/" + lesson["id"] + "/sections/" + str(sid) + "/draft", json={
            "use_ai": True,
            "expected_revision": answered.json()["revision"],
        })
        assert drafted.status_code == 200, drafted.text
        lesson = drafted.json()
        if sid >= 9:
            break
        advanced = client.post("/api/lesson-cocreate/" + lesson["id"] + "/advance", json={
            "expected_revision": lesson["revision"],
        })
        assert advanced.status_code == 200, advanced.text
        lesson = advanced.json()

    document = Document(_generate(client, lesson))
    rows = _process_rows(document.tables[0])
    assert len(rows) == 3
    evaluations = [cells[-1].text for cells in rows]
    assert all(text.strip() for text in evaluations), "每个教学环节都要有评价关注点"
    assert "看学生能否结合图片说出课题" in evaluations[0]
    assert "看每名学生是否圈出至少两处细节" in evaluations[1]
    assert "看学生能否写出结合细节的一句完整的话" in evaluations[2]
    assert all(len(text) <= 60 for text in evaluations), "评价关注点要短，不能撑高单元格：%s" % evaluations
    assert "看学生能否结合图片说出课题" not in rows[0][1].text
    assert "评价关注点" not in rows[1][1].text
