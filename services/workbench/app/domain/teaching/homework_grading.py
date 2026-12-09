"""作业回收与批改。

- 客观题：规则批改（归一化后比对），全自动；
- 主观题：先去标识（学生姓名/手机号/证件号/邮箱），再交大模型给“建议得分 + 依据”；
- 教师确认后才落库为成绩，并把错题写进学生错题历史（供下次出题使用）。
"""

from __future__ import annotations

import concurrent.futures
import hashlib
import json
import math
import re
import uuid
from fractions import Fraction

import httpx

from app.core.clock import now_iso
from app.core.db import Database
from app.core.errors import BadRequest, Conflict, NotFound
from app.domain import state
from app.domain.center import Center
from app.domain.teaching import homework_set

PHONE = re.compile(r"1[3-9]\d{9}")
ID_CARD = re.compile(r"\b\d{17}[\dXx]\b")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
LLM_MODEL = "deepseek-flash"


def _load_set(db: Database, set_id: str) -> dict:
    data = homework_set.get_set(db, set_id)
    if data["status"] != "confirmed":
        raise Conflict("套题确认后才能回收与批改", code="not_confirmed")
    return data


def save_submission(db: Database, set_id: str, student_id: str, answers: list[dict], *, from_receipt: bool = False, received_at: str | None = None) -> dict:
    data = _load_set(db, set_id)
    from .homework_submission_mode import require_upload
    valid = {int(question["no"]) for question in require_upload(data["questions"])}
    offline = {q["no"] for q in data["questions"]}-valid
    cleaned = []
    seen = set()
    if not isinstance(answers, list):
        raise BadRequest("请按题号提交答案")
    for item in answers or []:
        if not isinstance(item, dict):
            raise BadRequest("请按题号提交答案")
        try:
            if not re.fullmatch(r"[0-9]{1,3}", str(item.get("no"))):
                raise ValueError
            no = int(item.get("no"))
        except (TypeError, ValueError):
            raise BadRequest("题号必须是数字", code="bad_question_no") from None
        if no in offline:
            continue
        if no not in valid:
            raise BadRequest(f"套题里没有第 {no} 题", code="unknown_question")
        if no in seen:
            raise BadRequest(f"第 {no} 题重复，请核对题号")
        seen.add(no)
        cleaned.append({"no": no, "answer": str(item.get("answer") or "")[:4000]})
    if not cleaned and not from_receipt:
        raise BadRequest("提交的答案为空", code="empty_answers")
    from app.domain.teaching.homework_delivery import check_submission
    stamp = received_at or now_iso()
    late = int(check_submission(db, set_id, student_id, stamp))
    if not db.scalar("SELECT 1 FROM class_edu_students WHERE id=? AND class_id=? AND deleted_at IS NULL", (student_id, data["class_id"])):
        raise BadRequest("请选择本班学生")
    if data["student_id"] and student_id != data["student_id"]:
        raise BadRequest("该学生不在本次作业范围内")
    submission_id = uuid.uuid4().hex
    count = db.execute(
        """INSERT INTO homework_submissions (id,set_id,student_id,answers,submitted_at,is_late)
           SELECT ?,?,?,?,?,? WHERE ? OR NOT EXISTS (
               SELECT 1 FROM homework_attempt_claims WHERE set_id=? AND student_id=?)
           ON CONFLICT(set_id,student_id) DO NOTHING""",
        (submission_id, set_id, student_id, json.dumps(cleaned, ensure_ascii=False), stamp, late,
         from_receipt, set_id, student_id),
    )
    if not count:
        raise Conflict("这位学生已经提交过本次作业。老师打回后可以重新提交。", code="already_submitted")
    return _submission_view(db, submission_id)


def list_submissions(db: Database, set_id: str) -> dict:
    rows = db.query("SELECT * FROM homework_submissions WHERE set_id = ? ORDER BY submitted_at", (set_id,))
    return {"items": [_submission_view(db, str(row["id"]), row=row) for row in rows]}


def _rule_grade(reference: str, answer: str, question_type: str = "", subject: str = "") -> bool | None:
    def words(text):
        return " ".join(text.translate(str.maketrans("，。：", ",.:")).split())
    if words(reference) == words(answer):
        return True
    if "选" in question_type and re.fullmatch(r"[A-Ha-h,，、\s]+", reference):
        if not re.fullmatch(r"[A-Ha-h,，、\s]+", answer):
            return None
        def options(value):
            return sorted(re.findall(r"[A-H]", value.upper()))
        return options(reference) == options(answer)
    if subject == "英语" and words(reference).casefold() == words(answer).casefold():
        return None
    def number(text):
        text = text.strip().lower().replace("−", "-").replace("％", "%")
        text = re.sub(r"\s*([/{}%])\s*", r"\1", text)
        if text.startswith("$") and text.endswith("$"):
            text = text[1:-1]
        text = re.sub(r"^\\frac\{([+-]?\d{1,64})\}\{(\d{1,64})\}$", r"\1/\2", text)
        if not re.fullmatch(r"[+-]?(?:\d{1,64}(?:/\d{1,64}|\.\d{0,64})?|\.\d{1,64})(?:e[+-]?\d{1,2})?%?", text):
            return None
        try:
            return Fraction(text.rstrip("%")) / (100 if text.endswith("%") else 1)
        except (ValueError, ZeroDivisionError):
            return None
    left, right = number(reference), number(answer)
    if left is not None and right is not None:
        denom = min(1, abs(left), abs(right))
        tolerance = denom / Fraction(1000000) if denom > 0 else Fraction(1, 1000000000)
        return left == right or abs(left - right) < tolerance
    if subject == "数学" and any(re.search(r"\d", value) and re.search(r"[a-zA-Z\u4e00-\u9fff+*/×÷^=()]", value) for value in (reference, answer)):
        return None
    return False


def _solution_score(question, answer, subject):
    """对明确要求列全数值解的数学题，按正确解个数计分。"""
    stem=question["stem"]
    reference=question["answer"]
    if subject!="数学" or "选" in str(question.get("type","")) or re.search(r"任写|任选|任举|任取|任意一|举例|例如|写出一个",stem):
        return None
    if not re.search(r"(?:所有|全部|各个|两个)(?:可能)?(?:的)?(?:整数|实数|数值|数|解|根|取值)|解(?:下列|这个)?方程|方程.{0,80}(?:的解|的根)|求.{0,12}解集|(?:的值|的取值|表示的数)(?:是|为|有)|求.{0,30}的(?:可能)?值",stem):
        return None
    def values(text):
        text=text.strip().strip("{}｛｝。").replace("−","-")
        parts=re.split(r"\s*(?:或者|或|和|与|、|，|,|；|;)\s*",text)
        result=set()
        for part in parts:
            part=re.sub(r"^[A-Za-z](?:_[12]|[₁₂12])?\s*[=＝]\s*","",part).strip()
            if not re.fullmatch(r"[+-]?(?:\d{1,32}(?:/\d{1,32}|\.\d{1,32})?|\.\d{1,32})",part):
                return None
            try:
                result.add(Fraction(part))
            except ZeroDivisionError:
                return None
        return result
    expected, actual=values(reference),values(answer)
    if not expected or len(expected)<2 or not actual:
        return None
    if actual-expected and actual&expected:
        return None,"作答同时包含正确解和额外解，请核对"
    hits=len(expected&actual)
    return round(hits*float(question.get("score",1))/len(expected),3),f"写对 {hits} 个解，共 {len(expected)} 个解"


def _verdict(score: float, maximum: float) -> str:
    return "correct" if score == maximum else "wrong" if score == 0 else "partial"


def _explicit_math_step(question, answer, data):
    """只有单条结论与原解、末项量规都一致，且其余要点明确缺失时，才直接给步骤分。"""
    if data.get("subject") != "数学" or question.get("explanation") or question.get("type") != "解答题":
        return None
    def notation(value):
        return re.sub(r"[ \t]*([+=-])[ \t]*", r"\1", value.strip().translate(str.maketrans("＝−－：", "=--:")))
    equality = notation(answer)
    form = re.fullmatch(r"([a-z])(?:([+-])([a-z]))?=(-?(?:0|[1-9][0-9]{0,5}))", equality)
    if not form or form[1] == form[3]:
        return None
    solution, marker, rubric = notation(question["answer"]).partition("评分要点:")
    if not marker or "分" in solution or re.search(r"得分|扣分|给分|计分", question["stem"]):
        return None
    clauses = re.split(r"[，,。；;\n]", solution.rstrip("。 \n"))
    if re.sub(r"^(?:因此|所以|故|则|可得|得到)\s*", "", clauses[-1].strip()) != equality:
        return None

    steps = []
    assignments = {}
    reason_pattern = (r"(?:说明|解释|论证|证明)(?:(?:绝对值|平方)(?:的)?(?:非负性?|不小于0)|"
                      r"(?:函数|数列|图形)的(?:对称性|单调性)|(?:加法|乘法)的?(?:交换律|结合律|分配律))|"
                      r"(?:说明|解释|列举|列出|写明)(?:所用的?|使用的?|计算的?|推理的?)?(?:理由|依据|定理名称|运算律名称)")
    has_reason = False
    parts = re.split(r"[，,；;]", rubric.strip().rstrip("。"))
    for i, part in enumerate(parts):
        item = re.fullmatch(r"(.+?)\s*得\s*([1-9][0-9]?(?:\.\d{1,2})?|0\.\d{1,2})\s*分", part.strip())
        if not item or Fraction(item[2]) <= 0:
            return None
        label = item[1].strip()
        expression = re.sub(r"^(?:求出|算出|得到|写出)\s*", "", label)
        if i == len(parts) - 1:
            if expression != equality:
                return None
        elif re.fullmatch(r"[a-z]=-?(?:0|[1-9][0-9]{0,5})", expression):
            variable = expression[0]
            if variable in assignments or (not form[2] and form[1] == variable) or not re.search(
                rf"(?<![a-zA-Z0-9=+\-]){re.escape(expression)}(?![a-zA-Z0-9.+\-/=])", solution
            ):
                return None
            assignments[variable] = int(expression[2:])
        elif not has_reason and re.fullmatch(reason_pattern, label):
            has_reason = True
        else:
            return None
        steps.append((label, Fraction(item[2])))
    if form[2]:
        if set(assignments) != {form[1], form[3]}:
            return None
        result = assignments[form[1]] + (1 if form[2] == "+" else -1) * assignments[form[3]]
        if result != int(form[4]):
            return None
    maximum = Fraction(str(question.get("score", 1)))
    total = sum(points for _, points in steps)
    if len(steps) < 2 or (total != maximum and not (maximum == 1 and data.get("document_kind", "homework") == "homework")):
        return None
    awarded = round(float(steps[-1][1] * maximum / total), 3)
    if not 0 < awarded < maximum:
        return None
    return {"no": question["no"], "kind": "subjective", "verdict": "partial", "score": awarded,
            "max": float(maximum), "steps": [{"label": label, "score": awarded if i == len(steps)-1 else 0.0}
                                             for i, (label, _) in enumerate(steps)],
            "rationale": f"写出了 {equality}，按量规获得结论分。其他评分步骤未写出。"}


def _deidentify(db: Database, class_id: str, text: str, names: list[str]) -> str:
    value = PHONE.sub("[手机号]", text)
    value = ID_CARD.sub("[证件号]", value)
    value = EMAIL.sub("[邮箱]", value)
    for name in names:
        if len(name) >= 2:
            value = value.replace(name, "[学生]")
    return value


def _class_student_names(db: Database, class_id: str) -> list[str]:
    rows = db.query("SELECT name FROM class_edu_students WHERE class_id = ?", (class_id,))
    return [str(row["name"]) for row in rows if str(row["name"]).strip()]


def _score_response(center: Center, token: str, body: dict) -> dict:
    if not center.enabled() or not token:
        return {}
    try:
        response = httpx.post(center.url + "/api/llm/v1/messages", json=body, timeout=120,
                              headers={"x-api-key":token, "anthropic-version":"2023-06-01", "x-edu-data-class":"private"})
        response.raise_for_status()
        payload = response.json()
        return payload if isinstance(payload,dict) else {}
    except (httpx.HTTPError, ValueError):
        return {}


def _llm_grade(center: Center, token: str, questions: list[dict], answers: dict[int, str], names: list[str]) -> dict[int, dict]:
    payload_questions = []
    for question in questions:
        no = int(question["no"])
        payload_questions.append(
            {
                "no": no,
                "stem": question["stem"],
                "reference_answer": question["answer"],
                "max_score": question.get("score", 1),
                "rubric": question.get("explanation") or "按要点给分",
                "student_answer": answers.get(no, ""),
            }
        )
    prompt = (
        "你是批改助手。对每道主观题按 max_score 和量规给实际分值 points，范围 0 至 max_score，可以有小数。"
        "必须保留输入中的原题号 no，题号可不连续，严禁重新编号。"
        "每个步骤也填写实际得分 points，各步骤之和等于本题得分。返回原题号 no 和一两句依据。"
        "有可辨认的步骤但只满足部分评分要点时，按要点给部分分。不能因为答案与示例措辞不同就扣分。"
        "confidence 为 0 至 1 的判断置信度。只在作答被遮挡、缺页或无法可靠判断时标 incomplete 为 true；"
        "学生清楚写出的错误步骤和漏做的评分要点，可按量规判分。"
        "例如满分 4 分、实际得 2 分，输出 [{\"no\":1,\"points\":2,\"confidence\":0.9,\"rationale\":\"...\","
        "\"steps\":[{\"label\":\"列式\",\"points\":2},{\"label\":\"计算\",\"points\":0}],\"incomplete\":false}]。仅输出 JSON 数组。\n"
        + json.dumps(payload_questions, ensure_ascii=False)
    )
    body = {"model": LLM_MODEL, "max_tokens": 1500, "messages": [{"role": "user", "content": prompt}]}
    result = _score_response(center, token, body)
    text = ""
    for block in result.get("content", []):
        if block.get("type") == "text":
            text += str(block.get("text") or "")
    start = text.find("[")
    end = text.rfind("]")
    if start < 0 or end <= start:
        return {}
    try:
        items = json.loads(text[start : end + 1])
    except ValueError:
        return {}
    graded = {}
    returned = set()
    maxima = {q["no"]:float(q.get("score",1)) for q in questions}
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        try:
            if not re.fullmatch(r"[0-9]{1,3}",str(item.get("no"))):
                continue
            no = int(item.get("no"))
            if no not in maxima:
                continue
            if no in returned:
                graded.pop(no,None)
                continue
            returned.add(no)
            field = "points" if "points" in item else "score"
            scale = maxima[no] if field == "points" else 1
            score = float(item[field]) / scale
            confidence = float(item["confidence"]) if item.get("confidence") is not None else None
            if not 0 <= score <= 1 or confidence is not None and not 0 <= confidence <= 1:
                continue
            steps = []
            for index, step in enumerate(item.get("steps") or [], 1):
                points = float(step.get(field) if isinstance(step, dict) else step) / scale
                if not 0 <= points <= 1:
                    raise ValueError
                label = (step.get("label") if isinstance(step, dict) else "") or f"步骤 {index}"
                steps.append({"label": str(label)[:160], "score": points})
            if steps and not math.isclose(sum(s["score"] for s in steps), score, abs_tol=0.001):
                confidence = 0.0
        except (TypeError, KeyError, ValueError, OverflowError):
            continue
        graded[no] = {"score": score, "confidence": confidence, "steps": steps, "incomplete":item.get("incomplete") is True,
                      "rationale": str(item.get("rationale") or "")[:500]}
    return graded


def mark_answers(db, center, settings, data, questions, rows):
    """按参考答案生成逐题建议，学生登记与成绩写入由调用方处理。"""
    questions = homework_set.upload_questions(questions)
    if not questions:
        return []
    active = {q["no"] for q in questions}
    token = state.session(db, settings).get("token","")
    names = _class_student_names(db, data["class_id"])

    # 阶段一（本地，快）：客观题规则批改，主观题收集起来统一送模型。
    pending: list[tuple[dict, dict, list[dict], list[dict]]] = []
    for row in rows:
        answers = {int(item["no"]): str(item.get("answer") or "") for item in json.loads(row["answers"]) if item["no"] in active}
        details = []
        subjective = []
        for question in questions:
            no = int(question["no"])
            kind = str(question.get("kind") or "objective")
            answer = answers.get(no, "")
            maximum = float(question.get("score", 1))
            if re.fullmatch(r"(?:\[未作答\]|【未作答】|\[已涂销\]|【已涂销】)",answer.strip()):
                details.append({"no":no,"kind":kind,"verdict":"wrong","score":0.0,"max":maximum,
                                "rationale":"已确认作答区空白" if "未作答" in answer else "原作答已涂销且未留下替换答案"})
                continue
            if not answer.strip() or re.search(r"[\[【](?:待核对|看不清|未识别)[\]】]", answer):
                details.append({"no": no, "kind": kind, "verdict": "manual", "score": None,
                                "max": maximum, "review_reason": "unrecognized", "rationale": "未识别答案，请核对学生原件"})
                continue
            if kind == "subjective":
                step = _explicit_math_step(question, answer, data)
                if step is None:
                    subjective.append(question)
                else:
                    details.append(step)
                continue
            solution=_solution_score(question,answer,data.get("subject",""))
            if solution is not None:
                points,reason=solution
                details.append({"no":no,"kind":kind,"verdict":"manual" if points is None else _verdict(points,maximum),
                                "score":points,"max":maximum,"rationale":reason})
                continue
            if "或" in question["answer"] and answer.strip() in re.split(r"\s*(?:或者|或)\s*",question["answer"].strip()):
                optional=re.search(r"任写|任选|任取|任意一|均可|都可以|举例|例如|写出一个",question["stem"])
                details.append({"no":no,"kind":kind,"verdict":"correct" if optional else "manual","score":maximum if optional else None,
                                "max":maximum,"rationale":"符合任一可接受答案" if optional else "请核对该答案是否为可接受的等价表述"})
                continue
            correct = _rule_grade(question["answer"], answer, question.get("type", ""), data.get("subject", ""))
            if correct is None:
                details.append({"no": no, "kind": kind, "verdict": "manual", "score": None, "max": maximum,
                                "rationale": "作答形式与参考答案不同，请教师核对是否可接受"})
                continue
            details.append(
                {
                    "no": no,
                    "kind": "objective",
                    "verdict": "correct" if correct else "wrong",
                    "score": maximum if correct else 0.0,
                    "max": maximum,
                    "rationale": "" if correct else "与参考答案不一致",
                }
            )
        pending.append((row, answers, details, subjective))

    def grade_subjective(item):
        row, answers, details, subjective = item
        if subjective:
            safe_answers = {no: _deidentify(db, data["class_id"], text, names) for no, text in answers.items()}
            model_scores = _llm_grade(center, token, subjective, safe_answers, names)
            for question in subjective:
                no = int(question["no"])
                result = model_scores.get(no)
                maximum = float(question.get("score", 1))
                if result is None:
                    details.append(
                        {
                            "no": no,
                            "kind": "subjective",
                            "verdict": "manual",
                            "score": None,
                            "max": maximum,
                            "rationale": "模型未返回结果，需人工评分",
                        }
                    )
                else:
                    points = round(result["score"] * maximum, 3)
                    review = result["incomplete"] or not result["steps"] or result["confidence"] is None or result["confidence"] < 0.7
                    details.append(
                        {
                            "no": no,
                            "kind": "subjective",
                            "verdict": "manual" if review else _verdict(points, maximum),
                            "score": points,
                            "max": maximum,
                            "confidence": result["confidence"],
                            "steps": [{**s, "score": round(s["score"] * maximum, 3)} for s in result["steps"]],
                            "rationale": ("作答、评分依据或置信度需要教师复核。" if review else "") + result["rationale"],
                        }
                    )
        return row, details

    # 阶段二（网络，慢）：主观题有界并发调用模型，避免逐份串行。
    use_pool = bool(center.enabled() and token and any(item[3] for item in pending))
    if use_pool:
        workers = min(4, max(1, sum(1 for item in pending if item[3])))
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            return list(pool.map(grade_subjective, pending))
    return [grade_subjective(item) for item in pending]


def grade_set(db: Database, center: Center, settings, set_id: str, *, only_submission_ids=None, on_progress=None) -> dict:
    data = _load_set(db, set_id)
    active = homework_set.upload_questions(data["questions"])
    if not active:
        return {"graded":0,"set_id":set_id,"offline_only":True}
    rows = db.query("SELECT * FROM homework_submissions WHERE set_id = ? AND grade_status = 'submitted'", (set_id,))
    if not rows and not db.scalar("SELECT COUNT(*) FROM homework_submissions WHERE set_id = ?", (set_id,)):
        raise BadRequest("还没有提交可批改", code="no_submissions")
    if rows and any(not (q.get("answer") or "").strip() for q in active):
        homework_set.complete_published_answers(db, settings, data)
    reference_snapshot = db.scalar("SELECT questions FROM homework_sets WHERE id=?", (set_id,))
    enabled = {q["no"] for q in active}
    questions = [dict(q,submission_mode="upload") for q in json.loads(reference_snapshot) if q["no"] in enabled]
    if only_submission_ids is not None:
        allowed = set(only_submission_ids)
        rows = [row for row in rows if row["id"] in allowed]
    graded_rows = mark_answers(db, center, settings, data, questions, rows)

    # 阶段三（本地，快）：排序、汇总、落库。写操作仍串行，on_progress 语义不变。
    graded_count = 0
    for processed, (row, details) in enumerate(graded_rows, 1):
        details.sort(key=lambda item: item["no"])
        total = round(sum(item["score"] or 0 for item in details), 3)
        graded_count += db.execute(
            """UPDATE homework_submissions
                  SET grade_status = 'graded', total_score = ?, max_score = ?, grade = ?, graded_at = ?
                WHERE id = ? AND grade_status = 'submitted' AND answers = ?
                  AND EXISTS (SELECT 1 FROM homework_sets WHERE id=? AND questions=?)""",
            (total, round(sum(q["max"] for q in details), 3), json.dumps(details, ensure_ascii=False), now_iso(),
             str(row["id"]), row["answers"], set_id, reference_snapshot),
        )
        if on_progress is not None:
            on_progress(processed, graded_count)
    if graded_count < len(graded_rows) and db.scalar("SELECT questions FROM homework_sets WHERE id=?", (set_id,)) != reference_snapshot:
        raise Conflict("批改期间参考答案已更新，请使用最新答案重试剩余作答。")
    return {"graded": graded_count, "set_id": set_id}


def _review_version(row) -> str:
    return hashlib.sha256((row["answers"] + "\n" + row["grade"]).encode()).hexdigest()


def finalize_review(conn, data, row, details):
    """调用者已锁定提交、核对版本并开启写事务。"""
    set_id = row["set_id"]
    knowledge_by_no = {int(q["no"]): str(q.get("knowledge_point") or "") for q in data["questions"]}
    questions_by_no = {int(q["no"]): q for q in homework_set.upload_questions(data["questions"])}
    offline = set(knowledge_by_no)-set(questions_by_no)
    details = [m for m in details if m.get("no") not in offline]
    difficulty_map = {"easy": 1, "medium": 2, "hard": 3}
    default_difficulty = difficulty_map.get(str(data.get("difficulty") or ""), 1)
    if (not questions_by_no or len(details) != len(questions_by_no)
            or {item.get("no") for item in details} != set(questions_by_no)
            or any(item.get("verdict") not in ("correct", "partial", "wrong")
                   or item.get("score") is None for item in details)):
        raise Conflict("仍有题目需要教师评分", code="manual_review_needed")
    # 快捷整份确认与逐题确认的最后一步共用同一事务，错题和学情只入库一次。
    confirmed_grade = json.dumps([{**item, "teacher_confirmed": True} for item in details], ensure_ascii=False)
    total = round(sum(m["score"] for m in details),3)
    maximum = round(sum(q.get("score",1) for q in questions_by_no.values()),3)
    if data["test_mode"]:
        # 逐题得分留在这套测试作业；真实学生错题本和六维学情不写入演练记录。
        details = []
    for item in details:
        if item["score"] == item.get("max", 1):
            continue
        question_no = int(item["no"])
        conn.execute(
            """INSERT INTO homework_student_errors
                   (id, student_id, set_id, question_no, knowledge_point, error_type, detail, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                uuid.uuid4().hex,
                str(row["student_id"]),
                set_id,
                question_no,
                knowledge_by_no.get(question_no, ""),
                "objective" if item.get("kind") == "objective" else "subjective",
                str(item.get("rationale") or "")[:300],
                now_iso(),
            ),
        )
    # 六维分析：把逐题结果落成 attempts（同一学生/套题/题号只写一次）
    for item in details:
        question_no = int(item["no"])
        question = questions_by_no.get(question_no, {})
        kp = knowledge_by_no.get(question_no, "")
        kp_ids = [part.strip() for part in re.split(r"[,，、;；]", kp) if part.strip()]
        difficulty = difficulty_map.get(str(question.get("difficulty") or ""), default_difficulty)
        conn.execute(
            """INSERT OR IGNORE INTO analysis_attempts
                   (id, student_id, class_id, set_id, question_no, question_id, kp_ids, bloom_level,
                    solo_level, scenario_type, correct, score, difficulty, time_spent_sec, is_valid,
                    source, answered_at, created_at, subject, author_account)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, 1, 'homework', ?, ?, ?, ?)""",
            (
                uuid.uuid4().hex,
                str(row["student_id"]),
                str(data["class_id"]),
                set_id,
                question_no,
                "",
                json.dumps(kp_ids, ensure_ascii=False),
                question.get("bloom_level"),
                question.get("solo_level"),
                str(question.get("scenario_type") or ""),
                int(item["score"] == item.get("max", 1)),
                float(item["score"]) / item.get("max", 1),
                difficulty,
                now_iso(),
                now_iso(),
                str(data.get("subject") or ""),
                "",
            ),
        )
    conn.execute(
        "UPDATE homework_submissions SET grade = ?, grade_status = 'confirmed', confirmed_at = ?, total_score=?, max_score=? WHERE id = ? AND grade_status = 'graded'",
        (confirmed_grade, now_iso(), total, maximum, str(row["id"])),
    )


def confirm_grades(db: Database, set_id: str, submission_ids: set[str] | None = None, versions: dict | None = None) -> dict:
    data = _load_set(db, set_id)
    with db.transaction() as conn:
        # 在同一写事务中比对教师打开的版本并落库，避免另一窗口在两步之间修改答案。
        conn.execute("BEGIN IMMEDIATE")
        rows = conn.execute("SELECT * FROM homework_submissions WHERE set_id = ?", (set_id,)).fetchall()
        if not rows:
            raise BadRequest("没有可确认的批改结果", code="no_submissions")
        if versions is not None:
            current = {r["id"]: _review_version(r) for r in rows if r["id"] in versions and r["grade_status"] == "graded"}
            if current != versions:
                raise Conflict("待确认成绩有变化，请刷新并重新复核")
        confirmed = 0
        for row in rows:
            if str(row["grade_status"]) != "graded" or (submission_ids is not None and row["id"] not in submission_ids):
                continue
            finalize_review(conn, data, row, json.loads(row["grade"]))
            confirmed += 1
    return {"confirmed": confirmed, "set_id": set_id}


def review_steps(mark: dict) -> dict:
    """只改总分时保留 AI 原建议，避免把原先的步骤分展示成最终成绩。"""
    steps = mark.get("steps")
    if mark.get("manual") and steps and round(sum(step["score"] for step in steps),3) != mark["score"]:
        return {**mark,"suggested_steps":steps,"steps":[]}
    return mark


def adjust_scores(db: Database, set_id: str, submission_id: str, scores: list[dict], version: str | None = None) -> dict:
    """教师人工改分：逐题覆盖建议分，重新汇总总分。"""
    row = db.query_one("SELECT * FROM homework_submissions WHERE id = ? AND set_id = ?", (submission_id, set_id))
    if row is None:
        raise NotFound("提交")
    if str(row["grade_status"]) == "confirmed":
        raise Conflict("成绩已确认，不能再改分", code="already_confirmed")
    if version is not None and _review_version(row) != version:
        raise Conflict("本份评分已变更，请刷新并重新核对")
    details = json.loads(row["grade"])
    if not details:
        raise BadRequest("还没有批改结果", code="not_graded")
    incoming = {}
    maxima = {item["no"]: item.get("max", 1) for item in details}
    for item in scores or []:
        try:
            no, points = int(item["no"]), float(item["score"])
            comment = str(item.get("comment", "")).strip()
            if no not in maxima or not 0 <= points <= maxima[no] or round(points, 3) != points or len(comment) > 500:
                raise ValueError
            incoming[no] = (points, comment if "comment" in item else None)
        except (KeyError, TypeError, ValueError):
            raise BadRequest("改分格式不正确", code="bad_score") from None
    for item in details:
        no = int(item["no"])
        if no in incoming:
            points, comment = incoming[no]
            if (item.get("verdict") != "manual" and item.get("score") == points
                    and (comment is None or comment == item.get("teacher_comment", ""))):
                continue
            item["score"] = points
            if comment is not None:
                item["teacher_comment"] = comment
            item["verdict"] = _verdict(item["score"], maxima[no])
            item["rationale"] = "教师人工改分"
            item["manual"] = True
            item["teacher_confirmed"] = False
            item.update(review_steps(item))
    if details == json.loads(row["grade"]):
        return _submission_view(db, submission_id, row)
    total = round(sum(float(item["score"] or 0) for item in details), 3)
    updated = db.execute(
        "UPDATE homework_submissions SET grade = ?, total_score = ?, graded_at = ? WHERE id = ? AND grade_status = 'graded' AND grade = ?",
        (json.dumps(details, ensure_ascii=False), total, now_iso(), submission_id, row["grade"]),
    )
    if not updated:
        raise Conflict("该份成绩已变更，请刷新后核对")
    return _submission_view(db, submission_id)


def weak_points(db: Database, class_id: str, *, limit: int = 20) -> dict:
    """班级历史薄弱点：按知识点聚合错题次数，供下一次出题加权。"""
    rows = db.query(
        """SELECT e.knowledge_point, e.error_type, COUNT(*) AS hits
             FROM homework_student_errors e
             JOIN class_edu_students s ON s.id = e.student_id
            WHERE s.class_id = ?
         GROUP BY e.knowledge_point, e.error_type
         ORDER BY hits DESC LIMIT ?""",
        (class_id, max(1, min(limit, 100))),
    )
    items = [
        {"knowledge_point": str(row["knowledge_point"] or ""), "error_type": str(row["error_type"] or ""), "count": int(row["hits"])}
        for row in rows
    ]
    total = sum(item["count"] for item in items)
    for item in items:
        item["share"] = round(item["count"] / total, 3) if total else 0
    return {"class_id": class_id, "total": total, "items": items}


def stats(db: Database, set_id: str) -> dict:
    data = homework_set.get_set(db, set_id)
    rows = db.query("SELECT * FROM homework_submissions WHERE set_id = ?", (set_id,))
    submissions = [_submission_view(db, str(row["id"]), row=row) for row in rows]
    per_question: dict[int, dict] = {}
    scored_points = possible_points = 0.0
    for submission in submissions:
        for item in submission["grade"]:
            if item.get("verdict") == "manual" or item.get("score") is None:
                continue
            scored_points += item["score"]
            possible_points += item.get("max", 1)
            bucket = per_question.setdefault(int(item["no"]), {"correct": 0, "total": 0})
            bucket["total"] += 1
            if item["score"] == item.get("max", 1):
                bucket["correct"] += 1
    return {
        "set_id": set_id,
        "question_count": len(homework_set.upload_questions(data["questions"])),
        "submissions": len(submissions),
        "confirmed": len([item for item in submissions if item["grade_status"] == "confirmed"]),
        "average": round(scored_points / possible_points, 3) if possible_points else 0,
        "per_question": [
            {
                "no": no,
                "correct_rate": round(bucket["correct"] / bucket["total"], 3) if bucket["total"] else 0,
                "answers": bucket["total"],
            }
            for no, bucket in sorted(per_question.items())
        ],
    }


def _submission_view(db: Database, submission_id: str, row=None) -> dict:
    row = row or db.query_one("SELECT * FROM homework_submissions WHERE id = ?", (submission_id,))
    if row is None:
        raise NotFound("提交")
    student = db.query_one("SELECT name FROM class_edu_students WHERE id = ?", (str(row["student_id"]),))
    return {
        "id": str(row["id"]),
        "set_id": str(row["set_id"]),
        "student_id": str(row["student_id"]),
        "student_name": str(student["name"]) if student else "",
        "answers": json.loads(row["answers"]),
        "grade_status": str(row["grade_status"]),
        "total_score": float(row["total_score"]),
        "max_score": float(row["max_score"]),
        "grade": [review_steps(mark) for mark in json.loads(row["grade"])],
        "review_version": _review_version(row),
        "submitted_at": str(row["submitted_at"]),
        "is_late": bool(row["is_late"]),
        "grade_published_at": row["grade_published_at"],
        "confirmed_at": str(row["confirmed_at"]),
    }


__all__ = ["adjust_scores", "confirm_grades", "grade_set", "list_submissions", "save_submission", "stats", "weak_points"]
