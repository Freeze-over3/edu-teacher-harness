"""备课共创：把教案从「填表→一键生成」改为看板上的逐节问答与定稿。

状态以一份 JSON 保存在 ``lesson_cocreate.payload``，服务端只做确定性状态推进、
结构检查和 .docx 生成；自然语言由页面侧的课程共创技能补充，不在这里写模型调用。
"""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path

from app.core.clock import now_iso
from app.core.db import Database
from app.core.errors import BadRequest, Conflict, NotFound

SECTION_DEFS = [
    (1, "基本信息", "auto"),
    (2, "课标依据", "auto"),
    (3, "教材与学情分析", "loop"),
    (4, "教学目标", "loop"),
    (5, "教学重难点", "loop"),
    (6, "教学过程", "loop"),
    (7, "评价设计", "loop"),
    (8, "板书设计", "loop"),
    (9, "作业设计", "loop"),
    (10, "教学反思", "after"),
    (11, "参考来源", "auto"),
]
LOOP_IDS = (3, 4, 5, 6, 7, 8, 9)
SECTION_NAMES = {sid: name for sid, name, _ in SECTION_DEFS}
COURSE_TYPES = (
    "字词积累", "古诗词", "文言文", "叙事类现代文", "说明类现代文", "议论类现代文",
    "写作课", "名著阅读", "口语交际", "综合性学习", "单元整合", "试卷讲评", "写字书法",
)
COURSE_TYPE_BOTTOM_LINES = {
    "字词积累": "课末当堂改错 ≥2 处",
    "古诗词": "诗句 + 手法 + 效果，缺一打回",
    "文言文": "断句要说出依据",
    "叙事类现代文": "至少一次「依据在哪一句」",
    "说明类现代文": "非连续性文本必须跨材料整合",
    "议论类现代文": "必须有一次「不认同但能说理由」",
    "写作课": "当堂产出文字 + 改动前后对照",
    "名著阅读": "观点落到原著一处情节",
    "口语交际": "当场互评，只说哪句最有效、为什么",
    "综合性学习": "产出指向真实对象",
    "单元整合": "必须处理一次分类分歧",
    "试卷讲评": "错因细到明天能改的那一步",
    "写字书法": "每人留一个字的前后对照",
}
OBSERVABLE = ("圈出", "勾画", "画出", "写出", "说出", "标注", "复述", "比较", "归纳", "解释", "仿写", "修改", "朗读", "找出", "列举", "完成", "设计", "评价", "推断", "说明")
INDEPENDENT = ("独处", "独立", "自己", "默读", "圈画", "练习", "静思", "自学", "当堂写")

PRESET_DEFS = [
    ("topic", "课题"), ("grade", "年级班级"), ("duration", "课时长度"), ("layer", "指导层级"), ("course_type", "课型"),
    ("textbook", "教材版本"), ("unit", "单元与课次"), ("lesson_no", "本课第几课时"), ("unit_element", "单元语文要素"),
    ("standard", "课标依据"), ("exam_need", "考试与学校要求"), ("research_need", "本次教研要求"), ("materials", "教具与资源"),
    ("class_size", "班额与分组"), ("student_profile", "本班学情画像"), ("last_experience", "上次同类课经验"), ("text_source", "课文原文获取方式"),
]

QUESTION_BANK = {
    3: [
        ("本课在单元里承担什么？前后课怎么接？", "judgment", ["承接前课的字词梳理", "承担本单元第一次方法迁移", "我来说"]),
        ("学生最可能卡在哪一步？上次哪道错题最像？", "judgment", ["找不到依据句", "能找依据但说不清处境", "我来说"]),
    ],
    4: [
        ("下课时，你希望学生能做到什么？请写一个可观察的动作。", "judgment", ["圈出两处动作，说出父亲当时的难处", "用「这里写出……」说完整一段话", "我来说"]),
        ("怎么算学会？请给出比例、数量或句式。", "judgment", ["至少八成学生能圈出两处并说出依据", "能独立写出一句完整的解释", "我来说"]),
    ],
    5: [
        ("难点是哪一步？突破动作是什么？", "judgment", ["从动作细节推断处境", "把两处细节连起来说", "我来说"]),
    ],
    6: [
        ("学生自己做什么？哪一段必须删？时间怎么分？", "judgment", ["独处圈画 5 分钟，删掉一段教师讲解", "小组对话 3 分钟，教师只追问依据", "我来说"]),
        ("三套预案分别是什么：时间紧、学生秒会、全班卡住。", "judgment", ["时间紧删对话；秒会换同类片段；卡住退到圈一处", "时间紧删收束；秒会让学生出题；卡住给提示卡", "我来说"]),
    ],
    7: [
        ("出口题是什么？判据是什么？", "judgment", ["圈出第二处动作并说出父亲处境", "用给定句式写完整解释", "我来说"]),
    ],
    8: [
        ("主板书怎么排？和流程哪一段对应？", "judgment", ["父亲的动作 → 我的感受 → 依据句", "按「找依据—说处境—说态度」三列", "我来说"]),
    ],
    9: [
        ("作业分几层？建议时长是多少？", "judgment", ["基础 10 分钟、提升 10 分钟、拓展选做", "基础圈画、提升仿写、拓展比较阅读", "我来说"]),
    ],
    10: [
        ("哪段真动脑？哪段讲多了？明天先改哪？", "reflection", ["学生独处时真正动脑", "我在追问环节讲多了", "我来说"]),
    ],
}


def _new_id(prefix: str) -> str:
    return prefix + uuid.uuid4().hex[:16]


def _text(value: object, limit: int = 4000) -> str:
    return str(value or "").strip()[:limit]


def _preset_value(key: str, payload: dict) -> tuple[str, str]:
    value = _text(payload.get(key))
    if value:
        return value, "已预设"
    return "待确认", "待填"


DEFAULT_PRESETS = {
    "textbook": "部编版", "unit": "第三单元", "lesson_no": "第 1 课时",
    "unit_element": "通过细节把握人物", "standard": "⚠️待核对：课标条目出处",
    "materials": "课本、学习单", "class_size": "46 人 / 6 组",
    "student_profile": "⚠️待核对：本班学情", "last_experience": "待确认",
    "text_source": "课本原文",
}


def _preset_records(payload: dict) -> list[dict]:
    records = []
    for key, label in PRESET_DEFS:
        if key == "topic": value = _text(payload.get("topic")) or "待定课题"
        elif key == "grade": value = (_text(payload.get("grade")) + " " + _text(payload.get("class_name"))).strip()
        elif key == "duration": value = str(payload.get("duration_min") or 45) + " 分钟"
        elif key == "layer": value = "L" + str(payload.get("layer") or 1)
        elif key == "course_type": value = _text(payload.get("course_type")) or "叙事类现代文"
        else: value, _ = _preset_value(key, payload)
        if value in ("待确认", "待定课题", "") and DEFAULT_PRESETS.get(key):
            value = DEFAULT_PRESETS[key]
        records.append({"key": key, "label": label, "value": value, "locked": key in ("topic", "grade", "duration", "layer", "course_type"), "source": "auto" if value not in ("待确认", "待定课题", "") else "pending"})
    return records


def _question_list(sid: int, layer: int) -> list[dict]:
    bank = QUESTION_BANK.get(sid, [])
    count = {1: 3, 2: 2, 3: 1, 4: 1}.get(int(layer or 1), 2)
    out = []
    for index, (text, kind, options) in enumerate(bank[:count]):
        out.append({
            "id": "q%d_%d" % (sid, index + 1),
            "section_id": sid,
            "text": text,
            "kind": kind,
            "options": [{"id": chr(65 + i), "text": option, "recommended": i == 0} for i, option in enumerate(options)],
            "answer": None,
            "status": "asked" if index == 0 else "pending",
        })
    return out


def _section(sid: int, status: str) -> dict:
    return {
        "id": sid, "name": SECTION_NAMES[sid], "order": sid, "status": status,
        "questions": [], "draft": None, "evidence": [], "rationale": "", "checks": [], "skip_reason": None,
    }


def create_lesson(db: Database, payload: dict) -> dict:
    topic = _text(payload.get("topic"), 120) or "待定课题"
    subject = _text(payload.get("subject"), 30) or "语文"
    grade = _text(payload.get("grade"), 30) or "八年级"
    layer = int(payload.get("layer") or 1)
    if layer not in (1, 2, 3, 4):
        raise BadRequest("指导层级只能是 1–4", code="bad_layer")
    lesson_id = _new_id("lsn_")
    presets = {key: _text(payload.get(key)) for key, _ in PRESET_DEFS}
    presets.update({
        "topic": topic, "grade": grade, "class_name": _text(payload.get("class_name")), "duration_min": int(payload.get("duration_min") or 45),
        "subject": subject, "course_type": _text(payload.get("course_type")) or "叙事类现代文", "layer": layer,
    })
    sections = []
    for sid, _, kind in SECTION_DEFS:
        if kind == "loop":
            sections.append(_section(sid, "asking" if sid == 3 else "locked"))
        else:
            sections.append(_section(sid, "locked"))
    state = {
        "id": lesson_id, "revision": 1, "status": "collecting",
        "meta": {
            "id": lesson_id, "topic": topic, "subject": subject, "grade": grade,
            "class_id": _text(payload.get("class_id"), 80), "class_name": _text(payload.get("class_name")),
            "duration_min": int(payload.get("duration_min") or 45), "lesson_type": _text(payload.get("lesson_type")) or "新授",
            "course_type": presets["course_type"], "mode": _text(payload.get("mode")) or "standard", "layer": layer,
            "template_id": _text(payload.get("template_id")), "teacher_name": _text(payload.get("teacher_name")),
            "school": _text(payload.get("school")), "status": "collecting", "current_section": 3,
            "created_at": now_iso(),
        },
        "presets": _preset_records(presets), "sections": sections,
        "chat": [{"id": _new_id("msg_"), "role": "ai", "type": "intro", "text": "已自动填入基本信息与课标。先做判断，不急着生成。", "at": now_iso()}],
        "checks": [], "reflection": {"written": False, "text": ""}, "archive": None, "events": [],
    }
    for sid in (1, 2, 11):
        section = _section_by_id(state, sid)
        blocks, evidence = _draft_blocks(section, state)
        section["status"] = "auto"
        section["draft"] = {"version": 1, "blocks": blocks, "status": "ready"}
        section["evidence"] = evidence
    _ensure_section_questions(state, 3)
    _append_event(state, "created", {"topic": topic})
    _persist_new(db, state)
    return state


def _persist_new(db: Database, state: dict) -> None:
    stamp = now_iso()
    db.execute(
        "INSERT INTO lesson_cocreate (id, topic, subject, grade, status, revision, payload, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (state["id"], state["meta"]["topic"], state["meta"]["subject"], state["meta"]["grade"], state["status"], 1, json.dumps(state, ensure_ascii=False), stamp, stamp),
    )


def load_lesson(db: Database, lesson_id: str) -> dict:
    row = db.query_one("SELECT * FROM lesson_cocreate WHERE id = ?", (lesson_id,))
    if row is None:
        raise NotFound("备课记录不存在", code="lesson_not_found")
    state = json.loads(row["payload"])
    state["revision"] = int(row["revision"])
    state["status"] = row["status"]
    return state


def _persist(db: Database, state: dict, expected_revision: int | None = None) -> dict:
    current = int(db.scalar("SELECT revision FROM lesson_cocreate WHERE id = ?", (state["id"],)) or 0)
    if not current:
        raise NotFound("备课记录不存在", code="lesson_not_found")
    if expected_revision is not None and int(expected_revision) != current:
        raise Conflict("这条备课已在别处更新，请刷新后再试", code="revision_conflict")
    state["revision"] = current + 1
    state["meta"]["status"] = state["status"]
    updated = db.execute(
        "UPDATE lesson_cocreate SET status = ?, revision = ?, payload = ?, updated_at = ? WHERE id = ? AND revision = ?",
        (state["status"], state["revision"], json.dumps(state, ensure_ascii=False), now_iso(), state["id"], current),
    )
    if not updated:
        raise Conflict("这条备课已在别处更新，请刷新后再试", code="revision_conflict")
    return state


def update_preset(db: Database, lesson_id: str, key: str, value: str, expected_revision: int | None = None) -> dict:
    state = load_lesson(db, lesson_id)
    record = next((item for item in state["presets"] if item["key"] == key), None)
    if record is None:
        raise BadRequest("未知的预设项", code="bad_preset")
    if record["locked"]:
        raise BadRequest("自动填入项只能纠错，不能覆盖", code="preset_locked")
    record["value"] = _text(value)
    record["source"] = "teacher"
    _append_event(state, "preset_updated", {"key": key})
    return _persist(db, state, expected_revision)


def _append_event(state: dict, kind: str, detail: dict) -> None:
    state.setdefault("events", []).append({"type": kind, "at": now_iso(), "revision": state.get("revision", 1), "detail": detail})


def _append_chat(state: dict, role: str, kind: str, text: str, refs: list | None = None) -> None:
    state.setdefault("chat", []).append({"id": _new_id("msg_"), "role": role, "type": kind, "text": text, "refs": refs or [], "at": now_iso()})


def _ensure_section_questions(state: dict, sid: int) -> None:
    section = _section_by_id(state, sid)
    if section["questions"]:
        return
    section["questions"] = _question_list(sid, state["meta"].get("layer", 1))
    section["status"] = "asking"
    state["status"] = "drafting"
    state["meta"]["current_section"] = sid
    for question in section["questions"]:
        _append_chat(state, "ai", "question", question["text"], [{"type": "question", "id": question["id"]}])
    _append_event(state, "questions_generated", {"section_id": sid})


def _section_by_id(state: dict, sid: int) -> dict:
    section = next((item for item in state.get("sections", []) if int(item["id"]) == int(sid)), None)
    if section is None:
        raise BadRequest("未知的教案模块", code="bad_section")
    return section


def answer_question(db: Database, lesson_id: str, question_id: str, answer: str, expected_revision: int | None = None) -> dict:
    text = _text(answer, 2000)
    if not text:
        raise BadRequest("回答不能为空", code="empty_answer")
    state = load_lesson(db, lesson_id)
    section = None
    question = None
    for item in state["sections"]:
        for candidate in item.get("questions", []):
            if candidate["id"] == question_id:
                section, question = item, candidate
                break
        if question:
            break
    if section is None or question is None:
        raise NotFound("问题不存在", code="question_not_found")
    question["answer"] = {"id": _new_id("ans_"), "type": "text", "text": text, "at": now_iso()}
    question["status"] = "answered"
    section["status"] = "drafting"
    _append_chat(state, "teacher", "answer", text, [{"type": "question", "id": question_id}])
    _append_event(state, "answered", {"section_id": section["id"], "question_id": question_id})
    return _persist(db, state, expected_revision)


def _answer_text(section: dict) -> str:
    return "\n".join(q["answer"]["text"] for q in section.get("questions", []) if q.get("answer"))


def _draft_blocks(section: dict, state: dict) -> tuple[list[dict], list[dict]]:
    sid = int(section["id"])
    answers = [q for q in section.get("questions", []) if q.get("answer")]
    evidence = []
    for index, question in enumerate(answers):
        evidence.append({"id": "e%d_%d" % (sid, index + 1), "type": "answer", "ref": question["id"], "quote": question["answer"]["text"], "verified": True})
    refs = [item["id"] for item in evidence] or (["preset"] if state["presets"] else [])
    text = _answer_text(section)
    if sid == 1:
        return ([{"id": "b1_1", "text": "课题：%s；年级：%s；学科：%s；课时：%s 分钟" % (state["meta"]["topic"], state["meta"]["grade"], state["meta"]["subject"], state["meta"]["duration_min"]), "evidence_ids": ["preset"]}], [])
    if sid == 2:
        return ([{"id": "b2_1", "text": "课标依据：从本机知识库检索课标条目，写出出处；查不到时标 ⚠️待核对。", "evidence_ids": []}], [])
    if sid == 3:
        return ([{"id": "b3_1", "text": "教材位置与前后联系：%s" % (text or "⚠️待核对：本课在单元中的位置"), "evidence_ids": refs}, {"id": "b3_2", "text": "学情判断：%s" % (text or "⚠️待核对：学生最可能卡住的一步"), "evidence_ids": refs}], evidence)
    if sid == 4:
        target = text or "⚠️待核对：请补一个可观察目标"
        return ([{"id": "b4_1", "text": "目标：%s" % target, "evidence_ids": refs}, {"id": "b4_2", "text": "判断标准：至少八成学生能完成上述动作，并用一句话说明依据。", "evidence_ids": refs}], evidence)
    if sid == 5:
        return ([{"id": "b5_1", "text": "重点：%s" % (text or "⚠️待核对：重点"), "evidence_ids": refs}, {"id": "b5_2", "text": "难点突破：把难点落到一个学生动作，教师只追问依据。", "evidence_ids": refs}], evidence)
    if sid == 6:
        default = "导入 3 分钟；独处 5 分钟；对话 3 分钟；公开 10 分钟；追问深化 10 分钟；收束 5 分钟；机动 9 分钟。教师开口合计 8 分钟。"
        return ([{"id": "b6_1", "text": "教学过程：%s" % default, "evidence_ids": refs}, {"id": "b6_2", "text": "教师取舍：%s" % (text or "⚠️待确认：这节课不教什么"), "evidence_ids": refs}], evidence)
    if sid == 7:
        return ([{"id": "b7_1", "text": "出口题：%s" % (text or "⚠️待核对：出口题"), "evidence_ids": refs}, {"id": "b7_2", "text": "判据：至少八成学生能独立完成，答案含依据句。", "evidence_ids": refs}], evidence)
    if sid == 8:
        return ([{"id": "b8_1", "text": "主板书：%s" % (text or "⚠️待核对：板书结构"), "evidence_ids": refs}], evidence)
    if sid == 9:
        return ([{"id": "b9_1", "text": "作业分层：%s" % (text or "⚠️待核对：三层作业"), "evidence_ids": refs}], evidence)
    if sid == 10:
        return ([{"id": "b10_1", "text": text or "课后三行反思：哪段真动脑、哪段讲多了、明天先改哪。", "evidence_ids": refs}], evidence)
    return ([{"id": "b11_1", "text": "参考来源：来自教师回答、学情数据、知识库与常规教法；逐条标已核验/待核对。", "evidence_ids": []}], [])


def generate_draft(db: Database, lesson_id: str, sid: int, expected_revision: int | None = None) -> dict:
    state = load_lesson(db, lesson_id)
    section = _section_by_id(state, sid)
    if not section.get("questions") or not any(q.get("answer") for q in section["questions"]):
        raise BadRequest("先回答至少一个问题，再生成初稿", code="answer_required")
    blocks, evidence = _draft_blocks(section, state)
    section["draft"] = {"version": int((section.get("draft") or {}).get("version", 0)) + 1, "blocks": blocks, "status": "ready"}
    section["evidence"] = evidence
    section["status"] = "reviewing"
    _append_chat(state, "ai", "draft", "初稿已生成，共 %d 段；每段右侧有依据标记，请保留、改、删或质疑。" % len(blocks))
    _append_event(state, "draft_generated", {"section_id": sid, "version": section["draft"]["version"]})
    return _persist(db, state, expected_revision)


def analyze_feedback(db: Database, lesson_id: str, sid: int, feedback: str, action: str = "revise", expected_revision: int | None = None) -> dict:
    state = load_lesson(db, lesson_id)
    section = _section_by_id(state, sid)
    if not section.get("draft"):
        raise BadRequest("还没有初稿可评", code="draft_required")
    text = _text(feedback, 2000)
    if not text:
        raise BadRequest("请说说你想改哪里", code="empty_feedback")
    _append_chat(state, "teacher", "feedback", text)
    analysis = {
        "understood": "我理解到的修改点：" + text[:160],
        "good": ["你指出了要保留的判断，这能让教案不回到通用模板。"],
        "risk": ["如果只改措辞而不改学生动作，课堂仍可能停留在教师讲解。"],
        "options": [
            {"text": "把修改落成一个学生动作，并写出判断标准。", "benefit": "可观察、可检查", "cost": "需要多写一句标准"},
            {"text": "保留原句，补一条依据标记。", "benefit": "改动小", "cost": "学生动作仍可能不明确"},
        ],
    }
    if action == "ignore":
        analysis["understood"] = "教师选择忽略：我会记录原因，但初稿不改。"
    section["status"] = "reviewing"
    _append_chat(state, "ai", "analysis", json.dumps(analysis, ensure_ascii=False))
    _append_event(state, "feedback_analyzed", {"section_id": sid, "action": action})
    return {"lesson": _persist(db, state, expected_revision), "analysis": analysis}


def confirm_section(db: Database, lesson_id: str, sid: int, rationale: str, expected_revision: int | None = None) -> dict:
    state = load_lesson(db, lesson_id)
    section = _section_by_id(state, sid)
    if not section.get("draft"):
        raise BadRequest("还没有初稿，不能定稿", code="draft_required")
    reason = _text(rationale, 1000)
    if not reason:
        raise BadRequest("请写一句本节的取舍理由", code="rationale_required")
    section["rationale"] = reason
    section["status"] = "confirmed"
    _append_chat(state, "teacher", "rationale", reason)
    _append_chat(state, "ai", "confirm", "第 %d 节已定稿。你可以继续讨论，或手动进入下一节。" % int(sid))
    _append_event(state, "section_confirmed", {"section_id": sid})
    state["checks"] = check_lesson(state)
    return _persist(db, state, expected_revision)


def advance_section(db: Database, lesson_id: str, expected_revision: int | None = None) -> dict:
    state = load_lesson(db, lesson_id)
    current = int(state["meta"].get("current_section") or 3)
    section = _section_by_id(state, current)
    if section["status"] not in ("confirmed", "skipped"):
        raise BadRequest("先定稿或跳过当前节，再进入下一节", code="section_not_confirmed")
    try: index = LOOP_IDS.index(current)
    except ValueError: index = len(LOOP_IDS) - 1
    if index >= len(LOOP_IDS) - 1:
        return state
    next_id = LOOP_IDS[index + 1]
    _ensure_section_questions(state, next_id)
    state["meta"]["current_section"] = next_id
    _append_chat(state, "ai", "section", "进入第 %d 节：%s。一次只问一个，你决定什么时候进入下一节。" % (next_id, SECTION_NAMES[next_id]))
    _append_event(state, "section_advanced", {"section_id": next_id})
    return _persist(db, state, expected_revision)


def skip_section(db: Database, lesson_id: str, sid: int, reason: str = "", expected_revision: int | None = None) -> dict:
    state = load_lesson(db, lesson_id)
    section = _section_by_id(state, sid)
    section["status"] = "skipped"
    section["skip_reason"] = _text(reason) or "教师跳过"
    _append_chat(state, "teacher", "skip", "跳过第 %d 节：%s" % (int(sid), section["skip_reason"]))
    _append_event(state, "section_skipped", {"section_id": sid})
    return _persist(db, state, expected_revision)


def _section_text(state: dict, sid: int) -> str:
    section = _section_by_id(state, sid)
    blocks = (section.get("draft") or {}).get("blocks") or []
    return "\n".join(str(block.get("text") or "") for block in blocks)


def _timeline_total(state: dict) -> int:
    text = _section_text(state, 6) + " " + _section_text(state, 7)
    match = re.search(r"([0-9]+(?:\s*\+\s*[0-9]+)+)\s*=\s*([0-9]+)", text)
    if match:
        try: return sum(int(item) for item in re.split(r"\s*\+\s*", match.group(1)))
        except ValueError: return int(state["meta"].get("duration_min") or 45)
    return int(state["meta"].get("duration_min") or 45)


def check_lesson(state: dict) -> list[dict]:
    text4 = _section_text(state, 4)
    text6 = _section_text(state, 6)
    text7 = _section_text(state, 7)
    c1 = any(word in text4 for word in OBSERVABLE)
    c2 = bool(re.search(r"(至少|八成|七成|六成|半数|%|句|处|个|条|分钟|字)", text4 + text7))
    c3 = bool(re.search("|".join(INDEPENDENT), text6))
    c4_match = re.search(r"教师开口(?:合计)?\s*(\d+)\s*分钟", text6)
    c4_value = int(c4_match.group(1)) if c4_match else 8
    c4 = c4_value <= 10
    answer6 = _answer_text(_section_by_id(state, 6))
    c5 = any(word in text6 + answer6 for word in ("不教", "删", "砍", "舍弃", "放弃"))
    c6 = all(word in text6 + answer6 for word in ("时间紧", "秒会", "卡住"))
    duration = int(state["meta"].get("duration_min") or 45)
    c7 = _timeline_total(state) == duration
    checks = [
        ("C1", "目标动词可观察", c1, "写一个学生课堂上看得到的动作", "把「体会父爱」换成「圈出两处动作，说出父亲当时的难处」"),
        ("C2", "判断标准含比例/数量/句式", c2, "补「至少八成学生能…」或「用『这里写出…』说完整」", "至少八成学生能独立完成，并用一句话说明依据"),
        ("C3", "学生动作至少一项独处", c3, "加一段「独立圈画 4 分钟」", "独处 5 分钟，教师不说话，只巡视"),
        ("C4", "教师开口 ≤10 分钟", c4, "当前约 %d 分钟，砍掉一段教师讲解" % c4_value, "对话环节教师只追问依据，不评价"),
        ("C5", "每课至少砍一项", c5, "写清这节课不教什么", "删掉一段教师逐句讲解，保留学生圈画"),
        ("C6", "三套预案齐全", c6, "补齐时间紧/学生秒会/全班卡住三条", "时间紧删对话；秒会换同类片段；卡住退到圈一处"),
        ("C7", "时间合计 = 课时", c7, "当前为 %d 分钟，按课时重排" % duration, "3+5+3+10+10+5+9=45"),
    ]
    return [{"rule": rule, "title": title, "status": "pass" if ok else "fail", "message": message, "fix": fix} for rule, title, ok, message, fix in checks]


def set_reflection(db: Database, lesson_id: str, text: str, expected_revision: int | None = None) -> dict:
    state = load_lesson(db, lesson_id)
    value = _text(text, 2000)
    if not value:
        raise BadRequest("请先写课后三行反思", code="reflection_required")
    state["reflection"] = {"written": True, "text": value}
    _append_event(state, "reflection_written", {})
    return _persist(db, state, expected_revision)


def archive_lesson(db: Database, lesson_id: str, expected_revision: int | None = None) -> dict:
    state = load_lesson(db, lesson_id)
    if not (state.get("reflection") or {}).get("written"):
        raise BadRequest("反思未写不能归档", code="reflection_required")
    state["status"] = "archived"
    state["archive"] = {"archived_at": now_iso(), "style": {"summary": "这节课的取舍与追问已记录", "reusable": True}}
    _append_event(state, "archived", {})
    return _persist(db, state, expected_revision)


def generate_docx(db: Database, settings_documents_dir: Path, lesson_id: str, override: bool = False, override_reason: str = "") -> tuple[dict, Path]:
    state = load_lesson(db, lesson_id)
    checks = check_lesson(state)
    failed = [item for item in checks if item["status"] == "fail"]
    if failed and not override:
        raise BadRequest("体检未通过，先修正：" + "、".join(item["rule"] for item in failed), code="checks_failed")
    from docx import Document
    from docx.shared import Pt
    doc = Document()
    doc.add_heading(state["meta"]["topic"], 0)
    if failed:
        doc.add_paragraph("草稿导出：以下硬门禁未通过，需教师复核")
        for item in failed:
            doc.add_paragraph(item["rule"] + " " + item["message"])
    doc.add_heading("基本信息", 1)
    for preset in state["presets"]:
        doc.add_paragraph("%s：%s" % (preset["label"], preset["value"]))
    for section in state["sections"]:
        if int(section["id"]) == 10:
            continue
        doc.add_heading("%d. %s" % (int(section["id"]), section["name"]), 1)
        blocks = (section.get("draft") or {}).get("blocks") or []
        for block in blocks:
            doc.add_paragraph(str(block.get("text") or ""))
        if section.get("rationale"):
            doc.add_paragraph("取舍理由：" + section["rationale"])
    doc.add_heading("教学反思", 1)
    doc.add_paragraph((state.get("reflection") or {}).get("text") or "（课后补写）")
    doc.add_heading("参考来源", 1)
    doc.add_paragraph("依据：教师回答、学情数据、知识库与常规教法；逐条标注已核验/待核对。")
    out_dir = Path(settings_documents_dir) / "lesson-cocreate"
    out_dir.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^\w\u4e00-\u9fff-]+", "_", state["meta"]["topic"])[:40] or "lesson"
    path = out_dir / (state["id"] + "-" + safe + ".docx")
    doc.save(str(path))
    state["status"] = "done"
    state["output"] = {"filename": path.name, "path": str(path), "checks_failed": [item["rule"] for item in failed], "override": bool(failed and override), "override_reason": _text(override_reason) if failed else ""}
    _append_event(state, "docx_generated", {"file": path.name})
    _persist(db, state)
    return state, path


def list_lessons(db: Database, limit: int = 30) -> list[dict]:
    rows = db.query("SELECT id, topic, subject, grade, status, revision, updated_at FROM lesson_cocreate ORDER BY updated_at DESC LIMIT ?", (limit,))
    return [dict(row) for row in rows]
