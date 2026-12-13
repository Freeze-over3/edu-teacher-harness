"""备课共创：逐节问题不串课、7 节流程与学科课型校验的回归测试。"""

from __future__ import annotations

import json

import pytest

from app.core.errors import BadRequest
from app.domain.teaching import lesson_cocreate

BANNED_BY_TOPIC = {
    "观沧海": ("沧海", "碣石", "曹操", "星汉"),
    "伤仲永": ("仲永", "金溪", "王安石", "父异焉"),
    "背影": ("背影", "父亲", "橘子", "朱自清"),
}
TOPIC_GENRE = {"观沧海": "古诗词", "伤仲永": "文言文", "背影": "叙事类现代文"}
FLOW = [3, 4, 5, 6, 7, 8, 9]


def _create(client, topic, subject="语文", grade="八年级", **extra):
    payload = {"topic": topic, "subject": subject, "grade": grade, "duration_min": 45, "layer": 1}
    payload.update(extra)
    response = client.post("/api/lesson-cocreate", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def _section(state, sid):
    return next(item for item in state["sections"] if int(item["id"]) == int(sid))


def _answer(client, state, question_id):
    response = client.post("/api/lesson-cocreate/" + state["id"] + "/answers", json={
        "question_id": question_id,
        "answer": "先让学生独立圈画，再说出依据。",
        "expected_revision": state["revision"],
    })
    assert response.status_code == 200, response.text
    return response.json()


def _draft(client, state, sid):
    response = client.post("/api/lesson-cocreate/" + state["id"] + "/sections/" + str(sid) + "/draft", json={
        "expected_revision": state["revision"],
    })
    assert response.status_code == 200, response.text
    return response.json()


def _skip(client, state, sid):
    response = client.post("/api/lesson-cocreate/" + state["id"] + "/sections/" + str(sid) + "/skip", json={
        "reason": "测试推进", "expected_revision": state["revision"],
    })
    assert response.status_code == 200, response.text
    return response.json()


def _advance(client, state):
    response = client.post("/api/lesson-cocreate/" + state["id"] + "/advance", json={
        "expected_revision": state["revision"],
    })
    assert response.status_code == 200, response.text
    return response.json()


def _draft_text(state, sid):
    section = _section(state, sid)
    return "\n".join(str(block.get("text") or "") for block in ((section.get("draft") or {}).get("blocks") or []))


def _raise_llm(settings, system, prompt, max_tokens=1600):
    raise RuntimeError("模型不可用")


def _install_fake_llm(monkeypatch, captured, genre_box):
    def fake(settings, system, prompt, max_tokens=1600):
        captured.append({"system": system, "prompt": prompt})
        if "请从下列文章类型" in prompt:
            return genre_box["genre"]
        if "当前环节" in prompt:
            return json.dumps([{
                "text": "本课在这个环节要让学生完成什么动作？",
                "options": ["先说出依据再下判断", "圈出关键句再回答"],
            }], ensure_ascii=False)
        return "{}"
    monkeypatch.setattr(lesson_cocreate, "_llm_text", fake)


def test_question_prompts_only_reference_current_topic(client, monkeypatch):
    captured: list[dict] = []
    genre_box = {"genre": "叙事类现代文"}
    _install_fake_llm(monkeypatch, captured, genre_box)

    for topic in ("观沧海", "伤仲永", "背影"):
        genre_box["genre"] = TOPIC_GENRE[topic]
        captured.clear()
        lesson = _create(client, topic)
        assert lesson["meta"]["current_section"] == 3
        lesson = _skip(client, lesson, 3)
        lesson = _advance(client, lesson)
        assert lesson["meta"]["current_section"] == 4

        prompts = [item for item in captured if "当前环节" in item["prompt"]]
        assert prompts, topic
        other_words = [word for other, words in BANNED_BY_TOPIC.items() if other != topic for word in words]
        for item in prompts:
            prompt = item["prompt"]
            assert ("《%s》" % topic) in prompt  # 当前课题
            assert any(name in prompt for _, name, _ in lesson_cocreate.SECTION_DEFS)  # 当前环节名
            assert "不得出现其他课文" in prompt
            assert "不得出现其他课文" in item["system"]
            for word in other_words:
                assert word not in prompt, (topic, word)
                assert word not in item["system"], (topic, word)


def test_model_unavailable_reports_error_instead_of_fallback(client, monkeypatch):
    """模型不可用时不回退固定题，直接提示连接不到模型。"""
    monkeypatch.setattr(lesson_cocreate, "_llm_text", _raise_llm)
    for topic in ("观沧海", "伤仲永", "背影"):
        response = client.post("/api/lesson-cocreate", json={
            "topic": topic, "subject": "语文", "grade": "八年级", "layer": 1,
        })
        assert response.status_code == 400, response.text
        error = response.json()["error"]
        assert error["code"] == "model_unavailable"
        assert "连接不到模型" in error["message"]

def test_ensure_section_questions_without_model_raises_instead_of_fallback():
    state = {
        "meta": {"layer": 1, "mode": "standard", "course_type": "叙事类现代文", "topic": "观沧海"},
        "sections": [{"id": 3, "name": "教材与学情分析", "questions": [], "status": "locked"}],
        "chat": [],
        "status": "",
    }
    with pytest.raises(BadRequest) as caught:
        lesson_cocreate._ensure_section_questions(state, 3, None, None)
    assert caught.value.code == "model_unavailable"
    assert "连接不到模型" in caught.value.message
    assert state["sections"][0]["questions"] == []

def test_question_bank_constant_has_no_lesson_specific_words():
    raw = json.dumps(lesson_cocreate.QUESTION_BANK, ensure_ascii=False)
    for word in ("父亲", "橘子", "背影", "沧海", "碣石", "仲永"):
        assert word not in raw


def test_flow_is_seven_sections_and_auto_sections_cannot_be_answered(client, monkeypatch):
    _install_fake_llm(monkeypatch, [], {"genre": "古诗词"})
    lesson = _create(client, "观沧海")
    meta = lesson["meta"]
    assert meta["flow_ids"] == FLOW
    assert meta["flow_total"] == 7
    assert meta["current_section"] == 3
    assert [int(item["id"]) for item in lesson["sections"]] == list(range(1, 12))
    for sid in (1, 2):
        assert _section(lesson, sid)["status"] == "auto"

    seen: list[int] = []
    for _ in range(10):
        sid = int(lesson["meta"]["current_section"])
        seen.append(sid)
        if sid >= 9:
            break
        if sid in (4, 6):
            lesson = _answer(client, lesson, _section(lesson, sid)["questions"][0]["id"])
            lesson = _draft(client, lesson, sid)
        else:
            lesson = _skip(client, lesson, sid)
        lesson = _advance(client, lesson)
    assert seen == FLOW
    assert int(lesson["meta"]["current_section"]) in FLOW

    base = "/api/lesson-cocreate/" + lesson["id"]
    for path in ("/sections/1/skip", "/sections/2/skip"):
        response = client.post(base + path, json={"reason": "测试", "expected_revision": lesson["revision"]})
        assert response.status_code == 400, response.text
        assert response.json()["error"]["code"] == "section_auto"
    for path in ("/sections/1/draft", "/sections/2/draft"):
        response = client.post(base + path, json={"expected_revision": lesson["revision"]})
        assert response.status_code == 400, response.text
        assert response.json()["error"]["code"] == "section_auto"
    response = client.post(base + "/answers", json={
        "question_id": "q1_1", "answer": "测试", "section_id": 1, "expected_revision": lesson["revision"],
    })
    assert response.status_code == 400, response.text
    assert response.json()["error"]["code"] == "section_auto"
    loaded = client.get(base).json()
    assert loaded["meta"]["current_section"] in FLOW


def test_lesson_type_is_validated_by_subject(client, monkeypatch):
    _install_fake_llm(monkeypatch, [], {"genre": "古诗词"})
    rejected = client.post("/api/lesson-cocreate", json={
        "topic": "观沧海", "subject": "语文", "lesson_type": "实验",
    })
    assert rejected.status_code == 400, rejected.text
    assert rejected.json()["error"]["code"] == "bad_lesson_type"

    for lesson_type in ("新授", "写作"):
        state = _create(client, "观沧海", lesson_type=lesson_type)
        assert state["meta"]["lesson_type"] == lesson_type
    default = _create(client, "观沧海")
    assert default["meta"]["lesson_type"] == "新授"
    assert default["meta"]["course_type_auto"] is True
    fixed = _create(client, "观沧海", course_type="古诗词")
    assert fixed["meta"]["course_type_auto"] is False

    math = _create(client, "一元二次方程", subject="数学", lesson_type="实验")
    assert math["meta"]["lesson_type"] == "实验"

    data = client.get("/api/lesson-cocreate/options", params={"subject": "语文"}).json()
    assert data["lesson_types"] == ["新授", "复习", "习题", "写作", "阅读"]
    assert "实验" not in data["lesson_types"]
    assert data["course_types"]
    math_types = client.get("/api/lesson-cocreate/options", params={"subject": "数学"}).json()["lesson_types"]
    assert math_types == ["新授", "复习", "习题", "实验"]

    slides = _create(client, "观沧海", file_type="幻灯片")
    assert slides["meta"]["file_type"] == "幻灯片"
    default_file = _create(client, "观沧海")
    assert default_file["meta"]["file_type"] == "教案"
    bad_file = client.post("/api/lesson-cocreate", json={"topic": "观沧海", "file_type": "音频"})
    assert bad_file.status_code == 400, bad_file.text
    assert bad_file.json()["error"]["code"] == "bad_file_type"


def test_generated_draft_text_has_no_warning_noise(client, monkeypatch):
    _install_fake_llm(monkeypatch, [], {"genre": "古诗词"})
    lesson = _create(client, "观沧海")
    texts: list[str] = []
    for _ in range(10):
        sid = int(lesson["meta"]["current_section"])
        section = _section(lesson, sid)
        lesson = _answer(client, lesson, section["questions"][0]["id"])
        lesson = _draft(client, lesson, sid)
        texts.append(_draft_text(lesson, sid))
        if sid >= 9:
            break
        lesson = _advance(client, lesson)
    assert len(texts) == 7
    combined = "\n".join(texts) + json.dumps(lesson["presets"], ensure_ascii=False)
    for token in ("⚠️", "待核对", "待确认", "！", "!"):
        assert token not in combined


def test_file_types_helper_reports_lesson_and_courseware():
    assert lesson_cocreate._file_types({}) == []
    assert lesson_cocreate._file_types({"output": {"filename": "a.docx", "path": "x"}}) == ["教案"]
    assert lesson_cocreate._file_types({"files": [{"kind": "docx"}]}) == ["教案"]
    assert lesson_cocreate._file_types({"files": [{"kind": "pptx"}]}) == ["课件"]
    assert lesson_cocreate._file_types({"courseware": {"filename": "a.pptx"}}) == ["课件"]
    # 一份备课只归一类：有课件成品就只标课件（2026-12-12 口径）
    assert lesson_cocreate._file_types({
        "output": {"filename": "a.docx", "path": "x"},
        "files": [{"kind": "courseware"}],
    }) == ["课件"]
