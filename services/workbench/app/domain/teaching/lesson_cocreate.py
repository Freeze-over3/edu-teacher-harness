"""备课共创：把教案从「填表→一键生成」改为看板上的逐节问答与定稿。

状态以一份 JSON 保存在 ``lesson_cocreate.payload``，服务端只做确定性状态推进、
结构检查和 .docx 生成；自然语言由页面侧的课程共创技能补充，不在这里写模型调用。
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from app.core.clock import now_iso
from app.core.config import Settings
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
REQUIRED_SKIP_IDS = {4, 6}
OPTIONAL_CHECK_RULES = {"C5", "C6", "C8"}
GENERIC_SECTION_TEXT = {
    3: "通用学情：按本班平均水平处理，先复习旧知，再进入本课核心任务。",
    5: "重点：本课核心知识点；难点：学生最容易卡住的一步；突破时给一个可模仿的示例。",
    7: "评价：设一道出口题，能独立完成并说出依据即为达标。",
    8: "板书：左侧写核心问题，中间写关键依据，右侧写结论。",
    9: "作业：基础巩固 + 提升练习 + 拓展选做，总时长控制在 20 分钟内。",
}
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


COURSE_TYPE_QUESTIONS = {
    "字词积累": [(3, "本课最容易读错、写错的字词是哪几个？依据是什么？", "judgment", ["形近字混淆", "多音字误读"])],
    "古诗词": [(6, "哪一句诗最能承载手法与效果？学生怎么说出依据？", "judgment", ["从意象说到效果", "从手法说到情感"])],
    "文言文": [(6, "断句依据是什么？学生先说哪一条？", "judgment", ["看虚词和句式", "看前后语义"])],
    "叙事类现代文": [(4, "学生要圈出哪两处细节？依据在哪一句？", "judgment", ["动作细节", "语言细节"])],
    "说明类现代文": [(6, "学生用哪几则材料互相作证？", "judgment", ["同一材料前后对照", "两则材料互相补充"])],
    "议论类现代文": [(7, "学生要在哪里说出「不认同但能说理由」？", "judgment", ["针对一个论据", "针对论证过程"])],
    "写作课": [(6, "学生当堂写哪一段？改动前后怎么对照？", "judgment", ["扩写一个动作段", "删改一段空泛描写"])],
    "名著阅读": [(3, "学生用原著哪一处情节证明判断？", "judgment", ["一个具体情节", "一处人物语言"])],
    "口语交际": [(7, "学生一分钟讲清诉求，现场互评看哪一句？", "judgment", ["最有效的一句", "最没有依据的一句"])],
    "综合性学习": [(6, "活动方案指向哪个真实对象？谁来判断可执行？", "judgment", ["同班同学", "校园真实岗位"])],
    "单元整合": [(4, "学生按哪个维度分类？分类分歧怎么处理？", "judgment", ["按人物形象", "按写法功能"])],
    "试卷讲评": [(5, "共性错因细到哪一步？变式题怎么改？", "judgment", ["审题漏条件", "步骤跳步"])],
    "写字书法": [(6, "学生按哪个结构要领写？前后对照留哪个字？", "judgment", ["左右比例", "重心位置"])],
}
COURSE_TYPE_KEYWORDS = {
    "字词积累": ("改错", "易错", "当堂"), "古诗词": ("手法", "效果", "诗句"),
    "文言文": ("断句", "依据", "实词"), "叙事类现代文": ("依据", "哪一句", "细节"),
    "说明类现代文": ("材料", "特征", "作证"), "议论类现代文": ("理由", "论据", "论点"),
    "写作课": ("当堂", "改动", "对照"), "名著阅读": ("情节", "原著", "依据"),
    "口语交际": ("互评", "依据", "诉求"), "综合性学习": ("方案", "真实", "执行"),
    "单元整合": ("分类", "分歧", "课文"), "试卷讲评": ("错因", "变式", "改正"),
    "写字书法": ("结构", "对照", "合格"),
}

PRESET_DEFS = [
    ("topic", "课题"), ("grade", "年级班级"), ("duration", "课时长度"), ("layer", "指导层级"), ("course_type", "课型"),
    ("textbook", "教材版本"), ("unit", "单元与课次"), ("lesson_no", "本课第几课时"), ("unit_element", "单元语文要素"),
    ("standard", "课标依据"), ("exam_need", "考试与学校要求"), ("research_need", "本次教研要求"), ("materials", "教具与资源"),
    ("class_size", "班额与分组"), ("student_profile", "本班学情画像"), ("last_experience", "上次同类课经验"), ("text_source", "课文原文获取方式"),
]

QUESTION_BANK = {
    3: [
        ("本课在单元里承担什么？前后课怎么接？", "judgment", ["承接前课的字词梳理", "承担本单元第一次方法迁移"]),
        ("学生最可能卡在哪一步？上次哪道错题最像？", "judgment", ["找不到依据句", "能找依据但说不清处境"]),
    ],
    4: [
        ("下课时，你希望学生能做到什么？请写一个可观察的动作。", "judgment", ["圈出两处动作，说出父亲当时的难处", "用「这里写出……」说完整一段话"]),
        ("怎么算学会？请给出比例、数量或句式。", "judgment", ["至少八成学生能圈出两处并说出依据", "能独立写出一句完整的解释"]),
    ],
    5: [
        ("难点是哪一步？突破动作是什么？", "judgment", ["从动作细节推断处境", "把两处细节连起来说"]),
    ],
    6: [
        ("学生自己做什么？哪一段必须删？时间怎么分？", "judgment", ["独处圈画 5 分钟，删掉一段教师讲解", "小组对话 3 分钟，教师只追问依据"]),
        ("三套预案分别是什么：时间紧、学生秒会、全班卡住。", "judgment", ["时间紧删对话；秒会换同类片段；卡住退到圈一处", "时间紧删收束；秒会让学生出题；卡住给提示卡"]),
    ],
    7: [
        ("出口题是什么？判据是什么？", "judgment", ["圈出第二处动作并说出父亲处境", "用给定句式写完整解释"]),
    ],
    8: [
        ("主板书怎么排？和流程哪一段对应？", "judgment", ["父亲的动作 → 我的感受 → 依据句", "按「找依据—说处境—说态度」三列"]),
    ],
    9: [
        ("作业分几层？建议时长是多少？", "judgment", ["基础 10 分钟、提升 10 分钟、拓展选做", "基础圈画、提升仿写、拓展比较阅读"]),
    ],
    10: [
        ("哪段真动脑？哪段讲多了？明天先改哪？", "reflection", ["学生独处时真正动脑", "我在追问环节讲多了"]),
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


DEFAULT_TEMPLATE_PATH = Path(__file__).resolve().parent / "assets" / "default-lesson-template.docx"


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


def _question_list(sid: int, layer: int, mode: str = "standard", course_type: str = "叙事类现代文") -> list[dict]:
    bank = list(QUESTION_BANK.get(sid, []))
    specific = [item[1:] for item in COURSE_TYPE_QUESTIONS.get(course_type, []) if item[0] == sid]
    if specific:
        bank = specific + bank
    if mode == "quick":
        bank = bank[:1]
    count = {1: 3, 2: 2, 3: 1, 4: 1}.get(int(layer or 1), 2)
    if mode == "quick":
        count = 1
    out = []
    for index, (text, kind, options) in enumerate(bank[:count]):
        if int(layer or 1) == 4:
            option_values = []
        elif int(layer or 1) == 3:
            option_values = options[:2]
        else:
            option_values = options[:4]
        out.append({
            "id": "q%d_%d" % (sid, index + 1),
            "section_id": sid,
            "text": text,
            "kind": kind,
            "options": [{"id": chr(65 + i), "text": option, "recommended": i == 0} for i, option in enumerate(option_values)],
            "answer": None,
            "status": "asked" if index == 0 else "pending",
        })
    return out

LESSON_SETTINGS_KEY = "lesson_cocreate_settings"
LESSON_SETTINGS_DEFAULTS = {
    "teacher_name": "", "school": "", "default_template_id": "", "default_textbook": "",
    "default_duration_min": 45, "default_layer": 2, "default_mode": "normal",
    "teaching_style_tags": [], "fireworks_enabled": True,
}


def get_lesson_settings(db: Database) -> dict:
    result = dict(LESSON_SETTINGS_DEFAULTS)
    row = db.query_one("SELECT value, updated_at FROM local_meta WHERE key = ?", (LESSON_SETTINGS_KEY,))
    if row:
        try:
            stored = json.loads(row["value"] or "{}")
        except ValueError:
            stored = {}
        for key in result:
            if key in stored:
                result[key] = stored[key]
        result["updated_at"] = row.get("updated_at") or ""
    if result.get("default_mode") in ("standard", "quick"):
        result["default_mode"] = "normal"
    template = _template_row(db, result.get("default_template_id") or "")
    result["default_template_name"] = template.get("filename") if template else ""
    return result


def save_lesson_settings(db: Database, payload: dict) -> dict:
    current = get_lesson_settings(db)
    teacher_name = _text(payload.get("teacher_name"), 80) if "teacher_name" in payload else current["teacher_name"]
    school = _text(payload.get("school"), 120) if "school" in payload else current["school"]
    template_id = _text(payload.get("default_template_id"), 80)
    if template_id and _template_row(db, template_id) is None:
        raise BadRequest("选择的模板不存在", code="template_not_found")
    try:
        duration = int(payload.get("default_duration_min", current["default_duration_min"]))
    except (TypeError, ValueError):
        duration = 45
    if duration not in (40, 45, 50, 60):
        duration = 45
    try:
        layer = int(payload.get("default_layer", current["default_layer"]))
    except (TypeError, ValueError):
        layer = 2
    if layer not in (1, 2, 3, 4):
        layer = 2
    textbook = _text(payload.get("default_textbook"), 80) if "default_textbook" in payload else current.get("default_textbook", "")
    mode = str(payload.get("default_mode", current["default_mode"]) or "normal")
    if mode in ("standard", "quick"):
        mode = "normal"
    if mode not in ("public", "normal"):
        mode = "normal"
    tags = payload.get("teaching_style_tags", current.get("teaching_style_tags") or [])
    if not isinstance(tags, list):
        tags = []
    tags = [str(item).strip()[:20] for item in tags if str(item).strip()][:10]
    fireworks = bool(payload.get("fireworks_enabled", current.get("fireworks_enabled", True)))
    value = {
        "teacher_name": teacher_name, "school": school, "default_template_id": template_id, "default_textbook": textbook,
        "default_duration_min": duration, "default_layer": layer, "default_mode": mode,
        "teaching_style_tags": tags, "fireworks_enabled": fireworks,
    }
    db.execute(
        """INSERT INTO local_meta (key, value, updated_at) VALUES (?, ?, ?)
           ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at""",
        (LESSON_SETTINGS_KEY, json.dumps(value, ensure_ascii=False), now_iso()),
    )
    return get_lesson_settings(db)


def _section(sid: int, status: str) -> dict:
    return {
        "id": sid, "name": SECTION_NAMES[sid], "order": sid, "status": status,
        "questions": [], "draft": None, "evidence": [], "rationale": "", "checks": [], "skip_reason": None,
    }


def create_lesson(db: Database, payload: dict) -> dict:
    topic = _text(payload.get("topic"), 120) or "待定课题"
    subject = _text(payload.get("subject"), 30) or "语文"
    grade = _text(payload.get("grade"), 30) or "八年级"
    stored = get_lesson_settings(db)
    layer = int(payload.get("layer") or stored.get("default_layer") or 2)
    if layer not in (1, 2, 3, 4):
        raise BadRequest("指导层级只能是 1–4", code="bad_layer")
    lesson_id = _new_id("lsn_")
    presets = {key: _text(payload.get(key)) for key, _ in PRESET_DEFS}
    presets.update({
        "topic": topic, "grade": grade, "class_name": _text(payload.get("class_name")),
        "duration_min": int(payload.get("duration_min") or stored.get("default_duration_min") or 45),
        "subject": subject, "course_type": _text(payload.get("course_type")) or "叙事类现代文", "layer": layer,
    })
    class_summary = None
    class_id = _text(payload.get("class_id"), 80)
    if class_id:
        try:
            from app.domain.teaching import six_dimension
            report = six_dimension.report(db, class_id)
            weakest = report.get("weakest") or {}
            layers = report.get("layers") or []
            class_summary = {
                "student_count": report.get("student_count"),
                "weakest": weakest.get("name") if weakest else "",
                "layers": [item.get("name") for item in layers],
            }
            if not presets.get("student_profile") and weakest:
                presets["student_profile"] = "班级聚合：%s偏弱；分层：%s" % (weakest.get("name"), "、".join(item.get("name", "") for item in layers[:4]))
        except Exception:
            class_summary = None
    workflow_source = None
    format_source = None
    style_source = None
    workflow_source_id = _text(payload.get("workflow_source_id"), 80)
    format_source_id = _text(payload.get("format_source_id"), 80)
    style_source_id = _text(payload.get("style_source_id"), 80)
    if workflow_source_id:
        try:
            candidate = load_lesson(db, workflow_source_id)
            if candidate.get("status") == "archived":
                workflow_source = candidate
        except NotFound:
            workflow_source = None
    if format_source_id:
        try:
            candidate = load_lesson(db, format_source_id)
            if candidate.get("status") == "archived":
                format_source = candidate
        except NotFound:
            format_source = None
    if style_source_id:
        try:
            candidate = load_lesson(db, style_source_id)
            if candidate.get("status") == "archived" and (candidate.get("archive") or {}).get("style"):
                style_source = candidate
        except NotFound:
            style_source = None
    use_default_template = bool(payload.get("use_default_template"))
    effective_template_id = "" if use_default_template else (_text(payload.get("template_id")) or (format_source["meta"].get("template_id") if format_source else "") or stored.get("default_template_id") or "")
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
            "duration_min": presets["duration_min"], "lesson_type": _text(payload.get("lesson_type")) or "新授",
            "course_type": presets["course_type"], "mode": ("public" if (_text(payload.get("mode")) or stored.get("default_mode") or "normal") in ("public", "open") else "normal"),
            "courseware_pages": 8 if (_text(payload.get("mode")) or stored.get("default_mode") or "normal") in ("public", "open") else 5,
            "layer": layer, "textbook": _text(payload.get("textbook")) or stored.get("default_textbook") or "",
            "teaching_style_tags": stored.get("teaching_style_tags") or [],
            "template_id": effective_template_id, "use_default_template": use_default_template,
            "teacher_name": _text(payload.get("teacher_name")) or stored.get("teacher_name") or "",
            "school": _text(payload.get("school")) or stored.get("school") or "", "status": "collecting", "current_section": 3,
            "workflow_source_id": workflow_source_id, "workflow_source_topic": workflow_source["meta"].get("topic") if workflow_source else "",
            "format_source_id": format_source_id, "format_source_topic": format_source["meta"].get("topic") if format_source else "",
            "style_source_id": style_source_id, "style_source_topic": style_source["meta"].get("topic") if style_source else "",
            "created_at": now_iso(),
        },
        "presets": _preset_records(presets), "sections": sections,
        "chat": [],
        "checks": [], "reflection": {"written": False, "text": ""}, "archive": None, "events": [],
        "class_summary": class_summary,
    }
    for sid in (1, 2, 11):
        section = _section_by_id(state, sid)
        blocks, evidence = _draft_blocks(section, state)
        section["status"] = "auto"
        section["draft"] = {"version": 1, "blocks": blocks, "status": "ready"}
        section["evidence"] = evidence
    if style_source:
        state["inherited_style"] = style_source.get("archive", {}).get("style") or {}
    start_section = 3
    if workflow_source:
        for sid in LOOP_IDS:
            source_section = next((item for item in workflow_source.get("sections") or [] if int(item["id"]) == sid), None)
            target = _section_by_id(state, sid)
            if source_section and source_section.get("status") == "skipped" and sid not in REQUIRED_SKIP_IDS:
                target["status"] = "skipped"
                target["skip_reason"] = "沿用归档工作流"
        while start_section in LOOP_IDS and _section_by_id(state, start_section).get("status") == "skipped":
            start_section += 1
        if start_section > 9:
            start_section = 9
        for sid in LOOP_IDS:
            target = _section_by_id(state, sid)
            if target.get("status") != "skipped":
                target["status"] = "asking" if sid == start_section else "locked"
        state["meta"]["current_section"] = start_section
    _ensure_section_questions(state, start_section)
    _append_event(state, "created", {"topic": topic, "workflow_source_id": workflow_source_id, "format_source_id": format_source_id})
    _persist_new(db, state)
    return state


def _persist_new(db: Database, state: dict) -> None:
    stamp = now_iso()
    db.execute(
        "INSERT INTO lesson_cocreate (id, topic, subject, grade, status, revision, payload, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (state["id"], state["meta"]["topic"], state["meta"]["subject"], state["meta"]["grade"], state["status"], 1, json.dumps(state, ensure_ascii=False), stamp, stamp),
    )


LEGACY_REPHRASE_PREFIXES = (
    "把这个问题问得更直白：", "换一种更清楚的说法：", "请用一句话说明：",
    "用更直白的说法讲，", "用更直白的说法讲：", "换个说法：", "换一种更直白的说法：",
)


def _clean_question_text(text: str) -> str:
    value = str(text or "").strip()
    changed = True
    while changed:
        changed = False
        for prefix in LEGACY_REPHRASE_PREFIXES:
            if value.startswith(prefix):
                value = value[len(prefix):].strip()
                changed = True
    return value


def load_lesson(db: Database, lesson_id: str) -> dict:
    row = db.query_one("SELECT * FROM lesson_cocreate WHERE id = ?", (lesson_id,))
    if row is None:
        raise NotFound("备课记录不存在", code="lesson_not_found")
    state = json.loads(row["payload"])
    state["revision"] = int(row["revision"])
    state["status"] = row["status"]
    for section in state.get("sections") or []:
        for question in section.get("questions") or []:
            cleaned = _clean_question_text(question.get("text"))
            if cleaned != question.get("text"):
                question["text"] = cleaned
    for message in state.get("chat") or []:
        if message.get("type") == "question":
            cleaned = _clean_question_text(message.get("text"))
            if cleaned != message.get("text"):
                message["text"] = cleaned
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


CHAT_RECORDED_TYPES = {"question", "answer", "explanation"}


def _append_chat(state: dict, role: str, kind: str, text: str, refs: list | None = None) -> None:
    if kind not in CHAT_RECORDED_TYPES:
        return
    state.setdefault("chat", []).append({"id": _new_id("msg_"), "role": role, "type": kind, "text": text, "refs": refs or [], "at": now_iso()})


def _fallback_custom_questions(sid: int) -> list[dict]:
    return [
        {"id": "q%d_1" % sid, "section_id": sid, "text": "这个环节想让学生完成什么可观察的动作？", "kind": "judgment", "options": [], "answer": None, "status": "asked"},
        {"id": "q%d_2" % sid, "section_id": sid, "text": "你希望看到什么证据，判断这个环节完成？", "kind": "judgment", "options": [], "answer": None, "status": "pending"},
    ]


def _custom_question_specs(settings: Settings | None, state: dict, name: str, purpose: str) -> list[dict]:
    if settings is None:
        return []
    try:
        prompt = "课型：%s\n课题：%s\n新增环节：%s\n教师目的：%s\n请输出 1–3 个备课问题，只输出 JSON 数组，每项含 text 和 options（2–3 个短选项）。" % (
            state["meta"].get("course_type"), state["meta"].get("topic"), name, purpose)
        text = _llm_text(settings, "你是备课共创助手，问题要短、可判断、围绕学生动作。", prompt, 700)
        match = re.search(r"\[.*\]", text, re.S)
        if not match:
            return []
        items = json.loads(match.group(0))
        specs = []
        for item in items[:3]:
            if not isinstance(item, dict) or not str(item.get("text") or "").strip():
                continue
            options = [str(value)[:80] for value in (item.get("options") or [])[:3] if str(value).strip()]
            specs.append({"text": str(item.get("text"))[:160], "options": options})
        return specs
    except Exception:
        return []


def _loop_section_ids(state: dict) -> list[int]:
    return [int(section["id"]) for section in state.get("sections") or [] if int(section["id"]) in LOOP_IDS or section.get("custom")]


def _ensure_section_questions(state: dict, sid: int) -> None:
    section = _section_by_id(state, sid)
    if not section["questions"]:
        if section.get("custom"):
            section["questions"] = _fallback_custom_questions(sid)
        else:
            section["questions"] = _question_list(sid, state["meta"].get("layer", 1), state["meta"].get("mode", "standard"), state["meta"].get("course_type", "叙事类现代文"))
    asked = set()
    for message in state.get("chat") or []:
        for ref in message.get("refs") or []:
            if isinstance(ref, dict) and ref.get("type") == "question":
                asked.add(str(ref.get("id")))
    added = False
    for question in section["questions"]:
        if str(question["id"]) not in asked:
            _append_chat(state, "ai", "question", question["text"], [{"type": "question", "id": question["id"]}])
            added = True
    if added:
        _append_event(state, "questions_generated", {"section_id": sid})
    section["status"] = "asking"
    state["status"] = "drafting"
    state["meta"]["current_section"] = sid


def add_custom_section(db: Database, lesson_id: str, name: str, purpose: str, expected_revision: int | None = None, settings: Settings | None = None) -> dict:
    state = load_lesson(db, lesson_id)
    title = _text(name, 40)
    if not title:
        raise BadRequest("请填写环节名称", code="custom_name_required")
    purpose_text = _text(purpose, 500)
    existing = [int(section["id"]) for section in state.get("sections") or [] if int(section["id"]) >= 100]
    sid = max(existing + [100]) + 1
    specs = _custom_question_specs(settings, state, title, purpose_text)
    if not specs:
        questions = _fallback_custom_questions(sid)
    else:
        questions = []
        for index, spec in enumerate(specs):
            options = [{"id": chr(65 + i), "text": option, "recommended": i == 0} for i, option in enumerate(spec.get("options") or [])]
            questions.append({"id": "q%d_%d" % (sid, index + 1), "section_id": sid, "text": spec["text"], "kind": "judgment", "options": options, "answer": None, "status": "asked" if index == 0 else "pending"})
    section = {"id": sid, "name": title, "order": 9, "status": "locked", "custom": True, "purpose": purpose_text, "questions": questions, "draft": None, "evidence": [], "rationale": "", "checks": [], "skip_reason": None}
    sections = state.get("sections") or []
    insert_at = next((index for index, item in enumerate(sections) if int(item["id"]) == 10), len(sections))
    sections.insert(insert_at, section)
    state["sections"] = sections
    current = int(state["meta"].get("current_section") or 3)
    current_state = _section_by_id(state, current)
    if current_state.get("status") in ("confirmed", "skipped"):
        section["status"] = "asking"
        state["meta"]["current_section"] = sid
        for question in questions:
            _append_chat(state, "ai", "question", question["text"], [{"type": "question", "id": question["id"]}])
    _append_chat(state, "ai", "custom", "已添加环节「%s」；目的：%s" % (title, purpose_text or "未填写"))
    _append_event(state, "custom_section_added", {"section_id": sid, "name": title})
    return _persist(db, state, expected_revision)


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
    return ([{"id": "b11_1", "text": "参考来源：来自教师回答、学情数据、知识库与常规教法；逐条标出处与已核验/待核对。", "evidence_ids": []}], [])


def _llm_text(settings: Settings, system: str, prompt: str, max_tokens: int = 1600) -> str:
    if not settings.center_url or not settings.token:
        raise RuntimeError("模型网关未配置")
    body = json.dumps({"max_tokens": max_tokens, "stream": False, "system": system, "messages": [{"role": "user", "content": prompt}]}, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        settings.center_url.rstrip("/") + "/api/llm/v1/messages",
        data=body, method="POST",
        headers={"Content-Type": "application/json", "x-api-key": settings.token or "", "anthropic-version": "2023-06-01", "x-edu-data-class": "private"},
    )
    with urllib.request.urlopen(request, timeout=90) as response:
        payload = json.loads(response.read() or b"{}")
    text = "".join(str(block.get("text") or "") for block in payload.get("content") or [] if isinstance(block, dict)).strip()
    if not text:
        raise RuntimeError("模型没有返回内容")
    return text


def _ai_draft(settings: Settings, state: dict, section: dict) -> str:
    answers = "\n".join(q["answer"]["text"] for q in section.get("questions", []) if q.get("answer"))
    system = "你是初中语文备课共创助手。遵守 courseware-cocreate：先问后写、每段带依据、不编造课标和课文。只输出本节初稿正文，不要标题，不要解释过程。"
    prompt = "课型：%s\n课题：%s\n年级：%s\n本节：%s\n教师回答：\n%s\n请写 2–4 段短初稿，每段不超过三行；不确定处标⚠️待核对。" % (
        state["meta"].get("course_type"), state["meta"].get("topic"), state["meta"].get("grade"), section.get("name"), answers or "（尚未回答）")
    style = state.get("inherited_style") or {}
    if style:
        prompt += "\n参考教师已归档风格：动词=%s；判断标准=%s；追问=%s；取舍=%s；结构=%s。不要照抄内容，只沿用这种写法。" % (
            "、".join(style.get("verbs") or []), style.get("measure"), style.get("question"), style.get("cut"), style.get("structure"))
    return _llm_text(settings, system, prompt, 1200)


def _ai_feedback(settings: Settings, state: dict, section: dict, feedback: str) -> dict | None:
    system = "你是备课共创的评改助手。只输出 JSON，字段为 understood、good（数组）、risk（数组）、options（数组，每项含 text、benefit、cost）。不要输出 Markdown。"
    prompt = "课型：%s\n本节：%s\n教师反馈：%s\n请按四段要求分析，好的和风险各不超过2条，改法2–3个。" % (
        state["meta"].get("course_type"), section.get("name"), feedback)
    text = _llm_text(settings, system, prompt, 900)
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        return None
    result = json.loads(match.group(0))
    return result if isinstance(result, dict) else None


def generate_draft(db: Database, lesson_id: str, sid: int, expected_revision: int | None = None, settings: Settings | None = None, use_ai: bool = False) -> dict:
    state = load_lesson(db, lesson_id)
    section = _section_by_id(state, sid)
    if not section.get("questions") or not any(q.get("answer") for q in section["questions"]):
        raise BadRequest("先回答至少一个问题，再生成初稿", code="answer_required")
    blocks, evidence = _draft_blocks(section, state)
    if use_ai and settings is not None:
        try:
            ai_text = _ai_draft(settings, state, section)
            paragraphs = [part.strip() for part in re.split(r"\n{2,}", ai_text) if part.strip()]
            if paragraphs:
                blocks = [{"id": "b%d_%d" % (int(sid), index + 1), "text": part[:600], "evidence_ids": [item["id"] for item in evidence] or ["preset"]} for index, part in enumerate(paragraphs[:6])]
                section["ai"] = {"used": True, "model": "center"}
        except Exception as exc:
            section["ai"] = {"used": False, "error": type(exc).__name__}
    previous = (section.get("draft") or {}).get("blocks") or []
    locked = {str(item.get("id")): str(item.get("text")) for item in previous if item.get("locked")}
    for block in blocks:
        if str(block.get("id")) in locked:
            block["text"] = locked[str(block["id"])]
            block["locked"] = True
    section["draft"] = {"version": int((section.get("draft") or {}).get("version", 0)) + 1, "blocks": blocks, "status": "ready"}
    section["evidence"] = evidence
    section["status"] = "reviewing"
    _append_chat(state, "ai", "draft", "初稿已生成，共 %d 段；每段右侧有依据标记，请保留、改、删或质疑。" % len(blocks))
    _append_event(state, "draft_generated", {"section_id": sid, "version": section["draft"]["version"]})
    return _persist(db, state, expected_revision)


def edit_draft(db: Database, lesson_id: str, sid: int, blocks: list[dict], expected_revision: int | None = None) -> dict:
    state = load_lesson(db, lesson_id)
    section = _section_by_id(state, sid)
    draft = section.get("draft") or {}
    if not draft.get("blocks"):
        raise BadRequest("还没有初稿可编辑", code="draft_required")
    by_id = {str(item.get("id")): item for item in draft["blocks"]}
    changed = 0
    for incoming in blocks or []:
        key = str(incoming.get("id") or "")
        text = _text(incoming.get("text"), 2000)
        if key in by_id and text:
            by_id[key]["text"] = text
            by_id[key]["locked"] = True
            changed += 1
    if not changed:
        raise BadRequest("没有可保存的改动", code="empty_edit")
    section["status"] = "reviewing"
    _append_chat(state, "teacher", "edit", "教师手改 %d 段，已加锁；后续重生成不会覆盖。" % changed)
    _append_event(state, "draft_edited", {"section_id": sid, "blocks": changed})
    return _persist(db, state, expected_revision)


def analyze_feedback(db: Database, lesson_id: str, sid: int, feedback: str, action: str = "revise", expected_revision: int | None = None, settings: Settings | None = None, use_ai: bool = False) -> dict:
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
    if use_ai and settings is not None:
        try:
            ai = _ai_feedback(settings, state, section, text)
            if ai and ai.get("understood"):
                analysis = {
                    "understood": str(ai.get("understood"))[:300],
                    "good": [str(item)[:200] for item in (ai.get("good") or [])][:2],
                    "risk": [str(item)[:200] for item in (ai.get("risk") or [])][:2],
                    "options": [{"text": str(item.get("text"))[:200], "benefit": str(item.get("benefit") or ""), "cost": str(item.get("cost") or "")} for item in (ai.get("options") or [])[:3] if isinstance(item, dict)],
                }
                section["ai"] = {"used": True, "model": "center"}
        except Exception as exc:
            section["ai"] = {"used": False, "error": type(exc).__name__}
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
    section["rationale"] = reason
    section["status"] = "confirmed"
    if reason:
        _append_chat(state, "teacher", "rationale", reason)
    _append_chat(state, "ai", "confirm", "第 %d 节已定稿。你可以继续讨论，或手动进入下一节。" % int(sid))
    _append_event(state, "section_confirmed", {"section_id": sid})
    state["checks"] = check_lesson(state)
    return _persist(db, state, expected_revision)


def advance_section(db: Database, lesson_id: str, expected_revision: int | None = None, section_id: int | None = None) -> dict:
    state = load_lesson(db, lesson_id)
    current = int(section_id or state["meta"].get("current_section") or 3)
    section = _section_by_id(state, current)
    if section["status"] not in ("reviewing", "confirmed", "skipped"):
        raise BadRequest("先生成初稿或跳过当前节，再进入下一节", code="section_not_ready")
    loop_ids = _loop_section_ids(state)
    try: index = loop_ids.index(current)
    except ValueError: index = len(loop_ids) - 1
    section["advanced"] = True
    if index >= len(loop_ids) - 1:
        _append_event(state, "lesson_advanced_finished", {"section_id": current})
        return _persist(db, state, expected_revision)
    next_id = loop_ids[index + 1]
    state["meta"]["current_section"] = next_id
    _ensure_section_questions(state, next_id)
    next_section = _section_by_id(state, next_id)
    if next_section.get("status") == "locked":
        next_section["status"] = "asking"
    _append_chat(state, "ai", "section", "进入下一节：%s。一次只问一个，你决定什么时候进入下一节。" % next_section["name"])
    _append_event(state, "section_advanced", {"section_id": next_id})
    return _persist(db, state, expected_revision)


def _section_integrity_warning(settings: Settings | None, state: dict, section: dict, old_name: str, old_purpose: str) -> dict | None:
    sections = [{"id": int(item["id"]), "name": item.get("name"), "status": item.get("status"), "custom": bool(item.get("custom"))} for item in state.get("sections") or []]
    if settings is not None:
        try:
            prompt = (
                "教案最小完整性要求覆盖：基本信息、课标依据、教材与学情、教学目标、重难点、教学过程、评价设计、板书设计、作业设计。\n"
                "当前环节修改：%s / %s → %s / %s\n全部环节：%s\n"
                "请按内容和语义判断，不要求字面用词逐字对应；只要该环节在意义上仍承担相应教学功能、没有造成必备内容缺失，就判为完整。\n"
                "只输出 JSON：{\"affected\": true/false, \"reason\": \"...\", \"suggestions\": [\"...\"]}。"
                "suggestions 每条必须以「建议」开头，用可选做法陈述，不要用命令口吻。"
            ) % (old_name, old_purpose or "（无）", section.get("name"), section.get("purpose") or "（无）", json.dumps(sections, ensure_ascii=False))
            raw = _llm_text(settings, "你是教案结构审校助手，只判断修改是否破坏最小完整性。", prompt, 500)
            match = re.search(r"\{.*\}", raw, re.S)
            if match:
                data = json.loads(match.group(0))
                if not bool(data.get("affected")):
                    return None
                suggestions = [str(value).strip()[:120] for value in (data.get("suggestions") or []) if str(value).strip()][:5]
                return {"affected": True, "reason": _text(data.get("reason"), 300) or "修改可能影响教案最小完整性。", "suggestions": suggestions, "section_id": int(section["id"]), "section_name": section.get("name") or ""}
        except Exception:
            pass
    return {"affected": True, "reason": "已修改自带环节，需复核是否仍覆盖教案最小完整性。", "suggestions": ["建议确认该环节仍承担原来的教学功能", "建议检查相邻环节是否出现重复或遗漏", "建议必要时补回被删除的核心教学动作"], "section_id": int(section["id"]), "section_name": section.get("name") or ""}


def edit_section(db: Database, lesson_id: str, sid: int, name: str = "", purpose: str = "", expected_revision: int | None = None, settings: Settings | None = None) -> dict:
    state = load_lesson(db, lesson_id)
    section = _section_by_id(state, sid)
    old_name = str(section.get("name") or "")
    old_purpose = str(section.get("purpose") or "")
    new_name = _text(name, 60) or old_name
    new_purpose = _text(purpose, 500)
    changed = new_name != old_name or new_purpose != old_purpose
    section["name"] = new_name
    section["purpose"] = new_purpose
    if section.get("custom"):
        section["integrity_warning"] = None
    elif changed:
        section["integrity_warning"] = _section_integrity_warning(settings, state, section, old_name, old_purpose)
    _append_event(state, "section_edited", {"section_id": int(sid), "name": new_name, "custom": bool(section.get("custom"))})
    return _persist(db, state, expected_revision)


def delete_section(db: Database, lesson_id: str, sid: int, expected_revision: int | None = None) -> dict:
    state = load_lesson(db, lesson_id)
    section = _section_by_id(state, sid)
    if not section.get("custom"):
        raise BadRequest("标准环节不能删除", code="section_not_deletable")
    state["sections"] = [item for item in state.get("sections") or [] if int(item["id"]) != int(sid)]
    if int(state["meta"].get("current_section") or 0) == int(sid):
        remaining = _loop_section_ids(state)
        active = next((item for item in remaining if _section_by_id(state, item).get("status") not in ("confirmed", "skipped")), remaining[0] if remaining else 3)
        state["meta"]["current_section"] = active
    _append_chat(state, "ai", "delete", "已删除自定义环节「%s」。" % section.get("name"))
    _append_event(state, "custom_section_deleted", {"section_id": int(sid)})
    return _persist(db, state, expected_revision)


def reorder_sections(db: Database, lesson_id: str, order: list, expected_revision: int | None = None) -> dict:
    state = load_lesson(db, lesson_id)
    loop_ids = _loop_section_ids(state)
    try:
        incoming = [int(value) for value in order]
    except (TypeError, ValueError):
        raise BadRequest("环节顺序无效", code="bad_section_order")
    if len(incoming) != len(set(incoming)) or set(incoming) != set(loop_ids):
        raise BadRequest("环节顺序与当前工作流不一致", code="bad_section_order")
    by_id = {int(item["id"]): item for item in state.get("sections") or []}
    ordered = [by_id[sid] for sid in incoming]
    fixed_start = [by_id[sid] for sid in (1, 2) if sid in by_id]
    fixed_end = [by_id[sid] for sid in (10, 11) if sid in by_id]
    extras = [item for item in state.get("sections") or [] if int(item["id"]) not in set(loop_ids + [1, 2, 10, 11])]
    state["sections"] = fixed_start + ordered + fixed_end + extras
    _append_event(state, "sections_reordered", {"order": incoming})
    _append_chat(state, "ai", "order", "工作流顺序已调整，环节编号自动更新。")
    return _persist(db, state, expected_revision)


def skip_section(db: Database, lesson_id: str, sid: int, reason: str = "", expected_revision: int | None = None) -> dict:
    if int(sid) in REQUIRED_SKIP_IDS:
        raise BadRequest("这一节是必做环节，不能跳过", code="required_section")
    state = load_lesson(db, lesson_id)
    section = _section_by_id(state, sid)
    section["status"] = "skipped"
    section["skip_reason"] = _text(reason) or "教师跳过"
    _append_chat(state, "teacher", "skip", "跳过「%s」：%s" % (section["name"], section["skip_reason"]))
    _append_event(state, "section_skipped", {"section_id": sid})
    return _persist(db, state, expected_revision)


def _question_options(question: dict) -> list[dict]:
    return [item for item in question.get("options") or [] if isinstance(item, dict)]


def _rephrase_question(settings: Settings | None, state: dict, section: dict, question: dict) -> tuple[str, list[str]]:
    old_text = str(question.get("text") or "")
    options = _question_options(question)
    option_texts = [str(item.get("text") or "") for item in options]
    answers = "；".join(str(item["answer"].get("text") or "") for item in section.get("questions") or [] if item.get("answer"))
    if settings is not None:
        try:
            prompt = (
                "课题：%s\n环节：%s\n原问题：%s\n原选项：%s\n教师已答：%s\n"
                "请只把提问句换一种更自然、更容易理解的说法，问题目的和要收集的信息完全不变；"
                "直接给出改写后的完整问题，不要加“换个说法/更直白/请用一句话说明”等提示词，也不要解释。"
                "同时把每个选项改写成与新的提问句自然衔接的说法，选项含义和数量不变。"
                "只输出 JSON：{\"question\":\"...\",\"options\":[\"...\",...]}。"
            ) % (
                state["meta"].get("topic"), section.get("name"), old_text,
                json.dumps(option_texts, ensure_ascii=False), answers or "（尚未回答）")
            raw = _llm_text(settings, "你是备课共创助手，只改写提问句和选项，不改问题目的。", prompt, 500)
            match = re.search(r"\{.*\}", raw, re.S)
            if match:
                data = json.loads(match.group(0))
                new_text = _text(data.get("question"), 200)
                new_options = [str(value).strip()[:120] for value in (data.get("options") or []) if str(value).strip()]
                if new_text:
                    return new_text, new_options
        except Exception:
            pass
    index = int(question.get("_rephrase_index") or 0)
    question["_rephrase_index"] = index + 1
    return _rephrase_fallback(old_text, index), option_texts


def _rephrase_fallback(text: str, index: int) -> str:
    origin = text.strip()
    if not origin:
        return origin
    parts = [part.strip().rstrip("。；，、") for part in re.split(r"[？?]+", origin) if part.strip()]
    parts = [part for part in parts if part]
    if len(parts) >= 2:
        shift = index % len(parts)
        rotated = parts[shift:] + parts[:shift]
        candidate = "？".join(rotated) + "？"
        if candidate != origin:
            return candidate
    replacements = [
        [("本课", "这一课"), ("这节课", "这一节课"), ("怎么", "怎样"), ("什么", "哪些"), ("请写", "请列出"), ("希望", "期待"), ("上次", "之前"), ("最可能", "最容易")],
        [("这节", "这一节"), ("怎么", "如何"), ("哪些", "什么"), ("请给出", "请说出"), ("希望", "希望"), ("上次", "上一次"), ("最可能", "可能最")],
    ]
    candidate = origin.rstrip("。；，、")
    for old, new in replacements[index % len(replacements)]:
        if old != new:
            candidate = candidate.replace(old, new)
    if not candidate.endswith(("？", "?")):
        candidate += "？"
    return candidate


def _explain_question(settings: Settings | None, state: dict, section: dict, question: dict) -> str:
    old_text = str(question.get("text") or "")
    options = [str(item.get("text") or "") for item in _question_options(question)]
    if settings is not None:
        try:
            prompt = (
                "课题：%s\n环节：%s\n问题：%s\n选项：%s\n"
                "请向教师详细解释这个问题：它想确认什么、为什么在这个环节问、教师可以怎样理解这些选项。"
                "不要改写题目，不要替教师回答。输出 2–4 句中文，不超过 220 字。"
            ) % (state["meta"].get("topic"), section.get("name"), old_text, "；".join(options) or "无固定选项")
            text = _llm_text(settings, "你是备课共创助手，只解释问题，不改题。", prompt, 500).strip()
            if text:
                return text[:600]
        except Exception:
            pass
    return "这道题想确认的是：%s。它出现在「%s」环节，是为了让后续初稿有具体判断，而不是先写成通用套话。%s" % (
        old_text.rstrip("？?"), section.get("name") or "当前",
        ("选项分别对应不同处理方向，选最接近课堂实际的一项即可。" if options else "回答时写清一个具体动作或判断即可。"))


def chat_action(db: Database, lesson_id: str, message_id: str, action: str, text: str = "", expected_revision: int | None = None, settings: Settings | None = None) -> dict:
    state = load_lesson(db, lesson_id)
    message = next((item for item in state.get("chat") or [] if str(item.get("id")) == str(message_id)), None)
    if message is None:
        raise BadRequest("消息不存在", code="message_not_found")
    kind = str(message.get("type") or "")
    refs = message.get("refs") or []
    question_ref = next((ref for ref in refs if isinstance(ref, dict) and ref.get("type") == "question"), None)
    question = None
    section = None
    if question_ref:
        for candidate in state.get("sections") or []:
            found = next((item for item in candidate.get("questions") or [] if str(item.get("id")) == str(question_ref.get("id"))), None)
            if found:
                question = found
                section = candidate
                break
    if kind == "question":
        if action in ("rephrase_question", "regenerate_question") and question is not None:
            new_text, new_option_texts = _rephrase_question(settings, state, section, question)
            question["text"] = new_text
            options = _question_options(question)
            for index, option in enumerate(options):
                if index < len(new_option_texts) and new_option_texts[index]:
                    option["text"] = new_option_texts[index]
            for item in state.get("chat") or []:
                if item.get("type") != "question":
                    continue
                if str(item.get("id")) == str(message_id) or any(
                    isinstance(ref, dict) and ref.get("type") == "question" and str(ref.get("id")) == str(question.get("id"))
                    for ref in item.get("refs") or []
                ):
                    item["text"] = new_text
        elif action == "explain_question" and question is not None:
            explanation = _explain_question(settings, state, section, question)
            _append_chat(state, "ai", "explanation", explanation, [{"type": "question", "id": question.get("id")}])
        else:
            raise BadRequest("不支持的问题操作", code="bad_chat_action")
    elif kind == "answer" and question is not None and section is not None:
        if action == "reanswer":
            question["answer"] = None
            question["status"] = "asked"
            section["draft"] = None
            section["status"] = "asking"
            section["checks"] = []
            state["checks"] = []
            state["chat"] = [item for item in state.get("chat") or [] if str(item.get("id")) != str(message_id)]
            _append_chat(state, "ai", "supplement", "请重新回答：" + str(question.get("text") or ""))
        elif action == "supplement_answer":
            supplement = _text(text, 500)
            if not supplement:
                raise BadRequest("请先填写补充内容", code="empty_supplement")
            answer = question.get("answer") or {}
            answer["text"] = (str(answer.get("text") or "") + "；补充：" + supplement).strip("；")
            question["answer"] = answer
            _append_chat(state, "ai", "supplement", "已把补充写回这题回答，工作区会同步显示。")
        else:
            raise BadRequest("不支持的回答操作", code="bad_chat_action")
    else:
        raise BadRequest("这条记录不可操作", code="message_not_actionable")
    _append_event(state, "chat_supplement", {"message_id": message_id, "action": action})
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


def _structure_ready(state: dict, sid: int) -> bool:
    section = _section_by_id(state, sid)
    if section.get("status") == "skipped":
        return bool(GENERIC_SECTION_TEXT.get(sid))
    return bool(_section_text(state, sid).strip())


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
    course_type = state["meta"].get("course_type") or "叙事类现代文"
    keywords = COURSE_TYPE_KEYWORDS.get(course_type, ())
    c8 = any(word in text6 + text7 + _section_text(state, 9) for word in keywords)
    text11 = _section_text(state, 11)
    c9 = ("出处" in text11) or ("KB" in text11) or ("⚠️" in text11)
    mandatory = [
        ("M1", "教学目标有内容", _structure_ready(state, 4), "建议先完成教学目标，再生成教案", "建议写出这节课学生要完成的可观察动作"),
        ("M2", "教学过程有内容", _structure_ready(state, 6), "建议先完成教学过程，再生成教案", "建议写清环节、学生动作和教师动作"),
        ("M3", "评价设计有内容", _structure_ready(state, 7), "建议先完成评价设计，再生成教案", "建议写出一道出口题和判断标准"),
        ("M4", "作业设计有内容", _structure_ready(state, 9), "建议先完成作业设计，再生成教案", "建议写清基础、提升和拓展作业"),
    ]
    checks = [
        ("C1", "目标动词可观察", c1, "建议写一个学生课堂上看得到的动作", "建议把「体会父爱」换成「圈出两处动作，说出父亲当时的难处」"),
        ("C2", "判断标准含比例/数量/句式", c2, "建议补「至少八成学生能…」或「用『这里写出…』说完整」", "建议至少八成学生能独立完成，并用一句话说明依据"),
        ("C3", "学生动作至少一项独处", c3, "建议加一段「独立圈画 4 分钟」", "建议独处 5 分钟，教师不说话，只巡视"),
        ("C4", "教师开口 ≤10 分钟", c4, "建议压缩到 10 分钟内，当前约 %d 分钟" % c4_value, "建议对话环节教师只追问依据，不评价"),
        ("C5", "每课至少砍一项", c5, "建议写清这节课不教什么", "建议删掉一段教师逐句讲解，保留学生圈画"),
        ("C6", "三套预案齐全", c6, "建议补齐时间紧/学生秒会/全班卡住三条", "建议时间紧删对话；秒会换同类片段；卡住退到圈一处"),
        ("C7", "时间合计 = 课时", c7, "建议按课时重排，当前为 %d 分钟" % duration, "建议 3+5+3+10+10+5+9=45"),
        ("C8", "课型专属底线", c8, "建议补上「%s」的课型底线" % COURSE_TYPE_BOTTOM_LINES.get(course_type, "课型底线"), "建议按课型加一条可检查的追问或动作"),
        ("C9", "引用有出处", c9, "建议给课标/课文引用补出处标记", "建议在参考来源里写出 KB 出处，查不到标 ⚠️待核对"),
    ]
    result = [{"rule": rule, "title": title, "status": "pass" if ok else "fail", "message": message, "fix": fix, "mandatory": True, "optional": False} for rule, title, ok, message, fix in mandatory]
    result += [{"rule": rule, "title": title, "status": "pass" if ok else "fail", "message": message, "fix": fix, "mandatory": False, "optional": True} for rule, title, ok, message, fix in checks]
    return result


def set_reflection(db: Database, lesson_id: str, text: str, expected_revision: int | None = None) -> dict:
    state = load_lesson(db, lesson_id)
    value = _text(text, 2000)
    if not value:
        raise BadRequest("请先写课后三行反思", code="reflection_required")
    state["reflection"] = {"written": True, "text": value}
    _append_event(state, "reflection_written", {})
    return _persist(db, state, expected_revision)


def polish_reflection(db: Database, lesson_id: str, text: str, settings: Settings | None = None) -> dict:
    state = load_lesson(db, lesson_id)
    raw = _text(text, 2000)
    if not raw:
        raise BadRequest("请先输入关键词或初稿", code="empty_reflection")
    if settings is not None:
        try:
            prompt = (
                "课题：%s\n教师原始反思关键词/初稿：\n%s\n"
                "请润色成 3 行课后反思，保留教师原意和具体课堂事实，不编造；"
                "每行一句话，直接输出三行，不要标题和解释。"
            ) % (state["meta"].get("topic"), raw)
            polished = _llm_text(settings, "你是教学反思润色助手，保留教师语气和事实，只做通顺化。", prompt, 500).strip()
            if polished:
                return {"text": polished[:2000]}
        except Exception:
            pass
    return {"text": raw}


def archive_lesson(db: Database, lesson_id: str, expected_revision: int | None = None, scope: str = "all", settings: Settings | None = None) -> dict:
    state = load_lesson(db, lesson_id)
    if not (state.get("reflection") or {}).get("written"):
        raise BadRequest("反思未写不能归档", code="reflection_required")
    state["status"] = "archived"
    text = " ".join(_section_text(state, sid) for sid in (4, 5, 6, 7, 9))
    scope = scope if scope in ("all", "workflow", "format", "style", "workflow_format", "workflow_style", "format_style") else "all"
    archive_data = {"archived_at": now_iso(), "scope": scope}
    if scope in ("all", "style", "workflow_style", "format_style"):
        archive_data["style"] = {
            "verbs": [word for word in OBSERVABLE if word in text][:3],
            "measure": "比例/数量/句式" if re.search(r"(至少|八成|句|处|个|条)", _section_text(state, 4) + _section_text(state, 7)) else "待补",
            "question": "依据在哪一句？" if "依据" in text else "先说出你的判断",
            "cut": "删掉一段教师讲解" if any(word in text for word in ("删", "砍", "不教")) else "待补",
            "structure": "独处—对话—公开" if "独处" in _section_text(state, 6) else "待补",
            "scaffold": "圈画—句式—对照",
            "insight": state["reflection"]["text"][:120],
            "summary": "这节课的取舍与追问已记录",
            "reusable": True,
        }
        style_text = " ".join(_section_text(state, sid) for sid in (3, 4, 5, 6, 7, 9))
        description = ""
        if settings is not None:
            try:
                prompt = (
                    "课题：%s\n课型：%s\n教案环节内容：\n%s\n"
                    "请总结这节教案体现出的教学风格，只输出一段不超过80字的中文描述，"
                    "聚焦可复用的教学取向、课堂组织与提问方式，不要评价，不要标题。"
                ) % (state["meta"].get("topic"), state["meta"].get("course_type"), style_text[:5000])
                description = _llm_text(settings, "你是教学风格总结助手，只提炼可复用的教学取向。", prompt, 300).strip()[:300]
            except Exception:
                description = ""
        archive_data["style"]["description"] = description
        if description:
            archive_data["style"]["summary"] = description
    state["archive"] = archive_data
    _append_event(state, "archived", {})
    return _persist(db, state, expected_revision)


TEMPLATE_ELEMENT_ORDER = ("workflow", "format", "style")
TEMPLATE_ELEMENT_LABELS = {"workflow": "工作流", "format": "教案格式", "style": "教学风格"}


def _scope_elements(scope: str) -> list[str]:
    if scope == "all":
        return list(TEMPLATE_ELEMENT_ORDER)
    return [key for key in TEMPLATE_ELEMENT_ORDER if key in str(scope or "").split("_")]


def _elements_scope(elements: list[str]) -> str:
    chosen = [key for key in TEMPLATE_ELEMENT_ORDER if key in elements]
    if len(chosen) == 3:
        return "all"
    return "_".join(chosen) if chosen else "none"


def _archive_elements(state: dict) -> list[str]:
    archive = state.get("archive") or {}
    elements = _scope_elements(str(archive.get("scope") or ""))
    if elements:
        return elements
    if archive:
        elements = ["workflow"]
        if (state.get("meta") or {}).get("template_id"):
            elements.append("format")
        if archive.get("style"):
            elements.append("style")
    return elements


def update_archive_scope(db: Database, lesson_id: str, elements: list[str], expected_revision: int | None = None) -> dict:
    state = load_lesson(db, lesson_id)
    scope = _elements_scope([str(item) for item in elements or []])
    if scope == "none":
        state["archive"] = None
        state["status"] = "done"
    else:
        if not state.get("archive"):
            state["archive"] = {"archived_at": now_iso()}
        state["archive"]["scope"] = scope
        state["status"] = "archived"
    _append_event(state, "archive_scope_updated", {"scope": scope, "elements": [str(item) for item in elements or []]})
    return _persist(db, state, expected_revision)


def _template_paragraphs(document):
    """Yield body paragraphs and table-cell paragraphs in template order."""
    for paragraph in document.paragraphs:
        yield paragraph
    for table in document.tables:
        seen = set()
        for row in table.rows:
            for cell in row.cells:
                key = id(cell._tc)
                if key in seen:
                    continue
                seen.add(key)
                for paragraph in cell.paragraphs:
                    yield paragraph


def _heading_key(value: str) -> str:
    return re.sub(r"[\s\d.、:：（）()\[\]【】]+", "", value or "").strip()


def _is_placeholder(value: str) -> bool:
    text = (value or "").strip()
    if not text:
        return True
    return bool(re.match(r"^(请|填写|点击|此处|输入|内容|（|\()", text) or re.fullmatch(r"[_\-—\s]+", text))


def _section_content(state: dict, sid: int) -> list[str]:
    meta = state["meta"]
    section_state = _section_by_id(state, sid)
    if section_state.get("status") == "skipped" and sid in GENERIC_SECTION_TEXT:
        return [GENERIC_SECTION_TEXT[sid]]
    if sid == 1:
        return ["%s：%s" % (preset["label"], preset["value"]) for preset in state["presets"]]
    if sid == 2:
        text = _section_text(state, 2)
        return [text or "从本机知识库检索课标条目，写出出处；查不到时标 ⚠️待核对。"]
    if sid == 10:
        return [((state.get("reflection") or {}).get("text") or "（课后补写）")]
    if sid == 11:
        return ["依据：教师回答、学情数据、知识库与常规教法；逐条标注已核验/待核对。"]
    section = _section_by_id(state, sid)
    blocks = ((section.get("draft") or {}).get("blocks") or [])
    content = [str(block.get("text") or "") for block in blocks if str(block.get("text") or "").strip()]
    rationale = str(section.get("rationale") or "").strip()
    if len(rationale) > 2 and not re.fullmatch(r"[0-9一二三四五六七八九十\s.。;；]+", rationale):
        content.append("取舍理由：" + rationale)
    return content or ["（待补）"]


def _insert_paragraph_after(paragraph, text: str, style=None):
    from docx.oxml import OxmlElement
    from docx.text.paragraph import Paragraph

    new_p = OxmlElement("w:p")
    paragraph._p.addnext(new_p)
    created = Paragraph(new_p, paragraph._parent)
    created.text = text
    if style is not None:
        try:
            created.style = style
        except Exception:
            pass
    return created


def _table_target_cell(paragraph):
    from docx.table import _Cell

    parent = paragraph._parent
    if not isinstance(parent, _Cell):
        return None
    tc = parent._tc
    tr = tc.getparent()
    cells = tr.tc_lst
    if len(cells) > 1 and tc is cells[0]:
        return _Cell(cells[-1], parent._parent)
    return parent


def _fill_anchor(anchor, content: list[str], normal_style):
    from docx.table import _Cell

    target = _table_target_cell(anchor)
    if target is not None:
        reuse = next((paragraph for paragraph in target.paragraphs if _is_placeholder(paragraph.text)), None)
        if reuse is None and target.paragraphs:
            reuse = target.paragraphs[-1]
        parent = target
    else:
        reuse = None
        next_p = anchor._p.getnext()
        if next_p is not None and next_p.tag.endswith("}p"):
            try:
                from docx.text.paragraph import Paragraph
                candidate = Paragraph(next_p, anchor._parent)
                if _is_placeholder(candidate.text):
                    reuse = candidate
            except Exception:
                reuse = None
        parent = anchor._parent
    style = normal_style
    if reuse is not None:
        if reuse.style is not None and not (reuse.style.name or "").lower().startswith("heading"):
            style = reuse.style
        reuse.text = content[0]
        last = reuse
    else:
        last = _insert_paragraph_after(anchor, content[0], style)
    for text in content[1:]:
        last = _insert_paragraph_after(last, text, style)


def _set_text_preserve(paragraph, text: str) -> None:
    runs = paragraph.runs
    if runs:
        runs[0].text = text
        for extra in runs[1:]:
            extra._element.getparent().remove(extra._element)
    else:
        paragraph.add_run(text)


def _copy_run_format(source, target) -> None:
    from copy import deepcopy

    if not source.runs or not target.runs:
        return
    source_rpr = source.runs[0]._r.rPr
    if source_rpr is None:
        return
    target_rpr = target.runs[0]._r.get_or_add_rPr()
    for child in list(source_rpr):
        target_rpr.append(deepcopy(child))


def _cell_set_text(cell, contents: list[str]) -> None:
    paragraphs = cell.paragraphs
    if not paragraphs:
        paragraphs = [cell.add_paragraph()]
    anchor = paragraphs[0]
    _set_text_preserve(anchor, contents[0] if contents else "")
    for paragraph in paragraphs[1:]:
        paragraph.text = ""
    for text in contents[1:]:
        created = _insert_paragraph_after(anchor, text, anchor.style)
        _copy_run_format(anchor, created)
        anchor = created


def _value_for_basic_label(state: dict, label: str) -> str:
    text = _heading_key(label)
    meta = state["meta"]
    if text in ("课题", "课题名称"):
        return str(meta.get("topic") or "")
    if text in ("班级", "年级班级"):
        return str(meta.get("class_name") or "")
    if text == "年级":
        return str(meta.get("grade") or "")
    if text == "学科":
        return str(meta.get("subject") or "")
    if text in ("课时", "课时长度"):
        return ("%s 分钟" % meta.get("duration_min")) if meta.get("duration_min") else ""
    if text in ("教师", "授课教师"):
        return str(meta.get("teacher_name") or "")
    if text == "课型":
        return str(meta.get("course_type") or "")
    for preset in state.get("presets") or []:
        if _heading_key(preset.get("label") or "") == text:
            return str(preset.get("value") or "")
    return ""


def _section_for_label(value: str):
    key = _heading_key(value)
    for sid, name, _ in SECTION_DEFS:
        if _heading_key(name) in key:
            return sid
    return None


def _section_for_table(table, mapping, document):
    from docx.text.paragraph import Paragraph

    first_text = " ".join(cell.text for cell in table.rows[0].cells) if table.rows else ""
    key = _heading_key(first_text)
    for sid, name, _ in SECTION_DEFS:
        if _heading_key(name) in key:
            return sid
    previous = table._tbl.getprevious()
    while previous is not None and not previous.tag.endswith("}p"):
        previous = previous.getprevious()
    if previous is not None:
        try:
            text = Paragraph(previous, document).text or ""
        except Exception:
            text = ""
        key = _heading_key(text)
        for sid, name, _ in SECTION_DEFS:
            if _heading_key(name) in key:
                return sid
    return None


def _fill_template_tables(document, state: dict, mapping: dict, filled: set[int]) -> None:
    for table in document.tables:
        row_filled = False
        for row in table.rows:
            cells = row.cells
            if len(cells) < 2:
                continue
            row_sid = _section_for_label(cells[0].text or "")
            if row_sid is not None:
                _cell_set_text(cells[-1], _section_content(state, row_sid))
                filled.add(row_sid)
                row_filled = True
                continue
            for index, cell in enumerate(cells):
                if index + 1 >= len(cells) or (cells[index + 1].text or "").strip():
                    continue
                value = _value_for_basic_label(state, cell.text or "")
                if value:
                    _cell_set_text(cells[index + 1], [value])
                    filled.add(1)
        if row_filled:
            continue
        sid = _section_for_table(table, mapping, document)
        if sid is not None:
            target = table.rows[-1].cells[-1] if table.rows else None
            if target is not None:
                _cell_set_text(target, _section_content(state, sid))
                filled.add(sid)


def _fill_template_document(template_path: Path, state: dict, failed: list[dict]):
    from docx import Document
    from docx.shared import Pt

    document = Document(str(template_path))
    normal_style = document.styles["Normal"] if "Normal" in [style.name for style in document.styles] else None
    try:
        row = _template_row_from_state(state)
    except Exception:
        row = None
    mapping = {}
    if row is not None:
        try:
            mapping = {int(item["section_id"]): item.get("heading") or "" for item in json.loads(row.get("sections") or "[]")}
        except (ValueError, TypeError):
            mapping = {}
    filled = set()
    _fill_template_tables(document, state, mapping, filled)
    anchors = {}
    for paragraph in _template_paragraphs(document):
        text = (paragraph.text or "").strip()
        if not text:
            continue
        key = _heading_key(text)
        for sid, name, _ in SECTION_DEFS:
            heading = mapping.get(sid) or name
            if key and (_heading_key(heading) == key or _heading_key(name) in key):
                anchors.setdefault(sid, paragraph)
    for sid, name, _ in SECTION_DEFS:
        if sid in filled:
            continue
        content = _section_content(state, sid)
        if not content or content == ["（课后补写）"]:
            if sid == 10 and not (state.get("reflection") or {}).get("text"):
                continue
        anchor = anchors.get(sid)
        if anchor is not None:
            _fill_anchor(anchor, content, normal_style)
        else:
            document.add_heading(name if sid == 1 else "%d. %s" % (sid, name), 1)
            for text in content:
                document.add_paragraph(text)
    title_exists = any((paragraph.style.name or "").lower().startswith("title") for paragraph in document.paragraphs[:8])
    if not title_exists:
        first = document.paragraphs[0] if document.paragraphs else None
        if first is not None:
            first.insert_paragraph_before(state["meta"].get("topic") or "教案", style="Title")
        else:
            document.add_heading(state["meta"].get("topic") or "教案", 0)
    if failed:
        title = next((paragraph for paragraph in document.paragraphs if (paragraph.style.name or "").lower().startswith("title")), None)
        notice = "草稿导出：以下硬门禁未通过，需教师复核：" + "、".join(item["rule"] for item in failed)
        if title is not None:
            _insert_paragraph_after(title, notice, normal_style)
        else:
            document.add_paragraph(notice)
    return document



_TEMPLATE_SECTION_ALIASES = [
    ("教材与学情分析", 3), ("内容分析", 3), ("教材分析", 3), ("学情分析", 3),
    ("教学重难点", 5), ("教学重点", 5), ("教学难点", 5),
    ("课标依据", 2), ("教学目标", 4), ("教学过程", 6), ("教学环节", 6),
    ("评价关注点", 7), ("评价设计", 7), ("板书设计", 8), ("作业设计", 9),
    ("教学反思", 10), ("参考来源", 11),
]


def _unique_row_cells(row):
    seen = set()
    cells = []
    for cell in row.cells:
        key = id(cell._tc)
        if key in seen:
            continue
        seen.add(key)
        cells.append(cell)
    return cells


def _template_section_id(value: str):
    key = _heading_key(value)
    if not key:
        return None
    for name, sid in _TEMPLATE_SECTION_ALIASES:
        if _heading_key(name) in key:
            return sid
    return None


def _template_row_content(state: dict, label: str, sid: int) -> list[str]:
    content = _section_content(state, sid)
    if sid == 3 and len(content) > 1:
        half = max(1, len(content) // 2)
        if "内容" in label or "教材" in label:
            return content[:half]
        if "学情" in label:
            return content[half:]
    if sid == 5 and len(content) > 1:
        half = max(1, len(content) // 2)
        if "重点" in label:
            return content[:half]
        if "难点" in label:
            return content[half:]
    return content


def _clear_cell(cell) -> None:
    for paragraph in cell.paragraphs:
        paragraph.text = ""


def _mapped_section_id(value: str, mapping: dict):
    key = _heading_key(value)
    for sid, heading in (mapping or {}).items():
        if heading and _heading_key(str(heading)) == key:
            return int(sid)
    return _template_section_id(value)


def _process_bounds(table, mapping: dict):
    for header_index, row in enumerate(table.rows):
        cells = _unique_row_cells(row)
        text = " ".join(cell.text for cell in cells)
        if "教学环节" in text or "教与学活动" in text:
            end = len(table.rows)
            for index in range(header_index + 1, len(table.rows)):
                next_cells = _unique_row_cells(table.rows[index])
                first = next_cells[0].text if next_cells else ""
                sid = _mapped_section_id(first, mapping)
                if sid is not None and sid != 6:
                    end = index
                    break
            return header_index, header_index + 1, end
    return None


def _fill_one_template_table(table, state: dict, filled: set[int], mapping: dict) -> None:
    bounds = _process_bounds(table, mapping)
    header_index = bounds[0] if bounds else -1
    start = bounds[1] if bounds else -1
    end = bounds[2] if bounds else -1
    for index, row in enumerate(table.rows):
        cells = _unique_row_cells(row)
        if len(cells) < 2:
            continue
        if index == header_index:
            continue
        if bounds and start <= index < end:
            continue
        sid = _mapped_section_id(cells[0].text or "", mapping)
        if sid is not None:
            _cell_set_text(cells[-1], _template_row_content(state, cells[0].text or "", sid))
            filled.add(sid)
            continue
        filled_basic = False
        for cell_index in range(0, len(cells) - 1, 2):
            value = _value_for_basic_label(state, cells[cell_index].text or "")
            if value:
                _cell_set_text(cells[cell_index + 1], [value])
                filled_basic = True
                filled.add(1)
        if filled_basic:
            continue
        for cell in cells[1:]:
            _clear_cell(cell)
    if bounds:
        header_index, start, end = bounds
        process_blocks = _section_content(state, 6)
        evaluation_blocks = _section_content(state, 7)
        for offset, row in enumerate(table.rows[start:end]):
            cells = _unique_row_cells(row)
            if len(cells) < 2:
                continue
            if offset < len(process_blocks):
                _cell_set_text(cells[0], ["环节 %d" % (offset + 1)])
                _cell_set_text(cells[1], [process_blocks[offset]])
                if len(cells) > 2:
                    _cell_set_text(cells[-1], [evaluation_blocks[offset] if offset < len(evaluation_blocks) else ""])
            else:
                for cell in cells:
                    _clear_cell(cell)
        filled.add(6)
        filled.add(7)


def _clear_template_body(document, state: dict):
    title = None
    subtitle = None
    for paragraph in document.paragraphs:
        text = (paragraph.text or "").strip()
        if not text:
            continue
        if title is None and ("教学设计" in text or "教案" in text or (paragraph.style.name or "").lower().startswith("title")):
            title = paragraph
            continue
        if title is not None and subtitle is None and not (paragraph.style.name or "").lower().startswith("heading"):
            subtitle = paragraph
            break
    topic = state["meta"].get("topic") or "教案"
    if title is not None:
        _set_text_preserve(title, "《%s》教学设计" % topic)
    else:
        first = document.paragraphs[0] if document.paragraphs else None
        if first is not None:
            title = first.insert_paragraph_before("《%s》教学设计" % topic, style="Title")
        else:
            title = document.add_heading("《%s》教学设计" % topic, 0)
    meta = state["meta"]
    subtitle_text = " ".join([str(meta.get("grade") or ""), str(meta.get("subject") or ""), str(meta.get("textbook") or ""), (str(meta.get("duration_min") or "") + "分钟") if meta.get("duration_min") else ""]).strip()
    if subtitle is not None:
        _set_text_preserve(subtitle, subtitle_text)
    title_element = title._p if title is not None else None
    subtitle_element = subtitle._p if subtitle is not None else None
    for paragraph in document.paragraphs:
        if paragraph._p is title_element or paragraph._p is subtitle_element:
            continue
        style = (getattr(paragraph.style, "name", "") or "").lower()
        if style.startswith("heading") or style.startswith("title"):
            continue
        text = (paragraph.text or "").strip()
        if text and len(text) <= 12 and (_template_section_id(text) or _value_for_basic_label(state, text)):
            continue
        paragraph.text = ""
    return title


def _render_template_document(template_path: Path, state: dict, failed: list[dict]):
    from docx import Document

    document = Document(str(template_path))
    title = _clear_template_body(document, state)
    mapping = {}
    row = state.get("_template_row")
    if row is not None:
        try:
            mapping = {int(item["section_id"]): item.get("heading") or "" for item in json.loads(row.get("sections") or "[]")}
        except (ValueError, TypeError):
            mapping = {}
    filled: set[int] = set()
    for table in document.tables:
        _fill_one_template_table(table, state, filled, mapping)
    anchors = {}
    for paragraph in document.paragraphs:
        text = (paragraph.text or "").strip()
        if not text or not (paragraph.style.name or "").lower().startswith("heading"):
            continue
        sid = _mapped_section_id(text, mapping)
        if sid is not None:
            anchors.setdefault(sid, paragraph)
    for sid, name, _ in SECTION_DEFS:
        if sid in filled:
            continue
        content = _section_content(state, sid)
        if sid == 10 and not (state.get("reflection") or {}).get("text"):
            content = ["（课后补写）"]
        anchor = anchors.get(sid)
        normal = document.styles["Normal"] if "Normal" in [item.name for item in document.styles] else None
        if anchor is not None:
            _fill_anchor(anchor, content, normal)
        elif sid != 11:
            document.add_heading("%d. %s" % (sid, name), 1)
            for text in content:
                document.add_paragraph(text)
    for section in state.get("sections") or []:
        if not section.get("custom"):
            continue
        document.add_heading(section.get("name") or "自定义环节", 1)
        for text in _section_content(state, int(section["id"])):
            document.add_paragraph(text)
    if failed:
        normal = document.styles["Normal"] if "Normal" in [item.name for item in document.styles] else None
        notice = "草稿导出：以下硬门禁未通过，需教师复核：" + "、".join(item["rule"] for item in failed)
        if title is not None:
            _insert_paragraph_after(title, notice, normal)
        else:
            document.add_paragraph(notice)
    return document

def _template_row_from_state(state: dict):
    template_id = state["meta"].get("template_id") or ""
    if not template_id:
        return None
    # The DB row is attached by generate_docx before rendering.
    return state.get("_template_row")


def generate_docx(db: Database, settings_documents_dir: Path, lesson_id: str, override: bool = False, override_reason: str = "") -> tuple[dict, Path]:
    state = load_lesson(db, lesson_id)
    checks = check_lesson(state)
    failed = [item for item in checks if item["status"] == "fail"]
    blocking = [item for item in failed if item.get("mandatory")]
    if blocking and not override:
        raise BadRequest("关键结构不完整，先补齐或勾选强制导出：" + "、".join(item["rule"] for item in blocking), code="checks_failed")
    from docx import Document
    from docx.shared import Pt
    template = None if state["meta"].get("use_default_template") else _template_row(db, state["meta"].get("template_id") or "")
    state["_template_row"] = template
    doc = None
    template_used = False
    if template is not None and str(template.get("kind") or "") == "docx":
        try:
            doc = _render_template_document(Path(template["path"]), state, blocking)
            template_used = True
        except Exception:
            doc = None
    if doc is None and DEFAULT_TEMPLATE_PATH.exists():
        try:
            doc = _render_template_document(DEFAULT_TEMPLATE_PATH, state, blocking)
            template_used = True
        except Exception:
            doc = None
    if doc is None:
        doc = Document()
        doc.add_heading(state["meta"]["topic"], 0)
        if blocking:
            doc.add_paragraph("草稿导出：以下硬门禁未通过，需教师复核")
            for item in blocking:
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
    path = out_dir / ("《" + safe + "》教案.docx")
    doc.save(str(path))
    state["status"] = "done"
    state["output"] = {"filename": path.name, "path": str(path), "checks_failed": [item["rule"] for item in failed], "override": bool(blocking and override), "override_reason": _text(override_reason) if blocking else "", "template_used": template_used, "default_template_used": bool(template_used and state["meta"].get("use_default_template"))}
    _append_event(state, "docx_generated", {"file": path.name})
    _persist(db, state)
    return state, path


def save_template(db: Database, documents_dir: Path, filename: str, data: bytes) -> dict:
    display_name = Path(filename or "template.docx").name
    suffix = Path(display_name).suffix.lower()
    if suffix not in (".docx", ".md"):
        raise BadRequest("模板只支持 .docx 或 .md", code="bad_template_type")
    if not data or len(data) > 10 * 1024 * 1024:
        raise BadRequest("模板为空或超过 10 MB", code="bad_template_size")
    out_dir = Path(documents_dir) / "lesson-templates"
    out_dir.mkdir(parents=True, exist_ok=True)
    template_id = _new_id("tpl_")
    path = out_dir / (template_id + suffix)
    path.write_bytes(data)
    sections: list[str] = []
    labels: list[str] = []
    if suffix == ".docx":
        try:
            from docx import Document
            from io import BytesIO
            doc = Document(BytesIO(data))
            for paragraph in _template_paragraphs(doc):
                text = (paragraph.text or "").strip()
                if not text:
                    continue
                style = (getattr(paragraph.style, "name", "") or "").lower()
                if len(text) <= 40 and text[:80] not in labels:
                    labels.append(text[:80])
                if style.startswith("heading") or style in ("title", "subtitle") or _heading_key(text) in {_heading_key(name) for _, name, _ in SECTION_DEFS}:
                    if text[:80] not in sections:
                        sections.append(text[:80])
        except Exception as exc:
            raise BadRequest("无法解析 .docx 模板：" + str(exc), code="bad_template") from exc
    else:
        for line in data.decode("utf-8", "replace").splitlines():
            if line.lstrip().startswith("#"):
                label = line.lstrip("#").strip()[:80]
                sections.append(label)
                if label not in labels:
                    labels.append(label)
    mapped = []
    for sid, section_name, _ in SECTION_DEFS:
        match = next((item for item in sections if section_name in item or item in section_name), "")
        mapped.append({"section_id": sid, "section": section_name, "heading": match})
    db.execute(
        "INSERT INTO lesson_templates (id, filename, kind, path, sections, labels, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (template_id, display_name, suffix.lstrip("."), str(path), json.dumps(mapped, ensure_ascii=False), json.dumps(labels, ensure_ascii=False), now_iso()),
    )
    return {"id": template_id, "filename": display_name, "kind": suffix.lstrip("."), "sections": mapped, "labels": labels, "path": str(path)}


def list_templates(db: Database) -> list[dict]:
    rows = db.query("SELECT id, filename, kind, sections, labels, created_at FROM lesson_templates ORDER BY created_at DESC LIMIT 20")
    out = []
    for row in rows:
        item = dict(row)
        try: item["sections"] = json.loads(item["sections"] or "[]")
        except ValueError: item["sections"] = []
        try: item["labels"] = json.loads(item.get("labels") or "[]")
        except ValueError: item["labels"] = []
        out.append(item)
    return out


def _derive_template_labels(row: dict) -> list[str]:
    if str(row.get("kind") or "") != "docx":
        return []
    try:
        from docx import Document
        document = Document(str(row.get("path") or ""))
        labels = []
        for paragraph in _template_paragraphs(document):
            text = (paragraph.text or "").strip()
            if text and len(text) <= 40 and text not in labels:
                labels.append(text)
        return labels
    except Exception:
        return []


def template_structure(db: Database, template_id: str) -> dict:
    row = _template_row(db, template_id)
    if row is None:
        raise NotFound("模板不存在", code="template_not_found")
    try: sections = json.loads(row.get("sections") or "[]")
    except ValueError: sections = []
    try: labels = json.loads(row.get("labels") or "[]")
    except ValueError: labels = []
    if not labels:
        labels = _derive_template_labels(row)
        if labels:
            db.execute("UPDATE lesson_templates SET labels = ? WHERE id = ?", (json.dumps(labels, ensure_ascii=False), template_id))
    return {"id": row["id"], "filename": row["filename"], "labels": labels, "sections": sections}


def update_template_mapping(db: Database, template_id: str, mapping: dict) -> dict:
    row = _template_row(db, template_id)
    if row is None:
        raise NotFound("模板不存在", code="template_not_found")
    try: labels = json.loads(row.get("labels") or "[]")
    except ValueError: labels = []
    sections = []
    for sid, name, _ in SECTION_DEFS:
        value = str((mapping or {}).get(str(sid)) or "").strip()
        if value and value not in labels:
            raise BadRequest("映射标签不在模板中", code="bad_template_label")
        sections.append({"section_id": sid, "section": name, "heading": value})
    db.execute("UPDATE lesson_templates SET sections = ? WHERE id = ?", (json.dumps(sections, ensure_ascii=False), template_id))
    return template_structure(db, template_id)


def _template_row(db: Database, template_id: str) -> dict | None:
    if not template_id:
        return None
    return db.query_one("SELECT * FROM lesson_templates WHERE id = ?", (template_id,))


def lesson_stats(db: Database) -> dict:
    total = int(db.scalar("SELECT COUNT(*) FROM lesson_cocreate") or 0)
    archived = int(db.scalar("SELECT COUNT(*) FROM lesson_cocreate WHERE status = 'archived'") or 0)
    done = int(db.scalar("SELECT COUNT(*) FROM lesson_cocreate WHERE status = 'done'") or 0)
    return {"total": total, "archived": archived, "done": done, "archive_rate": round(archived / total * 100, 1) if total else 0}


def monthly_review(db: Database) -> dict:
    rows = db.query("SELECT payload FROM lesson_cocreate WHERE status = 'archived'")
    styles = []
    for row in rows:
        try:
            state = json.loads(row["payload"])
            style = (state.get("archive") or {}).get("style") or {}
            if style:
                styles.append(style)
        except ValueError:
            continue
    prompts = [
        "目标动词是否重复？", "判断标准是否有空缺？", "学生动作是否缺类？",
        "最常用的追问是哪句？", "这节课冒出了几个可复用的新想法？",
    ]
    return {"count": len(styles), "prompts": prompts, "verbs": [verb for style in styles for verb in style.get("verbs", [])][:8], "insights": [style.get("insight") for style in styles if style.get("insight")][:5]}


def archived_options(db: Database) -> list[dict]:
    items = []
    for row in db.query("SELECT payload FROM lesson_cocreate WHERE status = 'archived' ORDER BY updated_at DESC LIMIT 50"):
        try:
            state = json.loads(row["payload"])
        except ValueError:
            continue
        meta = state.get("meta") or {}
        archive = state.get("archive") or {}
        elements = _archive_elements(state)
        scope = _elements_scope(elements)
        skipped = [int(section["id"]) for section in state.get("sections") or [] if section.get("status") == "skipped"]
        template = _template_row(db, meta.get("template_id") or "")
        items.append({
            "id": state.get("id"), "topic": meta.get("topic") or "未命名",
            "course_type": meta.get("course_type") or "", "grade": meta.get("grade") or "",
            "scope": scope, "skipped_sections": skipped,
            "can_workflow": "workflow" in elements,
            "can_format": "format" in elements and template is not None,
            "can_style": "style" in elements and bool((state.get("archive") or {}).get("style")),
            "style_description": str(((state.get("archive") or {}).get("style") or {}).get("description") or ""),
            "template_id": meta.get("template_id") or "",
            "template_name": template.get("filename") if template else "",
            "archived_at": archive.get("archived_at") or "",
        })
    return items


def list_lessons(db: Database, limit: int = 30) -> list[dict]:
    rows = db.query("SELECT id, topic, subject, grade, status, revision, updated_at, payload FROM lesson_cocreate ORDER BY updated_at DESC LIMIT ?", (limit,))
    items = []
    for row in rows:
        item = dict(row)
        item.pop("payload", None)
        try:
            state = json.loads(row["payload"] or "{}")
        except ValueError:
            state = {}
        item["template_elements"] = _archive_elements(state) if state.get("status") == "archived" else []
        item["reflection_saved"] = bool((state.get("reflection") or {}).get("written"))
        items.append(item)
    return items
