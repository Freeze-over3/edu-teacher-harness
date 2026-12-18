"""按试卷模板的大题顺序组卷，题型标签和用于检索的基础题型分别处理。"""
import random
import re
import unicodedata

from app.core.errors import AppError, BadRequest
from app.domain.homework_bank_queries import TYPES, candidate_batch, question_type
from . import homework_bank, homework_set

_GENERAL = {"choice": {"选择题", "选择", "字词与语用", "单项选择", "基础知识"}, "solution": {"解答", "解答题"},
            "fill": {"填空", "填空题", "积累与默写", "词汇运用", "基础知识", "科学概念", "地理常识",
                     "概念与结构", "核心概念", "信息基础", "史实与时间", "化学用语", "物理量与单位"},
            "true_false": {"判断", "判断题", "正误题"}}
_SPECIAL = {
    "认字与拼音": r"认字与拼音|声调辨析",
    "口头问答": r"口头问答|^口语表达 ",
    "实践操作": r"实践操作|^劳动实践 ",
    "主题创作": r"主题创作|^创作任务 ",
    "情境辨析": r"情境辨析|^口头辨析 ",
    "节奏创编": r"节奏创编|^节奏展示 ",
    "写作": r"作文|习作|写作|仿写|写一篇|写一[封段]|write (?:a|an) ",
    "情景表达": r"情[景境]表达|书面表达|写作|作文|写一[封段篇]|write (?:a|an) ",
    "课内外阅读": r"阅读|读下文|赏析|文意理解|句意理解|概括|人物形象|翻译|结合课文|根据课文|情感|文言|简答题|解答题",
    "观察与记录": r"观察|记录|数据分析|分析数据",
    "实验探究": r"实验|探究|对照组",
    "实验设计": r"实验|对照组|控制变量",
    "读图分析": r"读图|地图|图示|根据图|如图|示意图",
    "区域综合": r"区域|地形|气候|自然环境|地理位置",
    "史料分析": r"史料|材料|根据资料",
    "历史论述": r"论述|评价|历史意义|谈谈|历史影响",
    "操作任务": r"操作|步骤|演示",
    "算法设计": r"算法|编程|程序设计|流程图",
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


def _sample(sections, sources, subject, grade, scope, difficulty, levels, title=""):
    from .homework_design_skill import matches_content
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
        figure = row.get("figure_id") if row.get("pool")=="general" else None
        if figure and figure in seen:
            continue
        if not identity or identity in seen or not (row.get("answer") or "").strip():
            continue
        text = " ".join(str(row.get(k) or "") for k in ("type", "stem", "knowledge_point", "topic", "tags"))
        search = row
        if subject in ("语文", "语文与阅读") and re.search(r"文言[实虚]词|文言翻译|古今异义|古汉语|古文阅读", text):
            search = {**row, "topic": f"{row.get('topic') or ''} 文言文"}
        if subject in ("英语", "外语") and re.search(r"一般过去式|动词的?过去式|\b(?:simple past|past simple)\b", text, re.I):
            search = {**row, "topic": f"{row.get('topic') or ''} 一般过去时"}
        if not matches_content(search, scope, grade, subject, title):
            continue
        # 节奏展示里的 A、B、A 是曲式结构，不能按选择题选项判断。
        kind = "solution" if subject == "音乐" and row.get("type") == "节奏展示" else question_type(row)
        for i, (expected, label, _, pattern) in enumerate(sections):
            if expected != kind or (pattern and not pattern.search(text)):
                continue
            if label in ("课内外阅读", "阅读理解") and (re.search(r"朗读|朗诵|口语|听力", row.get("type") or "")
                                                  or re.search(_SPECIAL["写作"], text, re.I)):
                continue
            if label == "单项选择" and "多选" in (row.get("type") or ""):
                continue
            seen.add(identity)
            if figure:
                seen.add(figure)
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
    from .homework_processing_routes import homework_profile
    from .routes import _history_roles
    from .homework_generation import teacher_content
    teacher_content(payload, "试卷")

    sections = _sections(payload)
    mode, pool, difficulty = (payload.get(k, default) for k, default in
                              (("method", "bank"), ("pool", "private"), ("difficulty", "mixed")))
    if mode != "bank" or pool not in ("private", "school", "all", "general") or difficulty not in ("mixed", *levels):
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
        if pool=="general":
            from .homework_general import candidates
            yield from candidates(subject,grade)
            return
        if pool != "school":
            yield from _bank_rows("private", subject, account, db, settings, request)
        if pool != "private":
            try:
                yield from _bank_rows("school", subject, account, db, settings, request)
            except AppError as exc:
                if pool == "school" or exc.status in (401, 403):
                    raise
                warnings.append("校级题库未能完整读取，仅使用已读取的题目。")

    picked = _sample(sections, sources(), subject, grade, scope, difficulty, levels, payload["title"])
    output = []
    for i, (kind, _, scores, _) in enumerate(sections):
        for q, score in zip(picked[i], scores):
            output.append({**q, "no": len(output)+1, "type": TYPES[kind], "score": score, "section_index": i,
                           "score_status": "teacher", "origin": "bank"})
    missing = sum(len(s[2]) for s in sections) - len(output)
    if missing:
        warnings.append(f"缺 {missing} 题。")
    if not output:
        raise BadRequest("".join(warnings))
    return {"questions": output, "warning": "".join(warnings)}

