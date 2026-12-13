"""班级和个人的作业记录，以及可打印的逐题复核明细。"""
import json
import re
from collections import Counter
from io import BytesIO

from app.core.errors import BadRequest, NotFound
from app.domain.teaching import homework_set


def class_patterns(db, set_id):
    paper = homework_set.get_set(db,set_id)
    rows = db.query("""SELECT s.questions,g.grade FROM homework_sets s JOIN homework_submissions g ON g.set_id=s.id
                       WHERE s.status!='cancelled' AND s.class_id=? AND s.subject=? AND s.document_kind=? AND ((?=0 AND s.test_owner='') OR (?=1 AND s.id=?)) AND g.grade_status='confirmed' AND g.grade_published_at!=''""",
                    (paper["class_id"],paper["subject"],paper["document_kind"],paper["test_mode"],paper["test_mode"],paper["id"]))
    points,questions = {},{}
    for row in rows:
        source = {q["no"]:q for q in json.loads(row["questions"])}
        for m in json.loads(row["grade"]):
            q=source.get(m["no"])
            if not q or m["max"]<=0:
                continue
            entry=questions.setdefault((q["stem"],q["answer"]),{"stem":q["stem"],"samples":0,"missed":0,"score":0,"max":0})
            entry["samples"]+=1
            entry["missed"]+=int(m["score"]<m["max"])
            entry["score"]+=m["score"]
            entry["max"]+=m["max"]
            for label in set(x.strip() for x in re.split(r"[,，、;；]",q.get("knowledge_point","")) if x.strip()) or {"未标注知识点"}:
                point=points.setdefault(label,{"name":label,"score":0,"max":0})
                point["score"]+=m["score"]
                point["max"]+=m["max"]
    return {"submissions":len(rows),"mistakes":sorted((q for q in questions.values() if q["missed"]),
            key=lambda q:(-q["missed"],q["score"]/q["max"],q["stem"]))[:20],
            "points":sorted(points.values(),key=lambda q:q["score"]/q["max"])}


def student_report(db, set_id, student_id):
    paper = homework_set.get_set(db, set_id)
    student = db.query_one("SELECT name FROM class_edu_students WHERE id=? AND class_id=? AND deleted_at IS NULL",
                           (student_id, paper["class_id"]))
    if not student:
        raise NotFound("本班学生")
    rows = db.query("""SELECT g.grade,g.total_score,g.max_score,g.confirmed_at,s.scope,s.questions,s.id
                       FROM homework_submissions g JOIN homework_sets s ON s.id=g.set_id
                       WHERE s.status!='cancelled' AND g.student_id=? AND s.class_id=? AND s.subject=? AND s.document_kind=? AND ((?=0 AND s.test_owner='') OR (?=1 AND s.id=?)) AND g.grade_status='confirmed' AND g.grade_published_at!=''
                       ORDER BY g.confirmed_at, s.id""", (student_id, paper["class_id"], paper["subject"], paper["document_kind"],paper["test_mode"],paper["test_mode"],paper["id"]))
    misses = []
    trend = []
    points = Counter()
    for row in rows:
        trend.append({"scope":row["scope"], "at":row["confirmed_at"], "score":row["total_score"], "max":row["max_score"]})
        questions = {q["no"]:q for q in json.loads(row["questions"])}
        for mark in json.loads(row["grade"]):
            if mark["score"] >= mark["max"] or mark["no"] not in questions:
                continue
            q = questions[mark["no"]]
            name = q.get("knowledge_point") or "未标注知识点"
            points[name] += 1
            misses.append({"scope":row["scope"],"stem":q["stem"],"answer":q["answer"], "explanation":q.get("explanation",""),
                           "point":name,"score":mark["score"],"max":mark["max"]})
    return {"name":student["name"], "trend":trend, "missed":list(reversed(misses)),
            "weak_points":[{"name":name,"count":n} for name,n in points.most_common()]}


def grade_document(db, set_id, sid):
    from docx import Document
    from app.domain.teaching.homework_file import add_homework_text
    from app.domain.teaching.homework_grading import review_steps
    paper = homework_set.get_set(db, set_id)
    row = db.query_one("""SELECT g.*,s.name FROM homework_submissions g LEFT JOIN class_edu_students s ON s.id=g.student_id
                          WHERE g.set_id=? AND g.id=?""", (set_id,sid))
    if not row:
        raise NotFound("学生提交")
    if row["grade_status"] == "submitted":
        raise BadRequest("尚无批改结果")
    doc = Document()
    doc.add_heading(("试卷" if paper["document_kind"]=="exam" else "作业")+"批改明细", 0)
    doc.add_paragraph(f"{paper['scope']}　{row['name'] or '学生'}　总分 {row['total_score']:g} / {row['max_score']:g}")
    answers = {a["no"]:a["answer"] for a in json.loads(row["answers"])}
    marks = {m["no"]:review_steps(m) for m in json.loads(row["grade"])}
    for q in paper["questions"]:
        m = marks.get(q["no"])
        if not m:
            continue
        doc.add_heading(f"第 {q['no']} 题　{m['score']:g} / {m['max']:g}", level=2)
        add_homework_text(doc.add_paragraph(),q["stem"])
        add_homework_text(doc.add_paragraph(),"学生作答　" + (answers.get(q["no"]) or "未作答"))
        add_homework_text(doc.add_paragraph(),"参考答案　" + q["answer"])
        for text in (m.get("rationale"), m.get("teacher_comment")):
            if text:
                doc.add_paragraph(text)
        for step in m.get("steps") or []:
            doc.add_paragraph(f"{step['label']}　{step['score']:g}")
        if m.get("suggested_steps"):
            doc.add_paragraph("AI 原建议步骤分（改分前）")
            for step in m["suggested_steps"]:
                doc.add_paragraph(f"{step['label']}　{step['score']:g}")
    events = db.query("SELECT * FROM homework_grade_events WHERE submission_id=? ORDER BY id", (sid,))
    if events:
        doc.add_heading("批改与复核记录", level=1)
        for event in events:
            label = "确认" if event["status"] == "confirmed" else "评分"
            grades = json.loads(event["grade"])
            detail = "；".join(f"第{m['no']}题 {m['score']:g}/{m['max']:g}" +
                              ("　"+m["teacher_comment"] if m.get("teacher_comment") else "") for m in grades)
            doc.add_paragraph(f"{event['recorded_at']}　{label}　{detail}")
    output = BytesIO()
    doc.save(output)
    return output.getvalue()
