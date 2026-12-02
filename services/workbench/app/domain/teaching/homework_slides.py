"""作业讲评只使用套题内容与已确认的逐题得分。"""

import json
import re
import unicodedata
from io import BytesIO

from app.core.errors import BadRequest
from app.domain.teaching import homework_set


def review_insights(db, set_id: str, *, published_only: bool = False) -> dict:
    paper = homework_set.get_set(db, set_id)
    questions = {
        q["no"]: {"no": q["no"], "stem": q["stem"], "answer": q["answer"],
                  "explanation": q.get("explanation", ""), "knowledge_point": q.get("knowledge_point", ""),
                  "samples": 0, "missed": 0, "score": 0.0, "max_score": 0.0, "error_types": {}}
        for q in paper["questions"]
    }
    rows = db.query(
        "SELECT grade,answers FROM homework_submissions WHERE set_id = ? AND grade_status = 'confirmed'"
        + (" AND grade_published_at != ''" if published_only else ""), (set_id,)
    )
    bands = [0, 0, 0, 0]
    totals = []
    for row in rows:
        score_sum = max_sum = 0.0
        answers = {item["no"]: item["answer"] for item in json.loads(row["answers"])}
        for grade in json.loads(row["grade"]):
            question = questions.get(grade["no"])
            maximum = float(grade.get("max", 1))
            if question is None or maximum <= 0:
                continue
            score = float(grade["score"])
            question["samples"] += 1
            question["missed"] += int(score < maximum)
            if score < maximum:
                reason = ("未作答" if not answers.get(grade["no"], "").strip() else
                          "步骤或要点未得满分" if grade.get("kind") == "subjective" else "客观题答案不符")
                types = question["error_types"]
                types[reason] = types.get(reason, 0) + 1
            question["score"] += score
            question["max_score"] += maximum
            score_sum += score
            max_sum += maximum
        if max_sum:
            rate = score_sum / max_sum
            totals.append(score_sum)
            bands[sum(rate >= bound for bound in (0.6, 0.8, 0.9))] += 1
    points = {}
    for question in questions.values():
        labels = [s.strip() for s in re.split(r"[,，、;；]", question["knowledge_point"]) if s.strip()]
        for label in dict.fromkeys(labels or ["未标注知识点"]):
            bucket = points.setdefault(label, {"name": label, "score": 0.0, "max_score": 0.0})
            bucket["score"] += question["score"]
            bucket["max_score"] += question["max_score"]
    return {"set_id": set_id, "confirmed": len(rows), "questions": list(questions.values()),
            "knowledge": list(points.values()), "bands": bands,
            "mean": round(sum(totals)/len(totals), 2) if totals else None,
            "min": min(totals, default=None), "max": max(totals, default=None),
            "pass_rate": sum(bands[1:])/len(totals) if totals else None,
            "excellent_rate": bands[3]/len(totals) if totals else None}


def _lines(text: str, width: int = 66) -> list[str]:
    """按显示宽度折行，让题干、答案、解析能分多页完整保留。"""
    result = []
    for line in text.splitlines():
        current, used = "", 0
        for char in line.expandtabs(4):
            size = 2 if unicodedata.east_asian_width(char) in "WFA" else 1
            if used + size > width:
                result.append(current)
                current, used = "", 0
            current += char
            used += size
        result.append(current)
    return result


def build_review_slides(db, set_id: str, question_nos: list[int], *, published_only: bool = False) -> bytes:
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.util import Inches, Pt

    if (not isinstance(question_nos, list) or not 1 <= len(question_nos) <= 60
            or any(type(n) is not int for n in question_nos) or len(set(question_nos)) != len(question_nos)):
        raise BadRequest("请选择 1 至 60 道不同的题目", code="bad_review_questions")
    insights = review_insights(db, set_id, published_only=published_only)
    selected = {q["no"]: q for q in insights["questions"]}
    if any(no not in selected for no in question_nos):
        raise BadRequest("所选题号不在本套试卷内", code="bad_review_questions")
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.33), Inches(7.5)
    deck.core_properties.title = "作业错题讲评"
    deck.core_properties.author = "教师工作台"

    def text_box(slide, y, height, text, size, *, bold=False, muted=False):
        frame = slide.shapes.add_textbox(Inches(0.85), Inches(y), Inches(11.65), Inches(height)).text_frame
        frame.word_wrap = True
        frame.text = text
        for p in frame.paragraphs:
            p.font.name = "Microsoft YaHei"
            p.font.size = Pt(size)
            p.font.bold = bold
            p.font.color.rgb = RGBColor.from_string("5A6068" if muted else "202328")
            p.line_spacing = 1.15

    def add_page(title, body, context):
        lines = _lines(body)
        for start in range(0, max(1, len(lines)), 8):
            slide = deck.slides.add_slide(deck.slide_layouts[6])
            text_box(slide, 0.54, 0.75, title + ("（续）" if start else ""), 30, bold=True)
            text_box(slide, 1.46, 0.65, context, 16, muted=True)
            text_box(slide, 2.22, 4.34, "\n".join(lines[start:start + 8]), 22)
            text_box(slide, 6.76, 0.4, "教师预览", 12, muted=True)

    for no in question_nos:
        q = selected[no]
        summary = (f'已统计 {q["samples"]} 份，{q["missed"]} 份未获满分，本题得分率 {q["score"]/q["max_score"]:.1%}'
                   if q["max_score"] else "试题讲解 · 尚无本题成绩")
        add_page(f"第 {no} 题", q["stem"], summary)
        solution = "参考答案\n" + q["answer"]
        if q["explanation"]:
            solution += "\n\n解析\n" + q["explanation"]
        if q["knowledge_point"]:
            solution += "\n\n知识点\n" + q["knowledge_point"]
        add_page(f"第 {no} 题讲解", solution, summary)
    output = BytesIO()
    deck.save(output)
    return output.getvalue()
