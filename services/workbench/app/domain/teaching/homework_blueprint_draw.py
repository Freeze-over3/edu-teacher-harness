"""按试卷模板的大题顺序组卷，题型标签和用于检索的基础题型分别处理。"""
import random
import re
import unicodedata

from app.core.errors import AppError, BadRequest
from app.domain.homework_bank_queries import TYPES, candidate_batch, question_type
from . import homework_bank, homework_set

_GENERAL = {"choice": {"选择题", "选择"}, "solution": {"解答", "解答题"},
            "fill": {"填空", "填空题"}, "true_false": {"判断", "判断题", "正误题"}}
_SPECIAL = {
    "写作": r"作文|习作|写作|写一篇|写一[封段]|write (?:a|an) ",
    "计算": r"计算|化简|求值|解方程|解不等式|列式",
    "证明": r"证明|求证|证得",
    "阅读理解": r"阅读理解|阅读下[文列面]|读下文|read the (?:passage|text)",
    "诗文默写": r"默写|补写|古诗文填空",
}
_SPECIAL["作文"] = _SPECIAL["习作"] = _SPECIAL["写作"]


def _key(stem):
    return "".join(unicodedata.normalize("NFKC", stem).split())


def _sections(payload):
    sections = payload.get("sections")
    if not isinstance(sections, list) or not 1 <= len(sections) <= homework_set.MAX_QUESTIONS:
        raise BadRequest("请先选择试卷模板并检查大题数量。")
    result = []
    for i, part in enumerate(sections, 1):
        if not isinstance(part, dict):
            raise BadRequest("请检查模板中的大题格式。")
        kind, label, n = (part.get(k) for k in ("type", "label", "count"))
        if (not isinstance(kind, str) or kind not in TYPES or not isinstance(label, str)
                or not 1 <= len(label.strip()) <= 100 or type(n) is not int or not 1 <= n <= homework_set.MAX_QUESTIONS):
            raise BadRequest(f"请核对第 {i} 大题的名称、题型和题数。")
        scores = part.get("scores")
        if scores is None or scores == []:
            scores = [part.get("points")] * n
        if not isinstance(scores, list) or len(scores) != n:
            raise BadRequest(f"第 {i} 大题的逐题分值与题数不符。")
        scores = [homework_set.score_fields({"score": v})["score"] if v != "" else 0 for v in scores]
        if not all(scores):
            raise BadRequest(f"请补齐第 {i} 大题的逐题分值。")
        label = label.strip()
        pattern = None
        if label not in _GENERAL[kind]:
            term = label.removesuffix("题") or label
            pattern = re.compile(_SPECIAL.get(term, re.escape(term)), re.I)
        result.append((kind, label, scores, pattern))
    if sum(len(row[2]) for row in result) > homework_set.MAX_QUESTIONS:
        raise BadRequest(f"整卷最多 {homework_set.MAX_QUESTIONS} 题。")
    return result


def _bank_rows(source, subject, account, db, settings, request):
    after = 0
    while after is not None:
        if source == "private":
            page = candidate_batch(db, "homework_private_questions", "school=? AND owner=?", account, subject, after)
        else:
            page = homework_bank.school_call(request, db, settings, query={"subject": subject, "after": after},
                                             suffix="/candidates")
        for item in page["items"]:
            yield {**item, "pool": source}
        after = page["next_after"]


def _sample(sections, sources, subject, grade, scope, difficulty, levels):
    terms = [t.casefold() for t in re.split(r"[\s,，、;；]+", scope) if t and t != subject]
    # 每类最多保留一整卷的量，避免加载整个校级题库到内存。
    limit = sum(len(s[2]) for s in sections)
    buckets = [[] for _ in sections]
    available = [0] * len(sections)
    seen = set()
    for row in sources:
        if row["subject"] != subject or (grade and (row.get("grade") or "").strip() not in ("", "未知", "未标注", grade)):
            continue
        if difficulty != "mixed" and (row.get("difficulty") or "").lower() not in levels[difficulty]:
            continue
        identity = _key(row["stem"])
        if not identity or identity in seen or not (row.get("answer") or "").strip():
            continue
        body = " ".join([row["stem"], row.get("knowledge_point") or "", *(row.get("tags") or [])])
        searchable = " ".join([body, row.get("source") or "", row.get("source_scope") or ""]).casefold()
        if terms and not any(t in searchable for t in terms):
            continue
        kind = question_type(row)
        text = (row.get("type") or "") + " " + body
        for i, (expected, _, _, pattern) in enumerate(sections):
            if expected != kind or (pattern and not pattern.search(text)):
                continue
            seen.add(identity)
            available[i] += 1
            if len(buckets[i]) < limit:
                buckets[i].append(row)
            else:
                k = random.randrange(available[i])
                if k < limit:
                    buckets[i][k] = row
    # 优先匹配限制较多的大题，避免通用解答题抢占仅有的作文、证明等专用题。
    chosen = [[] for _ in sections]
    used = set()
    for i in sorted(range(len(sections)), key=lambda j: (sections[j][3] is None, available[j])):
        random.shuffle(buckets[i])
        for q in buckets[i]:
            key = _key(q["stem"])
            if key not in used:
                used.add(key)
                chosen[i].append(q)
                if len(chosen[i]) == len(sections[i][2]):
                    break
    return chosen


def assemble(payload, request, account, db, settings, levels):
    from .homework_processing_routes import homework_profile, preview_generated_questions
    from .routes import _history_roles

    sections = _sections(payload)
    mode, pool, difficulty = (payload.get(k, default) for k, default in
                              (("method", "bank"), ("pool", "private"), ("difficulty", "mixed")))
    if mode not in ("bank", "mixed", "ai") or pool not in ("private", "school", "all") or difficulty not in ("mixed", *levels):
        raise BadRequest("请检查生成方式、题库来源和难度。")
    subject, cid, scope = payload.get("subject"), payload.get("class_id"), payload.get("scope", "")
    if (not isinstance(subject, str) or not 1 <= len(subject.strip()) <= 32 or not isinstance(cid, str)
            or not cid or not isinstance(scope, str) or len(scope) > 500):
        raise BadRequest("请检查发布班级、学科和出题范围。")
    subject, scope = subject.strip(), scope.strip()
    if not scope or scope == subject:
        raise BadRequest("请填写具体出题范围，如：一元一次方程。")
    klass = db.query_one("SELECT name,grade FROM org_classes WHERE id=? AND deleted_at IS NULL", (cid,))
    cached = homework_profile(db, settings, cached=True)["assignments"] if settings.center_url else []
    roles = homework_set.desk_scope(cached or _history_roles(db, settings))
    if not klass or not {(klass["name"], subject), (klass["name"], "")} & roles:
        raise AppError(403, "forbidden", "请选择当前任教的班级和学科。")
    grade = (klass["grade"] or "").strip()
    warnings = []

    def sources():
        if pool != "school":
            yield from _bank_rows("private", subject, account, db, settings, request)
        if pool != "private":
            try:
                yield from _bank_rows("school", subject, account, db, settings, request)
            except AppError as exc:
                if pool == "school" or exc.status in (401, 403):
                    raise
                warnings.append("校级题库未能完整读取，仅使用已读取的题目。")

    picked = ([[] for _ in sections] if mode == "ai" else
              _sample(sections, sources(), subject, grade, scope, difficulty, levels))
    shortages = [f"第 {i+1} 大题「{label}」缺 {len(scores)-len(picked[i])} 题"
                 for i, (_, label, scores, _) in enumerate(sections) if len(picked[i]) < len(scores)]
    if mode == "bank" and shortages:
        raise BadRequest("".join(warnings) + "；".join(shortages) + "。可调小题量、放宽范围或使用混合生成。")
    used = {_key(q["stem"]) for group in picked for q in group}
    generated, output = [], []
    for i, (kind, label, scores, _) in enumerate(sections):
        rows = picked[i]
        missing = len(scores) - len(rows)
        if missing:
            # 题库内容只在本机去重，不把个人题库原题作为 AI 提示词。
            ai_scores = scores[len(rows):]
            score_text = "、".join(str(v).removesuffix(".0") for v in ai_scores)
            instructions = (f"本大题为「{label}」，每题材料完整、独立可答，给出完整参考答案。"
                            "本大题本次生成从1开始编号，按本批逐题满分依次出题。"
                            "若写评分点，各点分值之和必须等于该题满分。不得自造分值或在题干、答案中另编题号。")
            # 长模板仍用结构化逐批分值，避免超出教师补充要求的 300 字上限。
            detail = f"本次生成全部题目满分依次为 {score_text} 分。"
            if len(instructions + detail) <= 300:
                instructions += detail
            spec = {"class_id": cid, "subject": subject, "scope": scope or subject, "difficulty": difficulty,
                    "question_type": "short" if kind == "solution" else kind, "count": missing,
                    "instructions": instructions, "template_scores": ai_scores, "exclude_stems": list(generated)}
            extra = preview_generated_questions(spec, db, settings)["questions"]
            if len(extra) != missing:
                raise AppError(502, "incomplete_exam", f"第 {i+1} 大题返回数量不足，请重新生成。")
            for q in extra:
                key = _key(q["stem"])
                if key in used:
                    raise AppError(502, "duplicate_question", "AI 题目与卷内题目重复，请重新生成。")
                used.add(key)
                generated.append(q["stem"])
                rows.append({**q, "origin": "ai"})
        for q, score in zip(rows, scores):
            output.append({**q, "no": len(output)+1, "type": TYPES[kind], "score": score, "section_index": i,
                           "score_status": "teacher", "origin": "bank" if "pool" in q else "ai"})
    if mode == "mixed" and generated:
        warnings.append(f"题库抽取 {len(output)-len(generated)} 题，AI 补充 {len(generated)} 题。")
    return {"questions": output, "warning": "".join(warnings)}
