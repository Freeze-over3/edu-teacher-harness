"""从教师所选的通用、个人或校级题库抽取完整试题；同一份试卷中题干互异。"""
import hashlib
import random
import re
import sqlite3
from contextlib import closing

from typing import Literal

from fastapi import APIRouter, Depends, Query, Request

from app.api.deps import get_db, get_settings
from app.core.config import Settings
from app.core.db import Database
from app.core.errors import AppError, BadRequest
from app.domain.homework_bank_queries import TYPES, as_target, browse_page, candidate_batch, matches_target, question_type, scope_topics
from app.domain.teaching import homework_bank, homework_general
from app.domain.teaching.homework_set import MAX_QUESTIONS

router = APIRouter(prefix="/homework/exam-bank", tags=["homework"])
LEVELS = {"easy": {"易", "简单", "基础", "容易", "easy"}, "medium": {"中", "中等", "适中", "medium"},
          "hard": {"难", "较难", "困难", "挑战", "hard"}}


def draw_questions(items, payload):
    if "title" in payload:
        from .homework_generation import teacher_content
        teacher_content(payload, "试卷")
    counts, excluded = payload.get("counts"), payload.get("exclude_stems", [])
    homework = "count" in payload
    labels = TYPES
    target = ""
    if homework:
        requested_type = payload.get("question_type", "")
        if "counts" in payload or not isinstance(requested_type, str) or requested_type not in ("", *TYPES):
            raise BadRequest("请检查作业题型和题数。")
        if "target_type" in payload:
            target = payload["target_type"]
            if not isinstance(target, str) or not 1 <= len(target.strip()) <= 60:
                raise BadRequest("请填写自定义题型名称，最多60字。")
            if TYPES.get(requested_type) == target:
                target = ""
        kind = "any" if target else requested_type or "any"
        counts = {kind: payload["count"]}
        labels = {kind: target or TYPES.get(kind, "作业")}
    if (not isinstance(counts, dict) or not counts.keys() <= labels.keys()
            or any(type(n) is not int or n < 0 for n in counts.values())
            or not 1 <= sum(counts.values()) <= MAX_QUESTIONS):
        raise BadRequest(f"请填写各题型题数，总数为 1 至 {MAX_QUESTIONS}。")
    if (not isinstance(excluded, list) or len(excluded) > 2 * MAX_QUESTIONS
            or any(not isinstance(stem, str) or len(stem) > 2000 for stem in excluded)):
        raise BadRequest("卷内题目格式不正确。")
    subject, grade, scope = (payload.get(key, "") for key in ("subject", "grade", "scope"))
    level = payload.get("difficulty", "mixed")
    keyword = payload.get("keyword", "")
    if (not isinstance(subject, str) or not 1 <= len(subject.strip()) <= 32 or
            not isinstance(grade, str) or len(grade) > 32 or not isinstance(scope, str) or len(scope) > 500
            or not isinstance(keyword, str) or len(keyword) > 500
            or not isinstance(level, str) or level not in {"mixed", *LEVELS}):
        raise BadRequest("请检查组卷的学科、年级、范围和难度。")
    terms = [s.casefold() for topic in scope_topics(scope, subject) for s in re.split(r"[\s,，、;；]+", topic)
             if s and s.casefold()!=subject.strip().casefold()]
    if target and "title" in payload:
        # 已由 matches_content 按教材篇名等条件校验，不再要求题干包含书名号。
        terms = []
    excluded_stems = {s.strip() for s in excluded}
    seen = set()
    keyword = keyword.strip().casefold()
    buckets = {key: [] for key in counts}
    available = {key: 0 for key in counts}
    for q in items:
        if "title" in payload:
            from .homework_design_skill import matches_content
            if not matches_content(q,scope,grade,subject,payload["title"]):
                continue
        question_grade = (q.get("grade") or "").strip()
        if q.get("subject") != subject.strip():
            continue
        if grade.strip() and question_grade not in {"", "未知", "未标注", grade.strip()}:
            continue
        if level != "mixed" and (q.get("difficulty") or "").lower() not in LEVELS[level]:
            continue
        stem = q["stem"].strip()
        if not stem or stem in excluded_stems:
            continue
        if target and not matches_target(q.get("type"), stem, target):
            continue
        if terms or keyword:
            tags = q.get("tags") or []
            searchable = " ".join([q["subject"],stem, q.get("knowledge_point") or "", q.get("source") or "", q.get("source_scope") or "",
                                   tags if isinstance(tags, str) else " ".join(tags)]).casefold()
            if terms and not any(term in searchable for term in terms):
                continue
            if keyword and keyword not in " ".join([searchable, q.get("answer") or "", q.get("explanation") or "", q.get("type") or ""]).casefold():
                continue
        kind = "any" if "any" in counts else question_type(q)
        if not kind or not counts.get(kind):
            continue
        digest = hashlib.sha256(stem.encode()).digest()
        figure = q.get("figure_id") if q.get("pool")=="general" else None
        if digest in seen or figure and figure in seen:
            continue
        seen.add(digest)
        if figure:
            seen.add(figure)
        available[kind] += 1
        if len(buckets[kind]) < counts[kind]:
            buckets[kind].append(q)
        else:
            slot = random.randrange(available[kind])
            if slot < counts[kind]:
                buckets[kind][slot] = q
    shortages = [f"{label}需要 {counts[kind]} 题、可用 {available[kind]} 题"
                 for kind, label in labels.items() if counts.get(kind, 0) > available.get(kind, 0)]
    if shortages:
        raise BadRequest("所选题库符合条件的题目不足：" + "；".join(shortages) + "。可调整范围、难度或题数。")
    result = []
    for kind, label in labels.items():
        for q in random.sample(buckets.get(kind, []), counts.get(kind, 0)):
            if target:
                q = as_target(q, target)
            result.append({**q, "type": q.get("type") or "练习" if kind == "any" else label, "no": len(result) + 1})
    return {"questions": result}


def _skill_draw(items, payload, pool):
    """仅在作业 Skill 抽题时进入。不调用学校模型，不放宽年级或来源。"""
    from . import homework_design_skill as skill
    from .homework_generation import teacher_content
    context = teacher_content(payload)
    target = context.get("自定义题型")
    requested_type = "mixed" if target else payload.get("question_type", "mixed")

    subject, scope = payload.get("subject"), payload.get("scope", "")
    level = payload.get("difficulty", "mixed")
    excluded = payload.get("exclude_stems", [])
    instructions = payload.get("instructions", "")
    if (not isinstance(subject, str) or not 1 <= len(subject.strip()) <= 32
            or not isinstance(scope, str) or len(scope) > 500
            or not isinstance(instructions, str) or len(instructions) > 300
            or not isinstance(level, str) or level not in ("mixed", *LEVELS)
            or not isinstance(excluded, list) or len(excluded) > 2 * MAX_QUESTIONS
            or any(not isinstance(s, str) or len(s) > 2000 for s in excluded)):
        raise BadRequest("请检查学科、出题范围、补充要求、难度和已有题目。")
    cfg = skill.bank_plan(payload.get("grade"), subject.strip(), scope, payload.get("count"),
                          instructions=instructions, period=payload.get("period"), stage=payload.get("stage"),
                          minutes=payload.get("minutes"), assignment_date=payload.get("assignment_date") or payload.get("date"),
                          target_type=target, question_type=requested_type)
    names = {"general":"通用题库","private":"个人题库","school":"校级共享题库","local":"本地题库","all":"全部题库"}
    # 只去除不限定考点的课程及场景字样。未知知识点不能悄悄退回全科。
    terms = [skill._key(t) for t in skill.scope_terms(scope,cfg["grade"],cfg["subject"])]
    query = " ".join(terms)
    full_count = payload.get("total_count",payload["count"])
    if type(full_count) is not int or not payload["count"]<=full_count<=MAX_QUESTIONS:
        raise BadRequest("整份作业题量不能低于本批题量或超过上限。")
    full_limit = skill.bank_plan(cfg["grade"],cfg["subject"],scope,full_count,instructions=instructions,
                                stage=cfg["stage"],period=cfg["period"],minutes=payload.get("minutes"),
                                assignment_date=cfg["date"],target_type=target,
                                question_type=requested_type)["count"]
    seen = {skill._key(s) for s in excluded}
    warning = []

    def candidates():
        if pool in ("private","school","all","general"):
            yield from items
        if pool == "local" or (pool == "all" and not homework_general.PATH.is_file()):
            try:
                _, rows = skill._resources((skill.ROOT/"SKILL.md").stat().st_mtime_ns, skill.BANK.stat().st_mtime_ns)
            except (OSError, ValueError) as exc:
                if pool=="local":
                    raise BadRequest("无法读取作业设计规则或本地题库。") from exc
                warning.append("未能读取本地题库，本次仅在其余可用题库选题。")
                return
            for q in rows:
                if q["grade"]==cfg["grade"] and q["subject"]==cfg["subject"]:
                    yield {**skill._bank_row(q), "pool":"local", "grade":q["grade"], "subject":q["subject"]}

    # 每个来源、题型和时长分别蓄水抽样，避免大题库挤掉其他来源或短题。
    buckets, totals = {}, {}
    for raw in candidates():
        if skill.ALIASES.get(raw.get("subject"),raw.get("subject"))!=cfg["subject"]:
            continue
        try:
            if skill._grade(raw.get("grade"))!=cfg["grade"]:
                continue
        except BadRequest:
            continue
        stem, answer = raw.get("stem"), raw.get("answer")
        if not isinstance(stem,str) or not isinstance(answer,str) or not stem.strip() or not answer.strip():
            continue
        if len(stem)>2000 or len(answer)>1000:
            continue
        stem = stem.strip()
        key = skill._key(stem)
        if key in seen or (skill.FORBIDDEN.search(stem) and not raw.get("figure_id")):
            continue
        typ = str(raw.get("type") or "").strip()
        if target:
            if not matches_target(typ, stem, target):
                continue
            typ = target
        elif typ in ("","练习","题目","作业","单选","多选","单选题","多选题","判断","填空","short",*TYPES):
            typ = TYPES.get(question_type(raw), "解答题")
        if cfg["explicit_type"] and typ not in cfg["types"]:
            continue
        if cfg["young"] and (not skill.ORAL.search(typ) or skill.WRITING.search(stem)):
            continue
        if cfg["period"]!="课堂" and ("课堂练习" in stem or typ=="听力题"):
            continue
        if not skill.matches_content(raw,scope,cfg["grade"],cfg["subject"],payload["title"]):
            continue
        if target:
            raw = as_target(raw, target)
        diff = str(raw.get("difficulty") or "").lower().strip()
        diff = skill.LEVEL.get(diff) or next((k for k,v in LEVELS.items() if diff in v),"")
        if level!="mixed" and level!=diff:
            continue
        mins = raw.get("estimated_minutes")
        if type(mins) is not int or not 1<=mins<=120:
            mins = 3 if skill.ORAL.search(typ) else 1 if typ in ("选择题","判断题","填空题") else 2
        if mins>cfg["minutes"]:
            continue
        seen.add(key)
        obj = typ in ("选择题","判断题","填空题") and raw.get("kind")!="subjective"
        row = {**raw,"stem":stem,"answer":answer.strip(),"type":typ,"origin":"bank","estimated_minutes":mins,
               "kind":"objective" if obj else "subjective","difficulty":diff or "medium",
               "knowledge_point":raw.get("knowledge_point") or query or cfg["subject"],
               "source":raw.get("source") or names[raw["pool"]]}
        k = (typ,raw["pool"],mins)
        batch = buckets.setdefault(k,[])
        totals[k] = totals.get(k,0)+1
        if len(batch)<cfg["count"]:
            batch.append(row)
        else:
            slot = random.randrange(totals[k])
            if slot<cfg["count"]:
                batch[slot] = row

    result, materials, used_types, used_pools = [],set(),{},{}
    left = cfg["minutes"]
    order = {label:i for i,label in enumerate(cfg["types"])}
    for batch in buckets.values():
        random.shuffle(batch)
    while len(result)<cfg["count"]:
        options = [k for k,batch in buckets.items() if batch and k[2]<=left]
        if not options:
            break
        # 先轮换题型，再平衡来源，最后在预计剩余时间内优先选能完成的题。
        def rank(k):
            typ, source, mins = k
            return (used_types.get(typ,0), order.get(typ,len(order)),
                    used_pools.get(source,0), mins*(cfg["count"]-len(result))>left, random.random())
        k = min(options,key=rank)
        q = buckets[k].pop()
        lines = {skill._key(t) for t in q["stem"].splitlines() if len(skill._key(t))>=24}
        if q.get("pool")=="general" and q.get("figure_id"):
            lines.add(q["figure_id"])
        if lines & materials:
            continue
        materials.update(lines)
        result.append({**q,"no":len(result)+1,"submission_mode":skill.submission_mode(q)})
        used_types[k[0]] = used_types.get(k[0],0)+1
        used_pools[k[1]] = used_pools.get(k[1],0)+1
        left -= k[2]
    if not result:
        if context.get("自定义题型"):
            raise BadRequest(f"{names[pool]}中没有与名称、教学内容和题型「{context['自定义题型']}」匹配的题目，不会改用其他题型。")
        raise BadRequest(f"{names[pool]}中没有满足当前年级、学科、范围、难度、时长和作答方式的题目，请调整条件。")
    if len(result)<payload["count"]:
        warning.append(f"受题库余量和时长限制，本批仅选 {len(result)}/{payload['count']} 题，尚缺 {payload['count']-len(result)} 题；未自动降低原计划。")
    available_types = {k[0] for k in totals}
    missing = [t for t in dict.fromkeys(cfg["labels"]) if t not in available_types]
    if missing:
        warning.append("所选范围缺少"+"、".join(missing)+"，已按可用题型选取。")
    sources = "、".join(f"{names[k]} {n} 题" for k,n in used_pools.items())
    summary = cfg["summary"]+f" · 预计 {cfg['minutes']-left} 分钟 · "+sources+" · 全科用时待教师统筹"
    return {"questions":result, "skill":{"summary":summary,"remaining_minutes":left,
            "remaining_count":max(0,full_limit-len(result)),"missing_types":missing},
            "source":"bank","warning":"".join(warning)}



def bank_candidates(pool, subject, grade, request, account, db, settings, warnings, *, blueprint=False):
    """仅向校级服务索取有权读取的候选，题干排除、范围过滤、去重均在本机完成。"""
    for source in (("private", "school", "general") if pool == "all" else (pool,)):
        try:
            if source == "general":
                yield from homework_general.candidates(subject, grade)
                continue
            after = 0
            while after is not None:
                if source == "school":
                    batch = homework_bank.school_call(request, db, settings, query={"subject": subject, "after": after},
                                                      suffix="/candidates")
                else:
                    batch = candidate_batch(db, "homework_private_questions", "school=? AND owner=?", account, subject, after)
                for question in batch["items"]:
                    yield {**question, "pool": source}
                after = batch["next_after"]
        except AppError as exc:
            if pool != "all" or source == "private" or (blueprint and exc.status in (401, 403)):
                raise
            name = "通用题库" if source == "general" else "校级共享题库"
            warnings.append(name + "未能完整读取，本次只使用已读取的题目。" + exc.message)


@router.post("/draw")
def draw(payload: dict, request: Request, account=Depends(homework_bank.identity),
         db: Database = Depends(get_db), settings: Settings = Depends(get_settings)):
    pool = payload.get("pool", "all" if "count" in payload else "private")
    use_skill = payload.get("homework_skill") is True or (pool == "local" and "target_type" in payload and "count" in payload)
    if pool not in ("private","school","all","general") and not (use_skill and pool=="local"):
        raise BadRequest("请选择有效的题库来源。")
    warnings = []
    def items():
        yield from bank_candidates(pool, payload["subject"].strip(), payload.get("grade", ""), request, account,
                                   db, settings, warnings)
    try:
        result = _skill_draw(items(), payload, pool) if use_skill else draw_questions(items(), payload)
    except BadRequest as exc:
        if warnings:
            raise BadRequest(exc.message + "".join(warnings)) from exc
        raise
    for q in result["questions"]:
        if q.get("pool") == "general":
            q.pop("source", None)
    if warnings:
        result["warning"] = result.get("warning", "") + "".join(warnings)
    return result


def combined_page(fetch, query):
    # 先按个人、校级顺序去重，再由通用库补全。内存只留当前批次以及目标页、末页。
    target = max(1, query["page"])
    total, size = 0, 8
    subjects, grades = set(), set()
    current, last = [], []
    warning = ""
    with closing(sqlite3.connect("")) as seen:
        seen.execute("CREATE TABLE seen(subject TEXT, stem TEXT, PRIMARY KEY (subject,stem)) WITHOUT ROWID")
        for source in ("private", "school"):
            batch_no = 1
            while True:
                try:
                    batch = fetch(source, {**query, "page": batch_no, "page_size": 64})
                except AppError as exc:
                    if source == "private":
                        raise
                    warning = "校级共享题库未能完整读取，当前显示已读取的题目。" + exc.message
                    break
                subjects.update(batch["subjects"])
                grades.update(batch["grades"])
                for q in batch["items"]:
                    if not seen.execute("INSERT OR IGNORE INTO seen VALUES(?,?)", (q["subject"], q["stem"].strip())).rowcount:
                        continue
                    if total % size == 0:
                        last = []
                    last.append({**q, "pool": source})
                    total += 1
                    if (total - 1) // size + 1 == target:
                        current = last
                if batch_no >= batch["pages"]:
                    break
                batch_no += 1
        before = total
        general = []
        try:
            total, names, labels, general = homework_general.combined_rows(query, seen, size)
            subjects.update(names)
            grades.update(labels)
        except BadRequest as exc:
            warning += "通用题库不可用，当前显示其余已读取的题目。" + exc.message
    pages = (total + size - 1) // size
    page = min(target, max(1, pages))
    prefix = current if target <= pages else last if (page-1)*size < before else []
    return {"items": prefix + general, "page": page,
            "pages": pages, "total": total, "page_size": size, "question_type": query["question_type"],
            **({"target_type": query["target_type"]} if query.get("target_type") else {}),
            "subjects": sorted(subjects), "grades": sorted(grades), **({"warning": warning} if warning else {})}


@router.get("/browse")
def browse(request: Request, pool: str = "private", subject: str = Query("", max_length=32),
           grade: str = Query("", max_length=32), scope: str = Query("", max_length=500),
           keyword: str = Query("", max_length=500), page: int = 1, question_type: Literal["","choice","fill","solution","true_false"] = "",
           target_type: str = Query("", max_length=60),
           account=Depends(homework_bank.identity),
           db: Database = Depends(get_db), settings: Settings = Depends(get_settings)):
    query = {"subject": subject, "grade": grade, "scope": scope, "keyword": keyword, "page": page, "question_type":question_type}
    if target_type:
        if not target_type.strip():
            raise BadRequest("请填写自定义题型名称，最多60字。")
        query["target_type"] = target_type
    def fetch(source, params):
        if source == "private":
            return browse_page(db, "homework_private_questions", "school=? AND owner=?", account, **params)
        result = homework_bank.school_call(request, db, settings, query=params, suffix="/browse")
        if (question_type and result.get("question_type") != question_type
                or target_type and result.get("target_type") != target_type):
            raise AppError(503,"school_bank_unavailable","校内中心尚未支持按题型选题，请切换个人题库或联系学校管理员。")
        return result
    if pool == "general":
        return homework_general.browse(query)
    if pool == "all":
        return combined_page(fetch, query)
    if pool not in ("private","school"):
        raise BadRequest("请选择有效的题库来源。")
    return fetch(pool, query)

@router.post("/blueprint-draw")
def draw_blueprint(payload: dict, request: Request, account=Depends(homework_bank.identity),
                   db: Database = Depends(get_db), settings: Settings = Depends(get_settings)):
    from .homework_blueprint_draw import assemble
    return assemble(payload, request, account, db, settings, LEVELS)
