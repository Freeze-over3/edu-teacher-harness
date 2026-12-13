"""只检查本地校验及实际发出的生成要求，不将模型替身视作实际教学质量。"""
import json
from types import SimpleNamespace

import pytest

from app.domain.teaching import homework_design_skill as skill
from app.domain.teaching import homework_generation as generation


@pytest.fixture
def design(tmp_path, monkeypatch):
    (tmp_path / "SKILL.md").write_text("教学规则", encoding="utf8")
    bank = tmp_path / "bank.json"
    bank.write_text('[{"grade":3,"subject":"英语"}]', encoding="utf8")
    monkeypatch.setattr(skill, "ROOT", tmp_path)
    monkeypatch.setattr(skill, "BANK", bank)
    skill._resources.cache_clear()

    def run(stems, seen=(), answers=None, **changes):
        requests = []
        payload = dict(title="绝对值练习", scope="绝对值", subject="数学", difficulty="mixed",
                       count=1, question_type="fill")
        payload.update(changes)

        def model(settings, token, body, **kwargs):
            spec = json.loads(body["messages"][0]["content"])
            requests.append(spec)
            return [dict(type=spec["题型顺序"][0], stem=stems[len(requests)-1], answer=answers[len(requests)-1] if answers else "A",
                         knowledge_point=payload["scope"], estimated_minutes=1, difficulty="easy",
                         explanation="要求和表现示例。", kind="objective")]

        result = skill.design(SimpleNamespace(center_url="https://school.invalid"), "qa", "七年级",
                              payload, model, {skill._key(s) for s in seen})
        return requests, result["questions"]
    return run


def test_small_fill_does_not_get_the_whole_budget(design):
    requests, _ = design(["|-3|=____。"])
    assert requests[0]["本批最多分钟"] == 2
    assert requests[0]["每题最多分钟"] == [2]


def test_recitation_respects_explicit_time_and_custom_label(design):
    requests, rows = design(["按自己的教材朗读《秋天的怀念》指定片段。"], subject="语文",
                            scope="《秋天的怀念》", title="课文练习", instructions="独立朗读8分钟。",
                            target_type="课文 朗读")
    assert requests[0]["本批最多分钟"] == 8
    assert "教材" in requests[0]["设计要求"] and "自定义" in requests[0]["设计要求"]
    assert rows[0]["type"] == "课文 朗读" and rows[0]["submission_mode"] == "offline"


def test_impossible_premise_is_replaced_but_judgement_can_be_false(design):
    bad = "数轴上表示数 −2 的点到原点的距离是 3，则这个点表示的数可能是（ ）\nA.1 B.2"
    good = "数轴上与 −2 距离为 3 的点表示的数有哪些？\nA.−5 和 1 B.−1 和 5"
    requests, rows = design([bad, good], question_type="choice")
    assert requests[1]["补题轮次"] == 1 and rows[0]["stem"] == good
    item = dict(type="判断题", stem="数轴上表示数 −2 的点到原点的距离是 3。", answer="错误",
                knowledge_point="绝对值", estimated_minutes=1, difficulty="easy")
    assert skill._model_row(item, "判断题", "mixed", False)["answer"] == "错误"


def test_bank_formatting_does_not_hide_duplicate_or_send_private_stem(design):
    requests, rows = design(["|-3|=____。", "|0|=____。"], seen=["｜－3｜＝____。", "私有题库标记"])
    assert len(requests) == 2 and rows[0]["stem"] == "|0|=____。"
    assert "私有题库标记" not in json.dumps(requests, ensure_ascii=False)


def test_wrong_absolute_sum_retries_only_missing_slot(design):
    stem = "已知 |x-1|=2，|y+2|=3，且 x<y，则 x+y=____。"
    requests, rows = design([stem, stem], answers=["-1", "0"])
    assert requests[1]["补题轮次"] == 1 and rows[0]["answer"] == "0"


@pytest.mark.parametrize("stem,answer,invalid", [
    ("若 |m|=3，|n|=2，且 m<n，则 m+n=____。", "−1 或 −5", False),
    ("若 |m|=3，|n|=2，且 m<n，则 m+n=____。", "-1", True),
    ("若 |u-2|=1，|v+3|=2，且 u>v，则 v−u=____。", "-2、-4、-6、-8", False),
    ("若 |u-2|=1，|v+3|=2，且 u>v，则 v−u=____。", "2或4", True),
    ("若 |m|=3，|n|=2，且 m<n，则 m+n 的值是（）\nA. −1或−5\nB. 1或5", "A", False),
    ("若 |m|=3，|n|=2，且 m<n，则 m+n 的值是（）\nA. −1或−5\nB. −5或−1", "A", True),
    ("数轴上点A表示的数为a，点B表示的数为b，且 |a|=3，|b|=5。若点A在点B的左侧，则 a-b 的值是（ ）\nA.-8 B.-2 C.2或-8 D.8或-2", "C", True),
    ("数轴上点A表示的数为a，点B表示的数为b，且 |a|=3，|b|=5。若点A在点B的左侧，则 a-b 的值是（ ）\nA.-8 B.-2 C.-2或-8 D.8或-2", "C", False),
    ("若 |m|=3，|n|=2，且 m<n，m 和 n 同号，则 m+n=____。", "-5", False),
    ("若 |x-1|=4，则 x=____。", "5 或 -3", False),
])
def test_absolute_pairs_only_check_complete_recognized_formats(stem, answer, invalid):
    assert skill._wrong_absolute_answer(skill._key(stem), answer) is invalid


def test_explicit_admission_of_flawed_choice_is_rejected():
    item = dict(type="选择题", stem="选出正数（ ）\nA.2 B.3", answer="A", knowledge_point="正数",
                explanation="本题有两个正确选项，需修正题干。", difficulty="easy", estimated_minutes=1)
    assert skill._model_row(item, "选择题", "easy", False) is None


def test_custom_reading_requires_an_action_not_just_a_label(design):
    requests, rows = design(["朗读作业：请默写故事的主要内容。", "请对照教材有感情地读一遍课文。"],
                            subject="语文", scope="《秋天的怀念》", title="课后练习",
                            target_type="朗读作业", answers=["略写故事情节。", "读准字音，恰当停顿。"])
    assert len(requests)==2 and "停连" in requests[0]["题型任务要求"]
    assert rows[0]["type"]=="朗读作业" and rows[0]["submission_mode"]=="offline"
    assert rows[0]["answer"]=="读准字音，恰当停顿。"


def test_regular_generation_refuses_relabelled_comprehension(monkeypatch):
    item = dict(type="朗读作业", stem="不要求朗读，请写出作者的情感变化。",
                answer="感激母亲。", knowledge_point="人物情感", kind="subjective")
    monkeypatch.setattr(generation, "_model_json", lambda *args, **kwargs:[item])
    payload = dict(title="课后练习", subject="语文", scope="《秋天的怀念》", target_type="朗读作业",
                   count=1, difficulty="mixed")
    with pytest.raises(generation.AppError, match="题型"):
        generation.generate_questions(None, "qa", "七年级", payload)
