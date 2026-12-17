"""小学教案链路：学段识别、技能自动切换与小学课型问答。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.domain.teaching import lesson_cocreate

SKILLS = Path(__file__).resolve().parents[3] / "packages" / "composition" / "skills"


@pytest.mark.parametrize(
    "meta, stage, skill",
    [
        ({"grade": "一年级"}, "primary_low", "primary-lesson-plan-coach"),
        ({"grade": "二年级（3）班"}, "primary_low", "primary-lesson-plan-coach"),
        ({"grade": "三年级"}, "primary_mid", "primary-lesson-plan-coach"),
        ({"grade": "四年级上册"}, "primary_mid", "primary-lesson-plan-coach"),
        ({"grade": "五年级"}, "primary_high", "primary-lesson-plan-coach"),
        ({"grade": "六年级"}, "primary_high", "primary-lesson-plan-coach"),
        ({"grade": "七年级"}, "junior", "lesson-plan-coach"),
        ({"grade": "八年级", "class_name": "八年级（1）班"}, "junior", "lesson-plan-coach"),
        ({"grade": "高一"}, "senior", "lesson-plan-coach"),
        ({"grade": "3年级"}, "primary_mid", "primary-lesson-plan-coach"),
        ({"grade": "小学3年级（2）班"}, "primary_mid", "primary-lesson-plan-coach"),
        ({"grade": "三"}, "primary_mid", "primary-lesson-plan-coach"),
        ({"class_name": "三（2）班"}, "primary_mid", "primary-lesson-plan-coach"),
        ({"grade": "初三年级"}, "junior", "lesson-plan-coach"),
        ({"grade": "初一年级"}, "junior", "lesson-plan-coach"),
        ({"grade": "高三年级"}, "senior", "lesson-plan-coach"),
        ({"grade": "二年级"}, "primary_low", "primary-lesson-plan-coach"),
        ({"stage": "primary_low"}, "primary_low", "primary-lesson-plan-coach"),
    ],
)
def test_stage_and_lesson_skill_selection(meta, stage, skill):
    assert lesson_cocreate._lesson_stage(meta) == stage
    assert lesson_cocreate._lesson_skill_name(meta) == skill


def test_primary_skill_system_loads_primary_skill_and_all_references(monkeypatch):
    monkeypatch.setenv("EDU_SKILLS_DIR", str(SKILLS))
    monkeypatch.delenv("EDU_LESSON_SKILL", raising=False)
    system = lesson_cocreate._lesson_draft_system({"meta": {"grade": "三年级", "subject": "语文"}})
    assert "小学备课教练" in system
    assert "低年级（1–2 年级）" in system and "中年级（3–4 年级）" in system
    assert "初中语文备课教练" not in system
    references = lesson_cocreate._lesson_skill_reference_files("primary-lesson-plan-coach")
    assert "references/workflow.md" in references and "references/primary-grades.md" in references
    for rel in references:
        path = SKILLS / "primary-lesson-plan-coach" / rel
        if path.is_file():
            assert "## " + rel in system
            assert path.read_text(encoding="utf-8").strip()[:80] in system


def test_primary_lesson_create_selects_skill_course_type_and_question_prompt(client, monkeypatch):
    captured = []

    def fake(settings, system, prompt, max_tokens=1600):
        captured.append({"system": system, "prompt": prompt, "max_tokens": max_tokens})
        if "请从下列" in prompt and "小学课型" in prompt:
            return "阅读"
        if "请从下列文章类型" in prompt:
            return "叙事类现代文"
        if "当前环节" in prompt:
            return json.dumps([
                {"text": "学生初读课文时先做哪个动作？", "options": ["圈出生字并朗读", "听老师讲"]},
                {"text": "本课判断标准是什么？", "options": ["至少八成学生能认读生字", "读完即可"]},
            ], ensure_ascii=False)
        if "写作要求：" in prompt:
            return "第一段：学生借助拼音认读生字并朗读课文。\n\n第二段：同桌互查生字，教师巡视。"
        return "{}"

    monkeypatch.setattr(lesson_cocreate, "_llm_text", fake)
    response = client.post("/api/lesson-cocreate", json={
        "topic": "秋天", "grade": "三年级", "class_name": "三年级（2）班", "subject": "语文",
        "duration_min": 40, "layer": 1,
    })
    assert response.status_code == 200, response.text
    state = response.json()
    assert state["meta"]["stage"] == "primary_mid"
    assert state["meta"]["lesson_skill"] == "primary-lesson-plan-coach"
    assert state["meta"]["course_type"] == "阅读"
    qprompt = next(item["prompt"] for item in captured if "当前环节" in item["prompt"])
    assert "学段：小学中年级（3–4 年级）" in qprompt
    assert "小学课型：阅读" in qprompt
    assert "课型专属底线：至少一次回到原句说依据" in qprompt
    assert "面向小学中年级" in qprompt
    assert "通过细节把握人物" not in qprompt
    presets = {item["key"]: item["value"] for item in state["presets"]}
    assert presets["unit_element"] in ("", "未填写")
    assert presets["class_size"] in ("", "未填写")
    assert presets["unit"] in ("", "未填写")
    section = next(item for item in state["sections"] if item["id"] == 3)
    answered = client.post("/api/lesson-cocreate/" + state["id"] + "/answers", json={
        "question_id": section["questions"][0]["id"], "answer": "学生先圈出生字再朗读。",
    })
    assert answered.status_code == 200, answered.text
    drafted = client.post("/api/lesson-cocreate/" + state["id"] + "/sections/3/draft", json={"use_ai": True})
    assert drafted.status_code == 200, drafted.text
    draft_call = next(item for item in captured if "写作要求：" in item["prompt"])
    assert "小学备课教练" in draft_call["system"]
    assert "初中语文备课教练" not in draft_call["system"]


def test_options_return_primary_course_types_for_primary_grade(client):
    primary = client.get("/api/lesson-cocreate/options", params={"subject": "语文", "grade": "二年级"}).json()
    assert primary["course_types"] == list(lesson_cocreate.PRIMARY_COURSE_TYPES)
    assert primary["stage"] == "primary_low"
    assert primary["lesson_skill"] == "primary-lesson-plan-coach"
    junior = client.get("/api/lesson-cocreate/options", params={"subject": "语文", "grade": "八年级"}).json()
    assert junior["course_types"] == list(lesson_cocreate.COURSE_TYPES)
    assert junior["stage"] == "junior"
    assert junior["lesson_skill"] == "lesson-plan-coach"


def test_primary_guess_course_type():
    assert lesson_cocreate._guess_course_type("语文", "看拼音写词语", "primary_low") == "拼音"
    assert lesson_cocreate._guess_course_type("语文", "秋天的怀念", "primary_mid") == "阅读"
    assert lesson_cocreate._guess_course_type("语文", "看图写话：我的妈妈", "primary_low") == "习作与写话"
    assert lesson_cocreate._guess_course_type("语文", "背影", "junior") == "叙事类现代文"


def _fake_primary_llm(kind):
    def fake(settings, system, prompt, max_tokens=1600):
        if "当前环节" in prompt:
            return json.dumps([
                {"text": "学生先做哪个动作？", "options": ["圈出生字并朗读", "只听老师讲"]},
                {"text": "本课判断标准是什么？", "options": ["至少八成学生能认读", "读完即可"]},
            ], ensure_ascii=False)
        return kind
    return fake


def test_primary_grade_inferred_from_class_name_when_grade_empty(client, monkeypatch):
    monkeypatch.setattr(lesson_cocreate, "_llm_text", _fake_primary_llm("阅读"))
    response = client.post("/api/lesson-cocreate", json={
        "topic": "秋天", "class_name": "三年级（2）班", "subject": "语文", "duration_min": 40, "layer": 1,
    })
    assert response.status_code == 200, response.text
    state = response.json()
    assert state["meta"]["grade"] == "三年级"
    assert state["meta"]["stage"] == "primary_mid"
    assert state["meta"]["lesson_skill"] == "primary-lesson-plan-coach"


def test_junior_grade_not_taken_as_primary(client, monkeypatch):
    monkeypatch.setattr(lesson_cocreate, "_llm_text", _fake_primary_llm("叙事类现代文"))
    response = client.post("/api/lesson-cocreate", json={
        "topic": "背影", "grade": "初三年级", "class_name": "初三年级（2）班", "subject": "语文", "duration_min": 45, "layer": 1,
    })
    assert response.status_code == 200, response.text
    state = response.json()
    assert state["meta"]["stage"] == "junior"
    assert state["meta"]["lesson_skill"] == "lesson-plan-coach"
