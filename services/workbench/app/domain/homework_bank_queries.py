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


def _family(label):
    name = re.sub(r"\s+", "", label or "").casefold()
    root = re.sub(r"(?:任务|作业|练习|训练|题)+$", "", name) or name
    if root in {"朗读", "朗诵", "诵读", "课文朗读", "有感情朗读", "有感情地朗读"}:
        return "朗读"
    return root


def matches_target(label, stem, target):
    """题库浏览和抽题共用。只有粗粒度题型才可通过题干中的明确指令细分。"""
    family = _family(target)
    same = _family(label) == family
    if not same and label not in (None, "", "题目", "练习", "作业", "基础", "综合", "解答题", "简答题", "问答题", "solution", "short"):
        return False
    if family not in ("朗读", "计算"):
        return same
    if re.search(r"(?<![a-z])A\s*[.．、:：)）].*?(?<![a-z])B\s*[.．、:：)）]", stem, re.I | re.S):
        return False
    if family == "计算":
        return same or bool(re.search(r"(?:^|[，。；：:\n])\s*(?:请)?(?:用.{1,12})?计算(?=[：:\s(（\d+\-−])", stem))
    stem = re.sub(r"^\s*【?(?:朗读|朗诵|诵读)(?:作业|任务|训练|题|练习)?(?:】|[：:])\s*", "", stem)
    if re.search(r"(?:不必|无需|不用|不要求|不需要|不要|禁止)(?:出声)?(?:朗读|朗诵|诵读)", stem):
        return False
    if same:
        # 同类题型可用“读一读”等简略指令，普通简答题的“读一读”可能只是阅读材料。
        return bool(re.search(r"读一读|读出|朗[读诵]|诵读|跟读|用声音表现|读[一两三]遍|读[给清准]|[地拍群声]读|read aloud", stem, re.I))
    return bool(re.search(
        r"(?:^|[，。；：:\n]|请|教材|课本|第一人称)\s*(?:独立|出声|有感情地?|大声地?|反复|流利地|分角色)?"
        r"(?:朗读|朗诵|诵读|出声读|大声地?读|有感情地?读|读给.{1,8}听)"
        r"(?!时|的|中|技巧|方法|要求|要点|应|有何|有什|作业|任务)", stem))


def as_target(q, target):
    row = {**q, "type": target, "custom_type": True}
    if _family(target) == "朗读":
        row["submission_mode"] = "offline"
    return row


def contents(row):
    return {**json.loads(row["question"]), "subject": row["subject"], "grade": row["grade"]}


def scope_topics(scope, subject):
    if subject.strip() != "数学" or "《" in scope:
        return [scope]
    return re.split(r"(?<=[\u4e00-\u9fff]{2})\s*与\s*(?=[\u4e00-\u9fff]{2})", scope)


def browse_query(db, table, access, params, *, subject, grade, scope, keyword, question_type="", target_type=""):
    # table、access 仅由服务路由固定传入；教师输入一律作为绑定参数。
    grades = "CASE WHEN trim(grade) IN ('','未知','未标注') THEN '未标注年级' ELSE trim(grade) END"
    base = f" FROM {table} WHERE {access}"
    subjects = [r["subject"] for r in db.query("SELECT DISTINCT subject" + base + " ORDER BY subject", params)]
    grade_options = [r["label"] for r in db.query(f"SELECT DISTINCT {grades} AS label" + base + " ORDER BY label", params)]
    values = list(params)
    if target_type:
        with db.transaction() as conn:
            conn.create_function("homework_target_type", 3, matches_target, deterministic=True)
        base += " AND homework_target_type(json_extract(question,'$.type'),stem,?)"
        values.append(target_type)
    elif question_type:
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
    for terms, fields in (
        (scope_topics(scope.strip(), subject), ("source_scope", "knowledge_point", "source", "tags", "stem")),
        ([keyword.strip()], ("stem", "answer", "explanation", "knowledge_point", "type", "source", "source_scope", "tags")),
    ):
        if terms[0]:
            columns = ["subject", *(f"COALESCE(json_extract(question,'$.{field}'),'')" for field in fields)]
            match = "instr(lower(" + " || ' ' || ".join(columns) + "),lower(?))>0"
            base += " AND (" + " OR ".join([match] * len(terms)) + ")"
            values.extend(terms)
    return subjects, grade_options, base, values


def browse_item(row, question_type, target_type):
    item = contents(row)
    if target_type:
        return as_target(item, target_type)
    if question_type:
        item["type"] = TYPES[question_type]
    return item


def browse_page(db, table, access, params, *, subject, grade, scope, keyword, page, question_type="", page_size=8, target_type=""):
    subjects, grade_options, base, values = browse_query(
        db, table, access, params, subject=subject, grade=grade, scope=scope, keyword=keyword,
        question_type=question_type, target_type=target_type)
    total = db.scalar("SELECT COUNT(*)" + base, values)
    size = page_size
    pages = (total + size - 1) // size
    page = min(max(1, page), max(1, pages))
    rows = db.query("SELECT subject,grade,question" + base + " ORDER BY subject,grade,stem,answer,rowid LIMIT ? OFFSET ?",
                    [*values,size,(page-1)*size])
    items = [browse_item(r, question_type, target_type) for r in rows]
    return {"items": items, "question_type":question_type, **({"target_type":target_type} if target_type else {}),
            "total": total, "page": page, "pages": pages,
            "page_size": size, "subjects": subjects, "grades": grade_options}


def candidate_batch(db, table, access, params, subject, after):
    rows = db.query(f"SELECT rowid AS seq,subject,grade,question FROM {table} WHERE {access} AND subject=? AND rowid>? "
                    "ORDER BY rowid LIMIT 64", (*params,subject,after))
    return {"items": [contents(r) for r in rows], "next_after": rows[-1]["seq"] if len(rows)==64 else None}
