"""题库分页与游标查询。教师端及校内中心独立安装，均使用相同的 SQLite 查询。"""
import json
import re

TYPES = {"choice": "选择题", "fill": "填空题", "solution": "解答题", "true_false": "判断题"}


def classify(label,stem,kind):
    label = label or ""
    if label in {"判断题", "判断", "是非题", "正误题", "true_false"}:
        return "true_false"
    if "选择" in label or label in {"choice", "单选", "多选", "单选题", "多选题"}:
        return "choice"
    if "填空" in label or label == "fill":
        return "fill"
    if label in {"解答题", "简答题", "计算题", "证明题", "应用题", "问答题", "solution", "short"}:
        return "solution"
    # 旧题库有只标“练习”的题。优先识别已有选项、作答空格，再看主观题标记。
    if re.search(r"A[.．、)）]", stem, re.I) and re.search(r"B[.．、)）]", stem, re.I):
        return "choice"
    if re.search(r"[_＿]{2,}|[（(]\s*[)）]|^\s*填空", stem):
        return "fill"
    if re.search(r"(?:计算|化简|解方程|证明|求解|求值|列式|简答|说明理由|写出.{0,8}(?:过程|步骤))", stem):
        return "solution"
    return "solution" if kind == "subjective" else None


def question_type(q):
    return classify(q.get("type"),q["stem"],q.get("kind"))


def contents(row):
    return {**json.loads(row["question"]), "subject": row["subject"], "grade": row["grade"]}


def browse_page(db, table, access, params, *, subject, grade, scope, keyword, page, question_type="", page_size=8):
    # table、access 仅由服务路由固定传入；教师输入一律作为绑定参数。
    grades = "CASE WHEN trim(grade) IN ('','未知','未标注') THEN '未标注年级' ELSE trim(grade) END"
    base = f" FROM {table} WHERE {access}"
    subjects = [r["subject"] for r in db.query("SELECT DISTINCT subject" + base + " ORDER BY subject", params)]
    grade_options = [r["label"] for r in db.query(f"SELECT DISTINCT {grades} AS label" + base + " ORDER BY label", params)]
    values = list(params)
    if question_type:
        with db.transaction() as conn:
            conn.create_function("homework_exam_type",3,classify,deterministic=True)
        base += " AND homework_exam_type(json_extract(question,'$.type'),stem,json_extract(question,'$.kind'))=?"
        values.append(question_type)
    if subject.strip():
        base += " AND subject=?"
        values.append(subject.strip())
    if grade.strip():
        base += f" AND {grades}=?"
        values.append(grade.strip())
    for query, fields in ((scope, ("source_scope", "knowledge_point", "source", "tags", "stem")),
                          (keyword, ("stem", "answer", "explanation", "knowledge_point", "type", "source", "source_scope", "tags"))):
        if query.strip():
            columns = ["subject", *(f"COALESCE(json_extract(question,'$.{field}'),'')" for field in fields)]
            base += " AND instr(lower(" + " || ' ' || ".join(columns) + "),lower(?))>0"
            values.append(query.strip())
    total = db.scalar("SELECT COUNT(*)" + base, values)
    size = page_size
    pages = (total + size - 1) // size
    page = min(max(1, page), max(1, pages))
    rows = db.query("SELECT subject,grade,question" + base + " ORDER BY subject,grade,stem,answer,rowid LIMIT ? OFFSET ?",
                    [*values,size,(page-1)*size])
    items = [contents(r) for r in rows]
    if question_type:
        for q in items:
            q["type"] = TYPES[question_type]
    return {"items": items, "question_type":question_type, "total": total, "page": page, "pages": pages,
            "page_size": size, "subjects": subjects, "grades": grade_options}


def candidate_batch(db, table, access, params, subject, after):
    rows = db.query(f"SELECT rowid AS seq,subject,grade,question FROM {table} WHERE {access} AND subject=? AND rowid>? "
                    "ORDER BY rowid LIMIT 64", (*params,subject,after))
    return {"items": [contents(r) for r in rows], "next_after": rows[-1]["seq"] if len(rows)==64 else None}
