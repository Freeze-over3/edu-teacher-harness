"""教案 P0/P1：技能注入、初稿提示与门禁、兜底占位、课件校验与构建流水线。"""

from __future__ import annotations

import io
import json
import re
from pathlib import Path

import pytest

from app.domain.teaching import lesson_cocreate


def _state_with_sections():
    presets = [
        {"key": "topic", "label": "课题", "value": "背影"},
        {"key": "standard", "label": "课标依据", "value": "能结合上下文理解词句含义，体会人物情感"},
        {"key": "unit_element", "label": "单元语文要素", "value": "学习描写人物的方法"},
        {"key": "textbook", "label": "教材版本", "value": "统编版"},
    ]
    sections = []
    for sid in range(1, 12):
        status = "auto" if sid in (1, 2) else ("skipped" if sid == 3 else "locked")
        sections.append(lesson_cocreate._section(sid, status))
    return {
        "id": "lsn_unit", "meta": {"topic": "背影", "grade": "八年级", "subject": "语文", "lesson_type": "新授", "duration_min": 45, "course_type": "叙事类现代文"},
        "presets": presets, "sections": sections, "chat": [], "checks": [], "status": "drafting",
    }


def test_ai_draft_prompt_injects_presets_material_and_budget(client, monkeypatch):
    captured = []

    def fake(settings, system, prompt, max_tokens=1600):
        captured.append({"system": system, "prompt": prompt, "max_tokens": max_tokens})
        if "当前环节" in prompt:
            return json.dumps([
                {"text": "本班学生最容易卡在哪一步？", "options": ["能圈出动词但说不出处境", "读不懂情节"]},
                {"text": "本课在单元中承担什么位置？", "options": ["方法迁移", "独立成篇"]},
            ], ensure_ascii=False)
        if "写作要求：" in prompt:
            return "**第一段**\n学生能圈出父亲买橘子的三处动作细节，并说出父亲当时的处境。\n\n【教学重点】\n教师只追问依据在哪一句。"
        return "{}"

    monkeypatch.setattr(lesson_cocreate, "_llm_text", fake)
    response = client.post("/api/lesson-cocreate", json={
        "topic": "背影", "grade": "八年级", "subject": "语文", "duration_min": 45, "course_type": "叙事类现代文",
        "standard": "能结合上下文理解词句含义，体会人物情感", "unit_element": "学习描写人物的方法",
        "student_profile": "学生能找动词但说不出处境", "layer": 1,
    })
    assert response.status_code == 200, response.text
    state = response.json()
    section = next(item for item in state["sections"] if item["id"] == 3)
    answered = client.post("/api/lesson-cocreate/" + state["id"] + "/answers", json={
        "question_id": section["questions"][0]["id"], "answer": "学生能找动词但说不出处境。",
    })
    assert answered.status_code == 200, answered.text
    drafted = client.post("/api/lesson-cocreate/" + state["id"] + "/sections/3/draft", json={"use_ai": True})
    assert drafted.status_code == 200, drafted.text
    call = next(item for item in captured if "写作要求：" in item["prompt"])
    assert call["max_tokens"] >= 3000
    assert "2–4 段短初稿" not in call["prompt"]
    for needle in ("《背影》", "能结合上下文理解词句含义，体会人物情感", "学习描写人物的方法", "学生能找动词但说不出处境", "课前预设", "教师对本节的回答"):
        assert needle in call["prompt"], needle
    assert "不要 Markdown" in call["system"]
    blocks = next(item for item in drafted.json()["sections"] if item["id"] == 3)["draft"]["blocks"]
    text = "\n".join(block["text"] for block in blocks)
    assert "**" not in text and "【教学重点】" not in text
    assert "学生能圈出父亲买橘子的三处动作细节" in text


def test_fill_missing_only_flow_sections_and_uses_skill_and_blocks(monkeypatch):
    state = _state_with_sections()
    captured = []

    def fake(settings, system, prompt, max_tokens=1600):
        captured.append({"system": system, "prompt": prompt})
        return json.dumps({str(sid): "第%d节按技能规范补写的完整正文，包含学生动作与判断依据。" % sid for sid in range(3, 10)}, ensure_ascii=False)

    monkeypatch.setattr(lesson_cocreate, "_llm_text", fake)
    filled = lesson_cocreate._fill_missing_drafts(object(), state, None)
    assert filled == 7
    assert captured and "初中语文备课教练" in captured[0]["system"]
    assert "课前预设" in captured[0]["prompt"]
    by_id = {int(item["id"]): item for item in state["sections"]}
    for sid in (1, 2, 10, 11):
        assert not (by_id[sid].get("draft") or {}).get("text"), sid
    assert by_id[3]["draft"]["blocks"][0]["text"].startswith("第3节按技能规范补写")
    assert "按技能规范补写" in lesson_cocreate._section_content(state, 3)[0]
    assert "能结合上下文理解词句含义" in lesson_cocreate._section_content(state, 2)[0]
    assert "单元语文要素：学习描写人物的方法" in lesson_cocreate._section_content(state, 2)[0]
    assert lesson_cocreate._section_content(state, 11)[0].startswith("参考来源：")
    assert any("统编版" in line for line in lesson_cocreate._section_content(state, 11))


def test_section2_without_preset_uses_neutral_non_placeholder():
    state = _state_with_sections()
    state["presets"] = [p for p in state["presets"] if p["key"] != "standard"]
    text = lesson_cocreate._section_content(state, 2)[0]
    assert "本课对应的课标条目与出处" not in text
    assert "相应要求确定" in text


def test_clean_formal_text_drops_process_sentences_instead_of_replacing():
    raw = "**教学目标**\n【教学重点】\n学生能圈出三处动词并说出依据。\n本课单元要素以课标为准，待核对。\n请以你手中的教材原文为准。\n（待补）"
    cleaned = lesson_cocreate._clean_formal_text(raw)
    assert "**" not in cleaned and "【教学重点】" not in cleaned
    assert "学生能圈出三处动词并说出依据" in cleaned
    assert "待核对" not in cleaned and "请以你手中" not in cleaned
    assert "单元要素以课标为准" not in cleaned


def test_draft_gate_requires_all_answers_and_observable_target(client, monkeypatch):
    def fake(settings, system, prompt, max_tokens=1600):
        if "当前环节" in prompt:
            return json.dumps([
                {"text": "本节第一问？", "options": ["选项一", "选项二"]},
                {"text": "本节第二问？", "options": ["选项三", "选项四"]},
            ], ensure_ascii=False)
        if "写作要求：" in prompt:
            return "学生先独立圈画，再同桌互说依据。\n教师只追问依据在哪一句。"
        return "{}"

    monkeypatch.setattr(lesson_cocreate, "_llm_text", fake)
    state = client.post("/api/lesson-cocreate", json={
        "topic": "背影", "grade": "八年级", "subject": "语文", "duration_min": 45, "course_type": "叙事类现代文", "layer": 1,
    }).json()
    base = "/api/lesson-cocreate/" + state["id"]
    s3 = next(item for item in state["sections"] if item["id"] == 3)
    client.post(base + "/answers", json={"question_id": s3["questions"][0]["id"], "answer": "学生能找动词但说不出处境。"})
    client.post(base + "/sections/3/draft", json={"use_ai": True})
    client.post(base + "/advance", json={"section_id": 3})
    state = client.get(base).json()
    s4 = next(item for item in state["sections"] if item["id"] == 4)
    assert len(s4["questions"]) == 2
    client.post(base + "/answers", json={"question_id": s4["questions"][0]["id"], "answer": "先承接前课。"})
    partial = client.post(base + "/sections/4/draft", json={"use_ai": True})
    assert partial.status_code == 400 and partial.json()["error"]["code"] == "answer_required"
    client.post(base + "/answers", json={"question_id": s4["questions"][1]["id"], "answer": "体会父爱"})
    vague = client.post(base + "/sections/4/draft", json={"use_ai": True})
    assert vague.status_code == 400 and vague.json()["error"]["code"] == "answer_needs_observable"
    state = client.get(base).json()
    answer_message = next(m for m in state["chat"] if m.get("type") == "answer" and "体会父爱" in m.get("text", ""))
    client.post(base + "/chat-actions", json={"message_id": answer_message["id"], "action": "reanswer"})
    s4 = next(item for item in client.get(base).json()["sections"] if item["id"] == 4)
    client.post(base + "/answers", json={"question_id": s4["questions"][1]["id"], "answer": "学生能说出父亲处境并引用原词。"})
    ok = client.post(base + "/sections/4/draft", json={"use_ai": True})
    assert ok.status_code == 200, ok.text


def _deck_sections(count: int) -> str:
    layouts = ["c", "lr", "host", "rhost", "tb", "bt", "rows2", "cards3", "cards4", "quad"]
    parts = []
    for index in range(count):
        layout = layouts[index % len(layouts)]
        parts.append(
            '<section class="sl" data-layout="%s" data-title="第%d页" data-duration="1" data-notes="这是第%d页的讲稿，写清楚要做什么、追问什么，大约用时一分钟，老师可以照着念。">'
            '<header class="hd"><h2>结论%d</h2></header><div class="bd %s"><p>内容</p></div></section>'
            % (layout, index + 1, index + 1, index + 1, layout)
        )
    return "\n".join(parts)


def test_slides_valid_aligns_kind_ranges_and_required_attrs():
    deck8 = _deck_sections(8)
    ok, reason = lesson_cocreate._slides_valid(deck8, "lesson")
    assert ok, reason
    ok, reason = lesson_cocreate._slides_valid(deck8, "card")
    assert not ok and "页数过多" in reason
    deck3 = _deck_sections(3)
    ok, reason = lesson_cocreate._slides_valid(deck3, "lesson")
    assert not ok and "页数不足" in reason
    ok, reason = lesson_cocreate._slides_valid(deck3, "micro")
    assert ok, reason
    broken = deck8.replace('data-title="第1页" ', "", 1)
    ok, reason = lesson_cocreate._slides_valid(broken, "lesson")
    assert not ok and "data-title" in reason
    bad_layout = deck8.replace('data-layout="lr"', 'data-layout="hero"', 1)
    ok, reason = lesson_cocreate._slides_valid(bad_layout, "lesson")
    assert not ok and "未定义的版式" in reason
    scripted = deck8.replace("</section>", "<script>alert(1)</script></section>", 1)
    ok, reason = lesson_cocreate._slides_valid(scripted, "lesson")
    assert not ok and "<script>" in reason
    styled = "<style>#p1{color:red}</style>\n" + deck8
    ok, reason = lesson_cocreate._slides_valid(styled, "lesson")
    assert ok, reason


def test_parse_courseware_output_extracts_preset_and_style():
    raw = "说明文字\nPRESET: paper\n<style id=\"deck-css\">#p1{color:red}</style>\n<section class=\"sl\" data-layout=\"c\" data-title=\"封面\" data-duration=\"1\" data-notes=\"讲稿\">x</section>\n尾注"
    preset, fragment, error = lesson_cocreate._parse_courseware_output(raw)
    assert not error and preset == "paper"
    assert fragment.startswith("<style id=\"deck-css\">")
    assert fragment.endswith("</section>") and "尾注" not in fragment
    preset, fragment, error = lesson_cocreate._parse_courseware_output("没有页面")
    assert not preset and not fragment and "没有" in error


def test_build_courseware_retries_with_build_feedback(tmp_path, monkeypatch):
    assets = lesson_cocreate._courseware_skill_dir()
    assert assets is not None
    state = {"meta": {"topic": "背影", "grade": "八年级", "subject": "语文", "lesson_type": "新授", "duration_min": 45, "course_type": "叙事类现代文"}, "presets": [], "sections": []}
    calls = {"llm": 0, "script": []}
    deck8 = _interactive_deck_sections(8)

    def fake_llm(settings, system, prompt, max_tokens=1600):
        calls["llm"] += 1
        if calls["llm"] == 1:
            return "PRESET: studio\n<section class=\"sl\" data-layout=\"hero\" data-title=\"封面\" data-duration=\"1\" data-notes=\"讲稿讲稿讲稿讲稿讲稿讲稿讲稿讲稿讲稿\">x</section>"
        return "PRESET: paper\n<style>#p1{color:red}</style>\n" + deck8

    def fake_script(script, args, timeout=180):
        calls["script"].append((script.name, list(args)))
        if script.name == "build_deck.py":
            out = Path(args[args.index("--out") + 1])
            out.write_text("<!doctype html><html><body>built</body></html>", encoding="utf-8")
            return 0, "[build] ok"
        return 0, "ok"

    monkeypatch.setattr(lesson_cocreate, "_llm_text", fake_llm)
    monkeypatch.setattr(lesson_cocreate, "_run_courseware_script", fake_script)
    monkeypatch.setenv("EDU_COURSEWARE_RENDER_QA", "off")
    temp_html = tmp_path / "deck.part.html"
    out, preset, kind, stage = lesson_cocreate._build_courseware(object(), state, assets, temp_html)
    assert out == str(temp_html) and temp_html.is_file()
    assert preset == "paper" and kind == "lesson" and stage == "high"
    assert calls["llm"] == 2
    build_call = next(item for item in calls["script"] if item[0] == "build_deck.py")
    assert "--preset" in build_call[1] and "paper" in build_call[1]
    assert "--stage" in build_call[1] and "high" in build_call[1]
    assert "--kind" in build_call[1] and "lesson" in build_call[1]
    bg_arg_index = build_call[1].index("--bg-svg") if "--bg-svg" in build_call[1] else -1
    assert bg_arg_index >= 0 and build_call[1][bg_arg_index + 1].endswith(".bg.svg")
    assert any(item[0] == "qa_deck.py" for item in calls["script"])


def test_generate_courseware_delivers_html_and_pptx(client, monkeypatch, tmp_path):
    monkeypatch.setattr(lesson_cocreate, "_generate_section_questions", lambda settings, db, state, section: lesson_cocreate._questions_from_specs(int(section["id"]), [{"text": "这一课怎么教？", "options": ["按常规", "另设计"]}], 1))
    monkeypatch.setattr(lesson_cocreate, "_fill_missing_drafts", lambda *args, **kwargs: 0)
    state = client.post("/api/lesson-cocreate", json={"topic": "背影", "grade": "八年级", "subject": "语文", "file_type": "幻灯片", "course_type": "叙事类现代文"}).json()

    def fake_build(settings, state, assets, temp_html, bg_svg=""):
        temp_html.write_text("<!doctype html><html><body>deck</body></html>", encoding="utf-8")
        return str(temp_html), "paper", "lesson", "high"

    def fake_export(assets, html_path):
        pptx = html_path.with_suffix(".pptx")
        pptx.write_bytes(b"PK-fake-pptx")
        return pptx, ""

    monkeypatch.setattr(lesson_cocreate, "_courseware_bg_from_model", lambda settings, state: ("<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 1280 720\"><path d=\"M0 0 L10 10\" fill=\"#000\"/></svg>", "ai"))
    monkeypatch.setattr(lesson_cocreate, "_build_courseware", fake_build)
    monkeypatch.setattr(lesson_cocreate, "_export_courseware_pptx", fake_export)
    generated = client.post("/api/lesson-cocreate/" + state["id"] + "/generate", json={})
    assert generated.status_code == 200, generated.text
    output = generated.json()["output"]
    assert output["kind"] == "pptx" and output["filename"].endswith(".pptx")
    assert Path(output["path"]).is_file() and Path(output["html_path"]).is_file()
    assert output["preset"] == "paper" and output["kind_detail"] == "lesson" and output["stage"] == "high"
    assert output["bg_source"] == "ai"

    def failed_export(assets, html_path):
        return None, "导出没有产出文件"

    monkeypatch.setattr(lesson_cocreate, "_export_courseware_pptx", failed_export)
    generated = client.post("/api/lesson-cocreate/" + state["id"] + "/generate", json={})
    assert generated.status_code == 200, generated.text
    output = generated.json()["output"]
    assert output["kind"] == "html" and output["html_filename"].endswith(".html")
    assert "导出没有产出文件" in output["pptx_note"]


def test_normalize_courseware_durations_keeps_sum_in_kind_range():
    deck = _deck_sections(10).replace('data-duration="1"', 'data-duration="6"')
    fixed = lesson_cocreate._normalize_courseware_durations(deck, "lesson", 45)
    durations = [int(value) for value in re.findall(r'data-duration="(\d+)"', fixed)]
    assert len(durations) == 10 and sum(durations) == 45 and all(1 <= value <= 9 for value in durations)
    short = _deck_sections(3).replace('data-duration="1"', 'data-duration="1"')
    fixed_short = lesson_cocreate._normalize_courseware_durations(short, "micro", 12)
    durations_short = [int(value) for value in re.findall(r'data-duration="(\d+)"', fixed_short)]
    assert sum(durations_short) == 12


def test_llm_text_disables_thinking_by_default(monkeypatch):
    from types import SimpleNamespace

    calls = []

    class FakeResponse:
        def __init__(self, payload):
            self.buf = io.BytesIO(json.dumps(payload, ensure_ascii=False).encode("utf-8"))

        def read(self, *args):
            return self.buf.read(*args)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fake_urlopen(request, timeout=0):
        payload = json.loads(request.data.decode("utf-8"))
        calls.append(payload)
        return FakeResponse({"content": [{"type": "text", "text": "正文内容"}]})

    monkeypatch.setattr(lesson_cocreate.urllib.request, "urlopen", fake_urlopen)
    settings = SimpleNamespace(center_url="http://center.invalid", token="tok")
    assert lesson_cocreate._llm_text(settings, "sys", "prompt", 8000) == "正文内容"
    assert len(calls) == 1
    assert calls[0]["thinking"] == {"type": "disabled"}
    assert calls[0]["max_tokens"] == 8000


def test_llm_text_falls_back_when_gateway_rejects_thinking_field(monkeypatch):
    import urllib.error
    from types import SimpleNamespace

    calls = []

    class FakeResponse:
        def __init__(self, payload):
            self.buf = io.BytesIO(json.dumps(payload, ensure_ascii=False).encode("utf-8"))

        def read(self, *args):
            return self.buf.read(*args)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fake_urlopen(request, timeout=0):
        payload = json.loads(request.data.decode("utf-8"))
        calls.append(payload)
        if "thinking" in payload:
            raise urllib.error.HTTPError(request.full_url, 422, "Unprocessable", None, io.BytesIO(b'{"error":"unknown field thinking"}'))
        return FakeResponse({"content": [{"type": "text", "text": "回退成功"}]})

    monkeypatch.setattr(lesson_cocreate.urllib.request, "urlopen", fake_urlopen)
    settings = SimpleNamespace(center_url="http://center.invalid", token="tok")
    assert lesson_cocreate._llm_text(settings, "sys", "prompt", 900) == "回退成功"
    assert len(calls) == 2
    assert calls[0]["thinking"] == {"type": "disabled"}
    assert "thinking" not in calls[1]


def test_llm_text_reports_error_when_only_thinking_blocks(monkeypatch):
    from types import SimpleNamespace

    class FakeResponse:
        def __init__(self, payload):
            self.buf = io.BytesIO(json.dumps(payload).encode("utf-8"))

        def read(self, *args):
            return self.buf.read(*args)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(lesson_cocreate.urllib.request, "urlopen", lambda request, timeout=0: FakeResponse({"content": [{"type": "thinking", "thinking": "..."}]}))
    settings = SimpleNamespace(center_url="http://center.invalid", token="tok")
    with pytest.raises(RuntimeError) as caught:
        lesson_cocreate._llm_text(settings, "sys", "prompt", 8000)
    assert "模型没有返回内容" in str(caught.value)


def test_placeholder_standard_preset_is_ignored():
    state = _state_with_sections()
    standard = next(item for item in state["presets"] if item["key"] == "standard")
    standard["value"] = "课标依据：本课对应的课标条目与出处"
    content = "\n".join(lesson_cocreate._section_content(state, 2))
    assert "本课对应的课标条目与出处" not in content
    assert "相应要求确定" in content
    assert "本课对应的课标条目与出处" not in lesson_cocreate._preset_summary(state)


def test_fill_missing_does_not_overwrite_existing_blocks(monkeypatch):
    state = _state_with_sections()
    for sid in range(3, 10):
        section = next(item for item in state["sections"] if item["id"] == sid)
        section["draft"] = {"blocks": [{"id": "b%d_1" % sid, "text": "已有初稿正文"}]}
    called = []
    monkeypatch.setattr(lesson_cocreate, "_llm_text", lambda *args, **kwargs: called.append(1) or "{}")
    assert lesson_cocreate._fill_missing_drafts(object(), state, None) == 0
    assert not called
    assert lesson_cocreate._section_content(state, 3)[0] == "已有初稿正文"


def test_ai_process_blocks_parses_json_segments(monkeypatch):
    state = {"meta": {"topic": "背影", "grade": "八年级", "subject": "语文", "lesson_type": "新授", "duration_min": 45}, "presets": [], "sections": [lesson_cocreate._section(6, "asking")]}
    section = next(item for item in state["sections"] if item["id"] == 6)
    section["questions"] = [{"id": "q6_1", "text": "怎么安排？", "answer": {"text": "导入 3 分钟；独处 8 分钟；收束 4 分钟。"}}]
    captured = []

    def fake(settings, system, prompt, max_tokens=1600):
        captured.append({"system": system, "prompt": prompt, "max_tokens": max_tokens})
        return json.dumps([
            {"name": "导入", "minutes": 3, "activity": "教师出示插图，学生猜背影。"},
            {"name": "独处", "minutes": 8, "activity": "学生独立圈画动词并写批注，教师巡视。"},
            {"name": "收束", "minutes": 4, "activity": "学生写一句我读懂了父亲的……"},
        ], ensure_ascii=False)

    monkeypatch.setattr(lesson_cocreate, "_llm_text", fake)
    blocks = lesson_cocreate._ai_process_blocks(object(), state, section, None)
    assert [block["name"] for block in blocks] == ["导入", "独处", "收束"]
    assert [block["duration_min"] for block in blocks] == [3, 8, 4]
    assert sum(block["duration_min"] for block in blocks) == 15
    assert "只输出 JSON 数组" in captured[0]["system"]
    assert "保留教师回答里出现的每个环节名称和分钟数" in captured[0]["prompt"]


def _interactive_deck_sections(count: int) -> str:
    """合规互动演示片段：前四页分别放揭示、选择、计时、点名，其余页无互动。"""
    deck = _deck_sections(count)
    extras = [
        '<button class="btn sm" data-toggle="a1">看答案</button><p id="a1" hidden>答案</p>',
        '<button class="btn sm pick" data-pick data-fb="再想一想">选项</button>',
        '<div class="timer">2:00</div><button class="btn sm" data-timer-btn>开始计时</button>',
        '<button class="btn sm" data-roll-call>点名</button>',
    ]
    sections = deck.split("\n")
    for index in range(min(len(extras), len(sections))):
        sections[index] = sections[index].replace("</section>", extras[index] + "</section>")
    for index in range(4, min(6, len(sections))):
        sections[index] = sections[index].replace('<div class="bd ', '<div data-timeline="2" class="bd ', 1)
        sections[index] = sections[index].replace("</section>", '<p class="tl-step">0 / 2</p></section>')
    return "\n".join(sections)


def test_courseware_preset_choices_respect_stage_and_subject():
    low_chinese = lesson_cocreate._courseware_preset_choices({"grade": "二年级", "subject": "语文", "course_type": "阅读"})
    assert "editorial" not in low_chinese and "noir" not in low_chinese and low_chinese
    high_chinese = lesson_cocreate._courseware_preset_choices({"grade": "八年级", "subject": "语文", "course_type": "叙事类现代文"})
    assert high_chinese[0] == "editorial" and "paper" in high_chinese
    high_art = lesson_cocreate._courseware_preset_choices({"grade": "八年级", "subject": "美术", "course_type": "阅读"})
    assert "bloom" not in high_art and high_art
    assert "editorial" in lesson_cocreate._courseware_preset_choices({"grade": "九年级", "subject": "历史", "course_type": "阅读"})


def test_courseware_prompt_spells_out_interaction_and_meaningful_props():
    state = {"meta": {"topic": "秋天的怀念", "grade": "七年级", "subject": "语文", "lesson_type": "新授", "duration_min": 45, "course_type": "叙事类现代文"}, "presets": [], "sections": []}
    prompt = lesson_cocreate._courseware_prompt(state)
    assert "五件套" in prompt and "teaching-patterns.md" in prompt
    assert "禁止用无文字说明的渐变圆" in prompt and "data-timeline" in prompt
    assert "PRESET: <editorial、" in prompt
    assert "独立生成" in prompt


def test_courseware_bg_svg_validation_and_independent_generation(monkeypatch):
    good = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720"><path d="M0 0 L10 10 Z" fill="#000"/></svg>'
    ok, cleaned = lesson_cocreate._valid_courseware_bg_svg(good)
    assert ok and cleaned == good
    assert not lesson_cocreate._valid_courseware_bg_svg(good.replace('fill="#000"', 'onclick="x()"'))[0]
    assert not lesson_cocreate._valid_courseware_bg_svg('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720"><text>秋天</text></svg>')[0]
    assert not lesson_cocreate._valid_courseware_bg_svg('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720"><image href="https://x/y.png"/></svg>')[0]
    assert not lesson_cocreate._valid_courseware_bg_svg('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><path d="M0 0"/></svg>')[0]
    state = {"meta": {"topic": "秋天的怀念", "grade": "七年级", "subject": "语文", "course_type": "叙事类现代文"}, "sections": []}
    prompts = []
    def fake(settings, system, prompt, max_tokens=1600):
        prompts.append(prompt)
        return "```svg\n" + good + "\n```"
    monkeypatch.setattr(lesson_cocreate, "_llm_text", fake)
    svg, source = lesson_cocreate._courseware_bg_from_model(object(), state)
    assert source == "ai" and svg == good and "秋天的怀念" in prompts[0]
    def bad(settings, system, prompt, max_tokens=1600):
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720"><script>alert(1)</script></svg>'
    monkeypatch.setattr(lesson_cocreate, "_llm_text", bad)
    fallback, fallback_source = lesson_cocreate._courseware_bg_from_model(object(), state)
    assert fallback_source == "fallback" and lesson_cocreate._valid_courseware_bg_svg(fallback)[0]
    another = lesson_cocreate._fallback_bg_svg(state)
    assert another != fallback and lesson_cocreate._valid_courseware_bg_svg(another)[0]


def test_questions_count_is_model_decided(client, monkeypatch):
    captured = []
    def fake(settings, system, prompt, max_tokens=1600):
        captured.append(prompt)
        if "当前环节" in prompt:
            return json.dumps([
                {"text": "第一问？", "options": ["甲", "乙"]},
                {"text": "第二问？", "options": ["甲", "乙"]},
                {"text": "第三问？", "options": ["甲", "乙"]},
                {"text": "第四问？", "options": ["甲", "乙"]},
            ], ensure_ascii=False)
        return "阅读"
    monkeypatch.setattr(lesson_cocreate, "_llm_text", fake)
    state = client.post("/api/lesson-cocreate", json={"topic": "秋天的怀念", "grade": "七年级", "subject": "语文", "duration_min": 45, "layer": 1}).json()
    questions = next(item for item in state["sections"] if item["id"] == 3)["questions"]
    assert len(questions) == 4, "题量应由模型按难度自行决定，不再固定 2 题"
    assert any("自行决定" in prompt for prompt in captured)
    assert not any("生成 2 个" in prompt for prompt in captured)
