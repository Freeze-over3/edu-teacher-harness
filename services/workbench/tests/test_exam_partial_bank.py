"""七年级默认试卷模板。题库题量不足时保留匹配题，不用 AI 或无关试题补齐。"""
import pytest

from app.domain.teaching import homework_blueprint_draw as blueprint, homework_processing_routes, routes


TEMPLATES = {
    "语文": [("字词与语用", 5, 4), ("积累与默写", 5, 4), ("课内外阅读", 2, 15), ("写作", 1, 30)],
    "英语": [("单项选择", 10, 2), ("词汇运用", 10, 2), ("阅读理解", 2, 15), ("情景表达", 2, 15)],
}
QUESTIONS = {
    "文言文": [
        ("“太丘舍去”中的“去”意为（ ） A. 离开 B. 返回", "A"),
        ("默写《论语》：学而时习之，____？", "不亦说乎"),
        ("《咏雪》中谢道韫用什么比喻雪？", "柳絮"),
        ("以《陈太丘与友期行》为例，写一段话谈诚信。", "约定时间后应守时守信。"),
    ],
    "秋天的怀念": [
        ("“憔悴”形容（ ） A. 面色不好 B. 神采奕奕", "A"),
        ("根据课文填空：母亲提议去北海看____。", "菊花"),
        ("母亲为什么挡在窗前？请根据课文分析。", "担心落叶使儿子更加伤感。"),
        ("写一段话描述母亲提议看花时的心理。", "她盼儿子走出痛苦。"),
    ],
    "一般过去时": [
        ("They ____ home yesterday. A. went B. go", "A"),
        ("We ____ (play) football last Sunday.", "played"),
        ("Tom visited his aunt yesterday. Who did Tom visit?", "His aunt."),
        ("用英语写两句介绍上周末的活动。", "I went hiking. I took photos."),
    ],
}


@pytest.mark.parametrize("scope", QUESTIONS)
@pytest.mark.parametrize("available", [(), (2,), (0, 1, 2, 3)], ids=["empty", "reading-only", "all-sections"])
def test_private_blueprint_shortage(client, monkeypatch, scope, available):
    subject = "英语" if scope == "一般过去时" else "语文"
    client.app.state.db.execute("INSERT INTO org_classes(id,name,grade,created_at,updated_at) "
                                "VALUES ('c','七（1）','七年级','','')")
    monkeypatch.setattr(routes, "_history_roles", lambda *a: [
        {"role": "subject_teacher", "class_name": "七（1）", "subject": subject}])
    monkeypatch.setattr(homework_processing_routes, "preview_generated_questions",
                        lambda *a, **kw: pytest.fail("纯题库组卷不应请求 AI"))
    sections = [dict(type=kind, label=label, count=count, points=points)
                for kind, (label, count, points) in zip(("choice", "fill", "solution", "solution"), TEMPLATES[subject])]
    rows = [dict(type=kind, stem=stem, answer=answer, knowledge_point=scope,
                 kind="subjective" if i >= 2 else "objective")
            for i, (kind, (stem, answer)) in enumerate(zip(("选择题", "填空题", "阅读理解", "写作题"), QUESTIONS[scope]))]

    def add(questions, grade="七年级", course=subject):
        response = client.post("/api/homework/bank", json=dict(pool="private", grade=grade,
                                                               subject=course, questions=questions))
        assert response.status_code == 200, response.text

    add([{**rows[0], "stem": "其他年级 " + rows[0]["stem"]}], grade="六年级")
    add([{**rows[0], "stem": "其他学科 " + rows[0]["stem"]}], course="数学")
    if subject == "英语":
        add([dict(type="选择题", stem="选出 noticed 在 I noticed a light. 中的含义。A. 注意到 B. 忘记",
                  answer="A", knowledge_point="词义辨析")])
    else:
        add([dict(type="写作题", kind="subjective", stem="写一段话，描述搬家后怀念的一种旧声响。",
                  answer="我想起旧街的叫卖声。", knowledge_point="片段写作")])
    if available:
        add([rows[i] for i in available])
    result = client.post("/api/homework/exam-bank/blueprint-draw", json=dict(
        pool="private", method="bank", class_id="c", title="单元练习", subject=subject,
        scope=scope, sections=sections))
    total = sum(section["count"] for section in sections)
    if not available:
        assert result.status_code == 400, result.text
        assert result.json()["error"]["message"] == f"缺 {total} 题。"
        return
    assert result.status_code == 200, result.text
    assert result.json()["warning"] == f"缺 {total-len(available)} 题。"
    assert [(q["no"], q["stem"], q["section_index"], q["score"], q["origin"]) for q in result.json()["questions"]] == [
        (n, rows[i]["stem"], i, sections[i]["points"], "bank") for n, i in enumerate(available, 1)]


@pytest.mark.parametrize("grade,subject,label,kind,scope", [
    ("一年级", "语文", "认字与拼音", "选择题", "声调辨析"),
    ("二年级", "英语", "口头问答", "口语表达", "交通方式"),
    ("七年级", "劳动", "实践操作", "劳动实践", "共享与维护"),
    ("七年级", "美术", "主题创作", "创作任务", "图形传达"),
    ("七年级", "道德与法治", "情境辨析", "口头辨析", "理性参与"),
    ("七年级", "音乐", "节奏创编", "节奏展示", "曲式设计"),
])
def test_bank_label_matches_default_section(grade, subject, label, kind, scope):
    base = "choice" if kind == "选择题" else "solution"
    sections = blueprint._sections({"sections": [dict(label=label, type=base, count=2, points=5)]})
    row = dict(subject=subject, grade=grade, type=kind, kind="subjective", knowledge_point=scope,
               stem="编排 A、B、A 三段" if subject == "音乐" else "本题内容", answer="参考答案")
    other = {**row, "stem": "其他题目", "knowledge_point": "无关内容"}
    assert blueprint._sample(sections, [other, row], subject, grade, scope, "mixed", {}) == [[row]]
