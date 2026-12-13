"""自定义题型的手选、抽题和分页使用相同条件。全部来源为隔离数据。"""
import json

import pytest

from app.domain.homework_bank_queries import browse_page, candidate_batch
from app.domain.teaching import homework_bank, homework_design_skill as skill

EXAM = "/api/homework/exam-bank/"
READ = dict(subject="语文", grade="七年级", scope="秋天的怀念", target_type="朗读作业", question_type="")


@pytest.fixture
def banks(client, monkeypatch):
    db = client.app.state.db
    db.execute("CREATE TABLE shared(subject TEXT, grade TEXT, stem TEXT, answer TEXT, question TEXT)")

    def shared(request, db, settings, *, query, suffix):
        if suffix == "/browse":
            return browse_page(db, "shared", "1=1", (), **query)
        assert suffix == "/candidates"
        return candidate_batch(db, "shared", "1=1", (), **query)

    monkeypatch.setattr(homework_bank, "school_call", shared)
    questions = [
        ("选择题", "朗读时应注意什么？"), ("解答题", "请朗读并选择语气。A. 温和 B. 激动"),
        ("练习", "请说明朗读的技巧。"), ("朗读作业", "不必朗读，请默写课文。"),
        ("阅读理解", "分析朗读的作用。"), ("作业", "朗读时应注意哪些问题？"),
        ("简答题", "读一读：他很认真。摘出形容词。"),
        ("朗读作业", "朗读作业：请默写文中的一段。"),
        ("背诵题", "背诵全文。"), ("简答题", "请概括作者的情感。"),
        ("朗读任务", "请有感情地读第一段。"), ("朗诵", "朗诵第二段。"),
        ("练习", "请对照教材朗读第三段。"), ("朗读题", "大声读第四段。"),
        ("解答题", "请有感情地朗读第五段。"),
        *[("朗读", f"朗读第{i}段。") for i in range(6, 10)],
    ]
    private = [dict(type=t, stem=s, knowledge_point="秋天的怀念", answer="参考答案") for t, s in questions]
    assert client.post("/api/homework/bank", json=dict(subject="语文", grade="七年级", questions=private)).is_success
    for q in [private[-1], dict(type="诵读练习", stem="诵读课文开头。", knowledge_point="秋天的怀念", answer="读准字音。")]:
        db.execute("INSERT INTO shared VALUES(?,?,?,?,?)",
                   ("语文", "七年级", q["stem"], q["answer"], json.dumps(q, ensure_ascii=False)))
    return {s for _, s in questions[10:]}


@pytest.mark.parametrize("pool,total", [("private", 9), ("school", 2), ("all", 10)])
def test_browse_before_pagination_and_draw(client, banks, pool, total):
    params = dict(READ, pool=pool)
    page = client.get(EXAM+"browse", params=params).json()
    assert page["total"] == total and page["target_type"] == READ["target_type"]
    rows = page["items"]
    if total > 8:
        assert len(rows) == 8
        rows += client.get(EXAM+"browse", params=dict(params, page=2)).json()["items"]
    assert len({q["stem"] for q in rows}) == total
    assert {q["stem"] for q in rows} <= banks | {"诵读课文开头。"}
    if pool == "private":
        assert {q["stem"] for q in rows} == banks
    payload = dict(params, title="课文朗读", count=total)
    draw = client.post(EXAM+"draw", json=payload).json()["questions"]
    assert {q["stem"] for q in rows} == {q["stem"] for q in draw}
    assert all(q["type"] == "朗读作业" and q["custom_type"] is True for q in rows + draw)
    assert client.post(EXAM+"draw", json=dict(payload, exclude_stems=[draw[0]["stem"]])).status_code == 400
    assert client.get(EXAM+"browse", params=dict(params, keyword="根本不存在")).json()["total"] == 0


@pytest.mark.parametrize("pool", ["private", "school", "all", "local"])
def test_skill_draw_same_type_only(client, banks, pool, tmp_path, monkeypatch):
    (tmp_path / "SKILL.md").write_text("测试", encoding="utf8")
    bank = tmp_path / "local.json"
    bank.write_text("[]", encoding="utf8")
    monkeypatch.setattr(skill, "ROOT", tmp_path)
    monkeypatch.setattr(skill, "BANK", bank)
    row = dict(grade=7, subject="语文", id="local1", topic="秋天的怀念", answer="读准字音。",
               explanation="把握语气。", source="教材", difficulty="基础")
    monkeypatch.setattr(skill, "_resources", lambda *_: (None, [
        dict(row, type="朗诵任务", stem="请朗诵母亲说的话。"),
        dict(row, type="选择题", stem="朗读的正确方法是什么？A. 甲 B. 乙")]))
    payload = dict(READ, pool=pool, title="《秋天的怀念》课后练习", count=1, homework_skill=True)
    response = client.post(EXAM+"draw", json=payload)
    assert response.is_success, response.text
    q, = response.json()["questions"]
    assert q["type"] == "朗读作业" and q["custom_type"] and q["submission_mode"] == "offline"
    assert q["stem"] in banks | {"诵读课文开头。", "请朗诵母亲说的话。"}
    assert pool == "all" or q["pool"] == pool
    assert client.post(EXAM+"draw", json=dict(payload, target_type="仿写题")).status_code == 400


def test_calculation_never_draws_generic_solution_or_choice(client):
    rows = [("计算题", "求 1+2 的值。"), ("解答题", "计算：3×5。"),
            ("解答题", "证明两角相等。"), ("选择题", "计算结果是几？A.3 B.5")]
    qs = [dict(type=t, stem=s, answer="参考答案", knowledge_point="运算") for t, s in rows]
    assert client.post("/api/homework/bank", json={"subject":"数学", "questions":qs}).is_success
    params = dict(pool="private", subject="数学", target_type="计算题")
    page = client.get(EXAM+"browse", params=params).json()
    draw = client.post(EXAM+"draw", json=dict(params, count=2)).json()["questions"]
    for batch in (page["items"], draw):
        assert {q["stem"] for q in batch} == {s for _, s in rows[:2]}
        assert all(q["type"] == "计算题" and q["custom_type"] for q in batch)
    old = client.get(EXAM+"browse", params={"question_type":"solution"}).json()
    assert old["total"] == 3 and all(q["type"] == "解答题" for q in old["items"])
