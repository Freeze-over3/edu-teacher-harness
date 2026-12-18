"""备课共创：把教案从「填表→一键生成」改为看板上的逐节问答与定稿。

状态以一份 JSON 保存在 ``lesson_cocreate.payload``，服务端只做确定性状态推进、
结构检查和 .docx 生成；自然语言由页面侧的课程共创技能补充，不在这里写模型调用。
"""

from __future__ import annotations

import json
import os
import random
import re
import subprocess
import xml.etree.ElementTree as ET
import sys
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.core.clock import now, now_iso, parse_iso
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
# 教师可见流程固定为 3–9 共 7 节；1/2 仅内部自动生成教案正文，不对教师暴露。
FLOW_IDS = list(LOOP_IDS)
FLOW_TOTAL = len(FLOW_IDS)
AUTO_SECTION_IDS = (1, 2)
REQUIRED_SKIP_IDS = {4, 6}

LESSON_TYPES = ("新授", "复习", "习题", "实验", "写作", "阅读")
# 学科 → 课型。前端下拉会照抄这份映射，必须保持一致。
LESSON_TYPES_BY_SUBJECT = {
    "语文": ("新授", "复习", "习题", "写作", "阅读"),
    "英语": ("新授", "复习", "习题", "写作", "阅读"),
    "数学": ("新授", "复习", "习题", "实验"),
    "物理": ("新授", "复习", "习题", "实验"),
    "化学": ("新授", "复习", "习题", "实验"),
    "生物": ("新授", "复习", "习题", "实验"),
    "科学": ("新授", "复习", "习题", "实验"),
    "信息科技": ("新授", "复习", "习题", "实验"),
    "信息技术": ("新授", "复习", "习题", "实验"),
    "道德与法治": ("新授", "复习", "习题"),
    "政治": ("新授", "复习", "习题"),
    "历史": ("新授", "复习", "习题", "阅读"),
    "地理": ("新授", "复习", "习题", "阅读"),
    "音乐": ("新授", "复习", "习题"),
    "美术": ("新授", "复习", "习题"),
    "体育": ("新授", "复习", "习题"),
    "体育与健康": ("新授", "复习", "习题"),
}


FILE_TYPES = ("教案", "幻灯片")
MODEL_UNAVAILABLE_MESSAGE = "连接不到模型，请检查网络或校内中心后重试"


def lesson_types_for_subject(subject: object) -> list[str]:
    """返回某学科允许的课型；未知学科回退到全部六项。"""
    key = str(subject or "").strip()
    if key:
        for name, values in LESSON_TYPES_BY_SUBJECT.items():
            if key == name or key in name or name in key:
                return list(values)
    return list(LESSON_TYPES)
OPTIONAL_CHECK_RULES = {"C5", "C6", "C8"}
GENERIC_SECTION_TEXT = {
    3: "通用学情：按本班平均水平处理，先复习旧知，再进入本课核心任务。",
    5: "重点：本课核心知识点；难点：学生最容易卡住的一步；突破时给一个可模仿的示例。",
    7: "评价：设一道出口题，能独立完成并说出依据即为达标。",
    8: "板书：左侧写核心问题，中间写关键依据，右侧写结论。",
    9: "作业：基础巩固 + 提升练习 + 拓展选做，总时长控制在 20 分钟内。",
}
SECTION_NAMES = {sid: name for sid, name, _ in SECTION_DEFS}
# 教学过程环节的默认时长（分钟）：合计 45 分钟，与施工文档 §6.4「45 分钟默认表」一致。
DEFAULT_PROCESS_SEGMENTS = (
    ("导入", 3), ("独处", 5), ("对话", 3), ("公开", 10),
    ("追问深化", 10), ("收束", 5), ("机动", 9),
)
# 每个环节默认做什么，和上面的默认时长一一对应。
DEFAULT_PROCESS_ACTIVITIES = {
    "导入": "抛情境或问题",
    "独处": "不说话，巡视",
    "对话": "听，不纠正",
    "公开": "记录，不评价",
    "追问深化": "只追问依据",
    "收束": "留一个可迁移的问题",
    "机动": "留给预案",
}
# 教案表格第一列用中文序号写环节名。
_SEGMENT_NUMERALS = ("一", "二", "三", "四", "五", "六", "七", "八", "九", "十")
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
OBSERVABLE = ("圈出", "勾画", "画出", "写出", "说出", "标注", "复述", "比较", "归纳", "解释", "仿写", "修改", "朗读", "找出", "列举", "完成", "设计", "评价", "推断", "说明", "认读", "拼读", "书写", "背诵", "指出", "标出", "圈画", "描红", "书空", "读准")
INDEPENDENT = ("独处", "独立", "自己", "默读", "圈画", "练习", "静思", "自学", "当堂写")


COURSE_TYPE_KEYWORDS = {
    "字词积累": ("改错", "易错", "当堂"), "古诗词": ("手法", "效果", "诗句"),
    "文言文": ("断句", "依据", "实词"), "叙事类现代文": ("依据", "哪一句", "细节"),
    "说明类现代文": ("材料", "特征", "作证"), "议论类现代文": ("理由", "论据", "论点"),
    "写作课": ("当堂", "改动", "对照"), "名著阅读": ("情节", "原著", "依据"),
    "口语交际": ("互评", "依据", "诉求"), "综合性学习": ("方案", "真实", "执行"),
    "单元整合": ("分类", "分歧", "课文"), "试卷讲评": ("错因", "变式", "改正"),
    "写字书法": ("结构", "对照", "合格"),
}

PRIMARY_COURSE_TYPES = (
    "拼音", "识字写字", "字词积累", "古诗词", "文言文启蒙", "阅读", "习作与写话",
    "口语交际", "整本书阅读", "综合性学习", "单元复习", "试卷讲评",
)
PRIMARY_COURSE_TYPE_BOTTOM_LINES = {
    "拼音": "每个学生当堂开口拼读，能听辨易混音",
    "识字写字": "当堂书空/描红/书写，能说出识记方法",
    "字词积累": "当堂用词说话或写句，改错 ≥1 处",
    "古诗词": "朗读节奏 + 说出诗句画面或关键词",
    "文言文启蒙": "借助注释或插图说出大意，不逐字硬译",
    "阅读": "至少一次回到原句说依据",
    "习作与写话": "当堂产出文字 + 修改前后对照",
    "口语交际": "当堂互评或展示，说清哪句最有效",
    "整本书阅读": "观点落到书中一处具体情节",
    "综合性学习": "产出指向真实对象，有分工与成果",
    "单元复习": "必须处理一次分类分歧或易错点",
    "试卷讲评": "错因具体到可改正的一步，配变式题",
}
PRIMARY_COURSE_TYPE_KEYWORDS = {
    "拼音": ("拼读", "声母", "韵母", "声调", "音节"),
    "识字写字": ("生字", "笔顺", "偏旁", "书写", "田字格", "认读"),
    "字词积累": ("词语", "改错", "组词", "造句"),
    "古诗词": ("诗句", "朗读", "节奏", "画面"),
    "文言文启蒙": ("注释", "大意", "寓言", "文言"),
    "阅读": ("依据", "哪一句", "关键句", "圈画", "批注", "复述"),
    "习作与写话": ("写话", "习作", "当堂", "修改", "对照"),
    "口语交际": ("互评", "倾听", "表达", "情境对话"),
    "整本书阅读": ("情节", "人物", "整本书", "阅读计划"),
    "综合性学习": ("方案", "调查", "分工", "成果"),
    "单元复习": ("分类", "易错", "梳理", "巩固"),
    "试卷讲评": ("错因", "变式", "订正", "改正"),
}
STAGE_LABELS = {
    "primary_low": "小学低年级（1–2 年级）",
    "primary_mid": "小学中年级（3–4 年级）",
    "primary_high": "小学高年级（5–6 年级）",
    "junior": "初中（7–9 年级）",
    "senior": "高中",
}
STAGE_QUESTION_HINTS = {
    "primary_low": "面向小学低年级：问题要短，贴近图片、生活和课堂动作（认读、朗读、圈出、说出），不要抽象术语。",
    "primary_mid": "面向小学中年级：问题围绕圈画、复述、说出依据、仿写等具体动作。",
    "primary_high": "面向小学高年级：问题围绕阅读方法、比较、推断、表达方法，但仍要落到具体动作与依据。",
    "junior": "面向初中：问题围绕文本依据、写法、取舍判断。",
    "senior": "面向高中：问题围绕论证、迁移与表达。",
}


_PRIMARY_GRADE_NUMBERS = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "1": 1, "2": 2, "3": 3, "4": 4, "5": 5, "6": 6}


def _primary_grade_number(text: str) -> int:
    """从「三年级 / 3年级 / 三 / 小学三」里取出小学年级数字；取不到返回 0。"""
    value = re.sub(r"\s+", "", str(text or ""))
    match = re.search(r"([一二三四五六1-6])年级", value)
    if not match:
        match = re.fullmatch(r"(?:小学)?([一二三四五六1-6])(?:年级)?", value)
    if not match:
        match = re.match(r"^(?:小学)?([一二三四五六])(?:[（(]|班)", value)
    return _PRIMARY_GRADE_NUMBERS.get(match.group(1), 0) if match else 0


def _stage_for_grade_number(number: int) -> str:
    if number <= 2:
        return "primary_low"
    if number <= 4:
        return "primary_mid"
    return "primary_high"


def _lesson_stage(meta: dict | None = None, grade: str = "") -> str:
    """按年级/班级判断学段：小学 1–6 年级优先识别，初高中前缀不落到小学，其余默认初中。"""
    meta = meta or {}
    grade_text = str(grade or meta.get("grade") or "").strip()
    raw = " ".join(str(meta.get(key) or "") for key in ("class_name", "stage", "school_stage")) + " " + grade_text
    text = re.sub(r"\s+", "", raw)
    lower = text.lower()
    # 初/高中前缀优先于「X 年级」：「初三年级」「高三年级」不能当成小学三年级。
    if re.search(r"初[一二三1-3]|初中|junior", text, re.I) or re.search(r"[七八九7-9]年级", text):
        return "junior"
    if re.search(r"高[一二三1-3]|高中|senior", text, re.I) or re.search(r"(?:十[一二]?|1[0-2])年级", text):
        return "senior"
    for key in ("primary_low", "primary_mid", "primary_high"):
        if key in lower:
            return key
    number = _primary_grade_number(grade_text)
    if not number:
        match = re.search(r"([一二三四五六1-6])年级", text)
        number = _PRIMARY_GRADE_NUMBERS.get(match.group(1), 0) if match else 0
    if not number:
        match = re.match(r"^(?:小学)?([一二三四五六])(?:[（(]|班)", text)
        number = _PRIMARY_GRADE_NUMBERS.get(match.group(1), 0) if match else 0
    if number:
        return _stage_for_grade_number(number)
    if "低年级" in text or "小学低" in text:
        return "primary_low"
    if "高年级" in text or "小学高" in text:
        return "primary_high"
    if "小学" in text or "中年级" in text or "primary" in lower:
        return "primary_mid"
    return "junior"


def _is_primary(stage: object) -> bool:
    return str(stage or "").startswith("primary")


def _stage_label(stage: object) -> str:
    return STAGE_LABELS.get(str(stage or ""), "学段未注明")


def _course_type_options(stage: object) -> tuple[str, ...]:
    return PRIMARY_COURSE_TYPES if _is_primary(stage) else COURSE_TYPES


def _course_type_bottom_line(stage: object, course_type: object) -> str:
    key = str(course_type or "").strip()
    table = PRIMARY_COURSE_TYPE_BOTTOM_LINES if _is_primary(stage) else COURSE_TYPE_BOTTOM_LINES
    return table.get(key, "按课型常规底线提问")


def _course_type_keywords(stage: object, course_type: object) -> tuple[str, ...]:
    key = str(course_type or "").strip()
    table = PRIMARY_COURSE_TYPE_KEYWORDS if _is_primary(stage) else COURSE_TYPE_KEYWORDS
    return table.get(key, ())


def _lesson_skill_name(meta: dict | None = None, stage: str | None = None) -> str:
    current = stage or _lesson_stage(meta or {})
    return "primary-lesson-plan-coach" if _is_primary(current) else "lesson-plan-coach"


QUESTION_PROMPT_SYSTEM = (
    "你是备课共创的提问助手。你只围绕当前这一节课提问：只允许使用给出的本课课题、"
    "课文原文或摘录，以及教师已答内容；不得出现其他课文的人物、情节、地点、诗句、专有名词；"
    "不得编造原文句子；问题要短、可判断、落到学生课堂上的具体动作。"
    "只输出 JSON 数组，每项含 text 与 options（2–3 个短选项），不要输出任何解释。"
)
NO_EXCERPT_NOTE = "未检索到原文，只依据课题与学科，不得出现任何具体人物/情节/诗句/专有名词。"


def _guess_course_type(subject: str, topic: str, stage: str = "junior") -> str:
    """关键词启发式判定文章类型/小学课型，仅在模型不可用时兜底。"""
    text = str(topic or "")
    if _is_primary(stage):
        if any(word in text for word in ("拼音", "声母", "韵母", "声调", "拼读", "音节")):
            return "拼音"
        if any(word in text for word in ("诗", "词", "曲", "歌", "吟", "颂")):
            return "古诗词"
        if any(word in text for word in ("文言", "古文", "寓言", "小古文")):
            return "文言文启蒙"
        if any(word in text for word in ("识字", "写字", "生字", "笔顺", "偏旁", "书法")):
            return "识字写字"
        if any(word in text for word in ("写话", "习作", "作文", "练笔")):
            return "习作与写话"
        if any(word in text for word in ("口语", "交际", "演讲", "讲故事")):
            return "口语交际"
        if any(word in text for word in ("整本书", "名著", "课外阅读")):
            return "整本书阅读"
        if any(word in text for word in ("综合性学习", "活动", "调查")):
            return "综合性学习"
        if any(word in text for word in ("复习", "单元整理", "梳理")):
            return "单元复习"
        if any(word in text for word in ("试卷", "讲评", "错题")):
            return "试卷讲评"
        if any(word in text for word in ("词语", "字词", "组词", "造句")):
            return "字词积累"
        return "阅读"
    if any(word in text for word in ("诗", "词", "曲", "歌", "行", "吟", "赋", "令", "谣", "颂")):
        return "古诗词"
    if any(word in text for word in ("文言", "古文", "铭", "说", "表", "序", "传", "记")):
        return "文言文"
    if any(word in text for word in ("字词", "词语", "汉字", "拼音", "生字")):
        return "字词积累"
    if any(word in text for word in ("写作", "作文", "习作", "练笔")):
        return "写作课"
    if any(word in text for word in ("名著", "整本书")):
        return "名著阅读"
    if any(word in text for word in ("说明", "事物", "科普")):
        return "说明类现代文"
    if any(word in text for word in ("议论", "观点", "论证")):
        return "议论类现代文"
    if any(word in text for word in ("交际", "演讲", "口语")):
        return "口语交际"
    if any(word in text for word in ("综合性学习", "活动方案")):
        return "综合性学习"
    return "叙事类现代文"


def _detect_course_type(settings: Settings | None, subject: str, grade: str, topic: str, stage: str | None = None) -> str:
    """按学科 + 年级 + 学段 + 课题判定文章类型/小学课型；模型失败回退关键词启发式。"""
    current_stage = stage or _lesson_stage({}, grade)
    options_tuple = _course_type_options(current_stage)
    if settings is not None:
        try:
            options = "、".join(options_tuple)
            label = "小学课型" if _is_primary(current_stage) else "文章类型（文体）"
            prompt = (
                "学科：%s\n学段：%s\n年级：%s\n课题：%s\n"
                "请从下列%s中选择最贴近本课课题的一项：%s。\n"
                "只输出该类型名称本身，不要标点，不要解释。"
            ) % (subject, _stage_label(current_stage), grade, topic, label, options)
            text = _llm_text(settings, "你是学科教研助手，只判断课题所属的文章类型或小学课型。", prompt, 60)
            for item in options_tuple:
                if item in text:
                    return item
        except Exception:
            pass
    return _guess_course_type(subject, topic, current_stage)


def _preset_summary(state: dict, exclude: tuple[str, ...] = ()) -> str:
    """把教师已填的课前预设整理成提示词文本，空值和占位值不进入提示。"""
    lines = []
    for preset in state.get("presets") or []:
        key = str((preset or {}).get("key") or "")
        value = str((preset or {}).get("value") or "").strip()
        if key in exclude or not value or value in ("未填写", "待定课题"):
            continue
        if "本课对应的课标条目与出处" in value or value.startswith("本班学情：待教师补充"):
            continue
        lines.append("%s：%s" % ((preset or {}).get("label") or key, value))
    return "\n".join(lines) or "（未填写）"


def _question_material(db: Database | None, topic: str) -> str:
    """从本机知识库检索本课课文原文/摘录，供问题与初稿限定范围。"""
    if db is None:
        return ""
    try:
        from app.domain import knowledge
        hits = knowledge.search_local(db, topic, limit=5)
    except Exception:
        return ""
    parts = []
    for hit in hits or []:
        excerpt = str((hit or {}).get("excerpt") or "").strip()
        if excerpt:
            parts.append(excerpt[:600])
    return "\n".join(parts)[:3000]


def _question_generation_prompt(state: dict, section: dict, material: str) -> str:
    meta = state.get("meta") or {}
    answers = "；".join(
        str(question["answer"]["text"]) for question in section.get("questions") or [] if question.get("answer")
    ) or "（尚未回答）"
    material_text = material or ("（%s）" % NO_EXCERPT_NOTE)
    stage = meta.get("stage") or _lesson_stage(meta)
    default_type = "阅读" if _is_primary(stage) else "叙事类现代文"
    course_type = str(meta.get("course_type") or default_type)
    bottom_line = _course_type_bottom_line(stage, course_type)
    type_label = "小学课型" if _is_primary(stage) else "文章类型（文体）"
    stage_hint = STAGE_QUESTION_HINTS.get(stage, STAGE_QUESTION_HINTS["junior"])
    return (
        "学科：%s\n学段：%s\n年级：%s\n课题：《%s》\n教材版本：%s\n课型：%s\n%s：%s\n课时：%s 分钟\n"
        "学段要求：%s\n课前预设：\n%s\n当前环节：%s（第 %s 节）\n环节目的：%s\n"
        "教师已答内容：%s\n本课课文原文或摘录：\n%s\n"
        "课型专属底线：%s\n\n"
        "请只围绕本课《%s》与上述材料，按技能的问题设计与课型专属追问要求生成备课问题；问题数量由你根据本节内容的难度与教学重要性自行决定（简单环节可少问，关键或难点环节可多问），不要为凑数拆题，也不要把多个独立问题塞进一条。硬约束：\n"
        "1. 只允许围绕本课课题与课文；\n"
        "2. 不得出现其他课文的人物、情节、地点、诗句、专有名词；\n"
        "3. 禁止编造原文句子；\n"
        "4. 问题要短、可判断、落到学生课堂动作或取舍判断，不要出通用模板题。\n"
        "只输出 JSON 数组：[{\"text\":\"...\",\"options\":[\"...\",\"...\"]}]，options 2–3 个。"
    ) % (
        meta.get("subject") or "", _stage_label(stage), meta.get("grade") or "", meta.get("topic") or "", meta.get("textbook") or "",
        meta.get("lesson_type") or "新授", type_label, course_type, meta.get("duration_min") or 45, stage_hint, _preset_summary(state),
        section.get("name") or "", section.get("id"), section.get("purpose") or "按本环节常规目标提问",
        answers, material_text, bottom_line, meta.get("topic") or "",
    )


def _parse_question_specs(text: str) -> list[dict]:
    match = re.search(r"\[.*\]", str(text or ""), re.S)
    if not match:
        return []
    try:
        items = json.loads(match.group(0))
    except (ValueError, TypeError):
        return []
    if not isinstance(items, list):
        return []
    specs = []
    for item in items:
        if not isinstance(item, dict):
            continue
        question = _text(item.get("text"), 200)
        if not question:
            continue
        options = [str(value).strip()[:80] for value in (item.get("options") or []) if str(value).strip()][:3]
        if len(options) < 2:
            options += ["先说出依据再下判断", "圈出关键句再回答"][: 2 - len(options)]
        specs.append({"text": question, "options": options})
    return specs


def _llm_question_specs(settings: Settings | None, db: Database | None, state: dict, section: dict) -> list[dict]:
    if settings is None:
        return []
    try:
        material = _question_material(db, str((state.get("meta") or {}).get("topic") or ""))
        prompt = _question_generation_prompt(state, section, material)
        text = _llm_text(settings, QUESTION_PROMPT_SYSTEM, prompt, 1600)
        return _parse_question_specs(text)
    except Exception:
        return []


def _generate_section_questions(settings: Settings | None, db: Database | None, state: dict, section: dict) -> list[dict]:
    meta = state.get("meta") or {}
    layer = int(meta.get("layer") or 1)
    specs = _llm_question_specs(settings, db, state, section)
    if not specs:
        # 模型不可用时不回退固定题：直接提示教师连接不到模型。
        raise BadRequest(MODEL_UNAVAILABLE_MESSAGE, code="model_unavailable")
    return _questions_from_specs(int(section["id"]), specs, layer)


PRESET_DEFS = [
    ("topic", "课题"), ("grade", "年级班级"), ("duration", "课时长度"), ("layer", "指导层级"), ("course_type", "文章类型"),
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
        ("下课时，你希望学生能做到什么？请写一个可观察的动作。", "judgment", ["圈出两处动作，说出人物处境", "用「这里写出……」说完整一段话"]),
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
        ("出口题是什么？判据是什么？", "judgment", ["圈出第二处动作并说出人物处境", "用给定句式写完整解释"]),
    ],
    8: [
        ("主板书怎么排？和流程哪一段对应？", "judgment", ["人物的动作 → 我的感受 → 依据句", "按「找依据—说处境—说态度」三列"]),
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
    return "未填写", "待填"


DEFAULT_TEMPLATE_PATH = Path(__file__).resolve().parent / "assets" / "default-lesson-template.docx"


DEFAULT_PRESETS = {
    "textbook": "部编版", "unit": "", "lesson_no": "第 1 课时",
    "unit_element": "",
    "standard": "",
    "materials": "", "class_size": "",
    "student_profile": "本班学情：待教师补充",
    "last_experience": "",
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
        if value in ("未填写", "待定课题", "") and DEFAULT_PRESETS.get(key):
            value = DEFAULT_PRESETS[key]
        records.append({"key": key, "label": label, "value": value, "locked": key in ("topic", "grade", "duration", "layer", "course_type"), "source": "auto" if value not in ("未填写", "待定课题", "") else "pending"})
    return records



def _option_values(options: list, layer: int) -> list[str]:
    if int(layer or 1) == 4:
        return []
    if int(layer or 1) == 3:
        return [str(item) for item in options[:2]]
    return [str(item) for item in options[:3]]


def _questions_from_specs(sid: int, specs: list[dict], layer: int) -> list[dict]:
    out = []
    for index, spec in enumerate(specs):
        options = [str(item)[:80] for item in (spec.get("options") or []) if str(item).strip()]
        options = _option_values(options, layer)
        out.append({
            "id": "q%d_%d" % (sid, index + 1),
            "section_id": sid,
            "text": str(spec.get("text") or "")[:200],
            "kind": "judgment",
            "options": [{"id": chr(65 + i), "text": option, "recommended": i == 0} for i, option in enumerate(options)],
            "answer": None,
            "status": "asked" if index == 0 else "pending",
        })
    return out


def _question_list(sid: int, layer: int, mode: str = "standard", course_type: str = "叙事类现代文") -> list[dict]:
    """历史通用题（仅结构参考）。运行时模型不可用不再回退到这里，避免静默降级。"""
    bank = list(QUESTION_BANK.get(sid, []))
    if not bank:
        bank = [
            ("这个环节想让学生完成什么可观察的动作？", "judgment", ["圈画并说出依据", "独立写出完整答案"]),
            ("你希望看到什么证据，判断这个环节完成？", "judgment", ["能说出依据句", "能独立完成练习"]),
        ]
    if mode == "quick":
        bank = bank[:1]
    count = 1 if mode == "quick" else min({1: 3, 2: 2, 3: 1, 4: 1}.get(int(layer or 1), 2), 3)
    specs = [{"text": text, "options": _option_values(list(options), int(layer or 1))} for text, _, options in bank[:count]]
    return _questions_from_specs(sid, specs, int(layer or 1))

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


def create_lesson(db: Database, payload: dict, settings: Settings | None = None) -> dict:
    topic = _text(payload.get("topic"), 120) or "待定课题"
    subject = _text(payload.get("subject"), 30) or "语文"
    raw_grade = _text(payload.get("grade"), 30)
    class_name = _text(payload.get("class_name"))
    stage = _lesson_stage({"grade": raw_grade, "class_name": class_name})
    if raw_grade:
        grade = raw_grade
    elif _is_primary(stage):
        number = _primary_grade_number(class_name) or 3
        grade = "一二三四五六"[number - 1] + "年级"
    else:
        grade = "八年级"
    allowed_lesson_types = lesson_types_for_subject(subject)
    lesson_type = _text(payload.get("lesson_type"), 30)
    if lesson_type and lesson_type not in allowed_lesson_types:
        raise BadRequest(
            "「%s」不是%s可选的课型，可选：%s" % (lesson_type, subject, "、".join(allowed_lesson_types)),
            code="bad_lesson_type",
        )
    if not lesson_type:
        lesson_type = allowed_lesson_types[0]
    file_type = _text(payload.get("file_type"), 20) or "教案"
    if file_type not in FILE_TYPES:
        raise BadRequest("文件类型只能是「教案」或「幻灯片」", code="bad_file_type")
    # 文章类型（文体）由模型按学科 + 年级 + 课题判定，不作为教师必填参数。
    provided_course_type = _text(payload.get("course_type"), 40)
    course_type_auto = not bool(provided_course_type)
    course_type = provided_course_type or _detect_course_type(settings, subject, grade, topic, stage)
    stored = get_lesson_settings(db)
    layer = int(payload.get("layer") or stored.get("default_layer") or 2)
    if layer not in (1, 2, 3, 4):
        raise BadRequest("指导层级只能是 1–4", code="bad_layer")
    lesson_id = _new_id("lsn_")
    presets = {key: _text(payload.get(key)) for key, _ in PRESET_DEFS}
    presets.update({
        "topic": topic, "grade": grade, "class_name": _text(payload.get("class_name")),
        "duration_min": int(payload.get("duration_min") or stored.get("default_duration_min") or 45),
        "subject": subject, "course_type": course_type, "layer": layer,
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
            "duration_min": presets["duration_min"], "lesson_type": lesson_type, "file_type": file_type,
            "course_type": course_type, "course_type_auto": course_type_auto, "stage": stage, "lesson_skill": _lesson_skill_name(stage=stage), "mode": ("public" if (_text(payload.get("mode")) or stored.get("default_mode") or "normal") in ("public", "open") else "normal"),
            "courseware_pages": 8 if (_text(payload.get("mode")) or stored.get("default_mode") or "normal") in ("public", "open") else 5,
            "layer": layer, "textbook": _text(payload.get("textbook")) or stored.get("default_textbook") or "",
            "teaching_style_tags": stored.get("teaching_style_tags") or [],
            "template_id": effective_template_id, "use_default_template": use_default_template,
            "teacher_name": _text(payload.get("teacher_name")) or stored.get("teacher_name") or "",
            "school": _text(payload.get("school")) or stored.get("school") or "", "status": "collecting",
            "current_section": 3, "flow_ids": list(FLOW_IDS), "flow_total": FLOW_TOTAL,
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
    _ensure_section_questions(state, start_section, settings, db)
    _normalize_state(state)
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


def _is_teacher_section(state: dict, sid: object) -> bool:
    try:
        value = int(sid)
    except (TypeError, ValueError):
        return False
    if value in LOOP_IDS:
        return True
    for section in state.get("sections") or []:
        try:
            if int(section.get("id")) == value:
                return bool(section.get("custom"))
        except (TypeError, ValueError):
            continue
    return False


def _normalize_state(state: dict) -> dict:
    """收口 7 节流程：前两节固定 auto，current_section 永不落在 1/2。"""
    meta = state.setdefault("meta", {})
    meta["flow_ids"] = list(FLOW_IDS)
    meta["flow_total"] = FLOW_TOTAL
    for section in state.get("sections") or []:
        try:
            sid = int(section.get("id"))
        except (TypeError, ValueError):
            continue
        if sid in AUTO_SECTION_IDS:
            section["status"] = "auto"
    try:
        current = int(meta.get("current_section"))
    except (TypeError, ValueError):
        current = FLOW_IDS[0]
    if not _is_teacher_section(state, current):
        current = FLOW_IDS[0]
    meta["current_section"] = current
    return state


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
    # 生成锁自愈：生成中途崩溃时锁会留在库里，超过 10 分钟视为过期并解锁
    if state.get("generating"):
        stamp = str(state.get("generating_at") or "")
        age = 0.0
        try:
            age = (now() - parse_iso(stamp)).total_seconds()
        except Exception:
            age = 0.0
        if age > 600:
            state["generating"] = False
            state.pop("generating_at", None)
    for message in state.get("chat") or []:
        if message.get("type") == "question":
            cleaned = _clean_question_text(message.get("text"))
            if cleaned != message.get("text"):
                message["text"] = cleaned
    return _normalize_state(state)


def _guard_not_generating(state: dict) -> None:
    """生成期间拒绝其它写操作：避免教师在生成中改内容把半成品搅乱。"""
    if state.get("generating"):
        raise Conflict("正在生成中，请等生成结束后再操作", code="generation_in_progress")


def _persist(db: Database, state: dict, expected_revision: int | None = None) -> dict:
    current = int(db.scalar("SELECT revision FROM lesson_cocreate WHERE id = ?", (state["id"],)) or 0)
    if not current:
        raise NotFound("备课记录不存在", code="not_found")

    if expected_revision is not None and int(expected_revision) != current:
        raise Conflict("这条备课已在别处更新，请刷新后再试", code="revision_conflict")
    state["meta"]["status"] = state["status"]
    updated = db.execute(        "UPDATE lesson_cocreate SET status = ?, revision = ?, payload = ?, updated_at = ? WHERE id = ? AND revision = ?",
        (state["status"], state["revision"], json.dumps(state, ensure_ascii=False), now_iso(), state["id"], current),
    )
    if not updated:
        raise Conflict("这条备课已在别处更新，请刷新后再试", code="revision_conflict")
    return state


def update_preset(db: Database, lesson_id: str, key: str, value: str, expected_revision: int | None = None) -> dict:
    state = load_lesson(db, lesson_id)
    _guard_not_generating(state)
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
    """历史兜底题（仅结构参考）。运行时模型不可用不再回退到这里。"""
    return [
        {"id": "q%d_1" % sid, "section_id": sid, "text": "这个环节想让学生完成什么可观察的动作？", "kind": "judgment", "options": [], "answer": None, "status": "asked"},
        {"id": "q%d_2" % sid, "section_id": sid, "text": "你希望看到什么证据，判断这个环节完成？", "kind": "judgment", "options": [], "answer": None, "status": "pending"},
    ]


def _custom_question_specs(settings: Settings | None, state: dict, name: str, purpose: str, db: Database | None = None) -> list[dict]:
    section = {"id": 100, "name": name, "purpose": purpose or "补充本课教学环节"}
    return _llm_question_specs(settings, db, state, section)


def _loop_section_ids(state: dict) -> list[int]:
    return [int(section["id"]) for section in state.get("sections") or [] if int(section["id"]) in LOOP_IDS or section.get("custom")]


def _ensure_section_questions(state: dict, sid: int, settings: Settings | None = None, db: Database | None = None) -> None:
    sid = int(sid)
    if sid in AUTO_SECTION_IDS:
        # 1/2 只由 create 内部自动生成，不向教师提问。
        return
    section = _section_by_id(state, sid)
    if not section["questions"]:
        if section.get("custom"):
            specs = _custom_question_specs(settings, state, str(section.get("name") or ""), str(section.get("purpose") or ""), db)
            if not specs:
                raise BadRequest(MODEL_UNAVAILABLE_MESSAGE, code="model_unavailable")
            section["questions"] = _questions_from_specs(sid, specs, int(state["meta"].get("layer") or 1))
        else:
            section["questions"] = _generate_section_questions(settings, db, state, section)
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
    _guard_not_generating(state)
    title = _text(name, 40)
    if not title:
        raise BadRequest("请填写环节名称", code="custom_name_required")
    purpose_text = _text(purpose, 500)
    existing = [int(section["id"]) for section in state.get("sections") or [] if int(section["id"]) >= 100]
    sid = max(existing + [100]) + 1
    specs = _custom_question_specs(settings, state, title, purpose_text, db)
    if not specs:
        raise BadRequest(MODEL_UNAVAILABLE_MESSAGE, code="model_unavailable")
    questions = _questions_from_specs(sid, specs, int(state["meta"].get("layer") or 1))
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


def answer_question(db: Database, lesson_id: str, question_id: str, answer: str, expected_revision: int | None = None, section_id: int | None = None) -> dict:
    text = _text(answer, 2000)
    if not text:
        raise BadRequest("回答不能为空", code="empty_answer")
    if section_id is not None and int(section_id) in AUTO_SECTION_IDS:
        raise BadRequest("前两节由系统自动完成，不接受教师回答", code="section_auto")
    state = load_lesson(db, lesson_id)
    _guard_not_generating(state)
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
        matched = re.fullmatch(r"q(\d+)_\d+", str(question_id or ""))
        if matched and int(matched.group(1)) in AUTO_SECTION_IDS:
            raise BadRequest("前两节由系统自动完成，不接受教师回答", code="section_auto")
        raise NotFound("问题不存在", code="question_not_found")
    if int(section["id"]) in AUTO_SECTION_IDS:
        raise BadRequest("前两节由系统自动完成，不接受教师回答", code="section_auto")
    question["answer"] = {"id": _new_id("ans_"), "type": "text", "text": text, "at": now_iso()}
    question["status"] = "answered"
    section["status"] = "drafting"
    _append_chat(state, "teacher", "answer", text, [{"type": "question", "id": question_id}])
    _append_event(state, "answered", {"section_id": section["id"], "question_id": question_id})
    return _persist(db, state, expected_revision)


def _answer_text(section: dict) -> str:
    return "\n".join(q["answer"]["text"] for q in section.get("questions", []) if q.get("answer"))


def _segment_numeral(index: int) -> str:
    """环节序号：教案表格第一列用中文序号。"""
    if 0 <= index < len(_SEGMENT_NUMERALS):
        return _SEGMENT_NUMERALS[index]
    return str(index + 1)


def _segment_label(index: int, name: str, minutes: int) -> str:
    """环节标签：序号 + 环节名 + 时间估计，教案表格与正文共用同一套写法。"""
    return "%s、%s（预计用时：%d 分钟）" % (_segment_numeral(index), name or "环节", minutes)


def _segment_name(text: str) -> str:
    """从一段文字里取环节名：取第一个冒号或括号之前的部分，并去掉序号。「一、导入」→「导入」。"""
    head = re.split(r"[：:（(]", str(text or "").strip(), maxsplit=1)[0].strip()
    head = re.sub(r"\s*\d+\s*分钟\s*$", "", head).strip()
    head = re.sub(r"^(?:[一二三四五六七八九十百]+|\d+)\s*[、.．]\s*", "", head).strip()
    head = re.sub(r"^第\s*(?:[一二三四五六七八九十百]+|\d+)\s*(?:环节|步)?\s*", "", head).strip()
    return head[:12]


def _segment_activity(text: str, name: str) -> str:
    """取这一环节做的事：去掉环节名与时间估计的前缀，它们写在环节标签列里。"""
    body = str(text or "").strip()
    if not name:
        return body
    prefix = re.match(r"^%s\s*(?:[（(]\s*\d+\s*分钟\s*[）)]|\d+\s*分钟)?\s*[：:]\s*" % re.escape(name), body)
    if prefix:
        return body[prefix.end():].strip()
    return body


_EVAL_MARKER_RE = re.compile(r"(?:^|[；;。\s])\s*评价(?:关注点|方式)?\s*(?:[:：]|为|是)\s*")


def _split_activity_evaluation(text: str) -> tuple[str, str]:
    """把旧式教案环节文字里的「评价方式为…」「评价：…」拆成活动与评价关注点。

    只取评价那一句，后面的「时间紧/秒会/全班卡住」等预案仍留在活动里，不能误吞。
    """
    raw = str(text or "").strip()
    match = _EVAL_MARKER_RE.search(raw)
    if not match:
        return raw, ""
    tail = raw[match.end():]
    sep = re.search(r"[；;。]", tail)
    if sep:
        evaluation = tail[:sep.start()].strip(" ，,。；;")
        rest = tail[sep.end():].strip(" ，,。；;")
    else:
        evaluation = tail.strip(" ，,。；;")
        rest = ""
    activity = raw[:match.start()].strip(" ；;，,")
    if rest:
        activity = (activity + "；" + rest).strip("；;，, ") if activity else rest
    return activity, evaluation


def _short_eval_focus(text: str, limit: int = 0) -> str:
    """清理评价关注点文字；只有调用方显式传入 limit 时才做版面压缩（默认不截断内容）。"""
    value = str(text or "").strip()
    value = re.sub(r"^(?:评价关注点|评价方式|评价)\s*(?:为|是)?\s*[:：]?\s*", "", value)
    value = re.sub(r"\s+", " ", value).strip(" ；;，,。")
    if not value or limit <= 0 or len(value) <= limit:
        return value
    first_end = value.find("。")
    if 0 < first_end <= limit:
        return value[:first_end + 1]
    depth = 0
    best = -1
    for index, char in enumerate(value):
        if char in "“「《（(【":
            depth += 1
        elif char in "”」》）)】":
            depth = max(0, depth - 1)
        elif depth == 0 and index < limit and char in "；;，,、。":
            if index >= max(8, limit // 3):
                best = index
    if best >= 0:
        return value[:best].strip(" ；;，,。")
    for word in ("以及", "并且", "同时", "并", "且"):
        pos = value.find(word)
        if 8 <= pos <= limit:
            return value[:pos].strip(" ；;，,。")
    return value[:limit].strip(" ；;，,。")


def _exit_focus(text: str, limit: int = 34) -> str:
    """评价设计第一段（出口题）压成短句，并入最后一行评价关注点时用。"""
    value = str(text or "").strip()
    value = re.sub(r"\s+", " ", value)
    value = re.sub(r"^\s*(?:\d+\s*[.、．]\s*)?(?:当堂)?(?:出口题|检测题|评价任务|当堂检测|终结性评价)\s*[:：]?\s*", "", value)
    for sep in ("。", "；", "，", ";", ","):
        pos = value.find(sep)
        if 6 <= pos <= limit:
            value = value[:pos]
            break
    else:
        value = value[:limit]
    return value.strip(" ；;，,。")


def _segment_minutes(text: str) -> int:
    """从一段文字里取时间估计：第一个「N 分钟」。"""
    match = re.search(r"(\d+)\s*分钟", str(text or ""))
    return int(match.group(1)) if match else 0


def _fit_segment_minutes(segments: list[dict], total: int) -> list[dict]:
    """补齐环节时长：没有时长的环节按剩下的分钟分摊。

    教师和模型已经写好的时长不改写；合计对不上课时由体检 C7 提示教师去调。
    """
    if not segments:
        return segments
    known = [item for item in segments if item["duration_min"] > 0]
    unknown = [item for item in segments if item["duration_min"] <= 0]
    rest = max(0, total - sum(item["duration_min"] for item in known))
    if unknown:
        share = max(1, rest // len(unknown))
        for item in unknown:
            item["duration_min"] = share
    for item in segments:
        item["duration_min"] = max(1, int(item["duration_min"]))
    return segments


def _default_process_segments(state: dict) -> list[dict]:
    """教学过程的默认环节表：时长按课时长度缩放，合计等于课时。"""
    total = int(state["meta"].get("duration_min") or 45)
    base = sum(minutes for _, minutes in DEFAULT_PROCESS_SEGMENTS)
    segments = []
    for name, minutes in DEFAULT_PROCESS_SEGMENTS:
        segments.append({"name": name, "duration_min": max(1, int(round(minutes * total / float(base))))})
    gap = total - sum(item["duration_min"] for item in segments)
    if gap:
        segments[-1]["duration_min"] = max(1, segments[-1]["duration_min"] + gap)
    return segments


def _process_segments(state: dict) -> list[dict]:
    """教学过程环节表：每个环节都要带时间估计（分钟），合计等于课时长度。

    环节优先取初稿段落自带的 name / duration_min；没有就按课时分摊，
    保证教案里每个环节都有非空的时间估计。
    """
    total = int(state["meta"].get("duration_min") or 45)
    segments: list[dict] = []
    for block in ((_section_by_id(state, 6).get("draft") or {}).get("blocks") or []):
        if block.get("note"):
            continue
        text = str(block.get("text") or "").strip()
        name = str(block.get("name") or "").strip() or _segment_name(text)
        stored_activity = str(block.get("activity") or "").strip()
        stored_evaluation = str(block.get("evaluation") or "").strip()
        if stored_activity:
            activity, inline_evaluation = _split_activity_evaluation(stored_activity)
            evaluation = stored_evaluation or inline_evaluation
        else:
            activity, evaluation = _split_activity_evaluation(_segment_activity(text, name))
            evaluation = stored_evaluation or evaluation
        segments.append({
            "name": name,
            "duration_min": int(block.get("duration_min") or 0) or _segment_minutes(text),
            "texts": [activity] if activity else [],
            "evaluation": evaluation,
            "section_id": None,
        })
    for section in state.get("sections") or []:
        if not section.get("custom"):
            continue
        raw_texts = [text for text in _section_content(state, int(section["id"])) if str(text or "").strip()]
        if not raw_texts:
            continue
        texts = []
        evaluations = []
        for raw_text in raw_texts:
            activity_text, evaluation_text = _split_activity_evaluation(raw_text)
            if activity_text:
                texts.append(activity_text)
            if evaluation_text:
                evaluations.append(evaluation_text)
        if not texts:
            continue
        segments.append({
            "name": str(section.get("name") or "自定义环节"),
            "duration_min": 0,
            "texts": texts,
            "evaluation": "；".join(evaluations),
            "section_id": int(section["id"]),
        })
    if not segments:
        return []
    # 取舍说明属于备课过程，交付的教案只写教学本身，不带过程痕迹。
    return _fit_segment_minutes(segments, total)


def _process_segment_lines(state: dict) -> list[str]:
    """教学过程正文的写法：每个环节一行，带时间估计。"""
    lines = []
    for index, segment in enumerate(_process_segments(state)):
        body = "；".join(segment["texts"]) or "（待补）"
        lines.append("%s：%s" % (_segment_label(index, segment["name"], segment["duration_min"]), body))
    return lines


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
        return ([{"id": "b2_1", "text": "课标依据：本课对应的课标条目与出处。"}], [])
    if sid == 3:
        return ([{"id": "b3_1", "text": "教材位置与前后联系：%s" % (text or "本课在单元中的位置"), "evidence_ids": refs}, {"id": "b3_2", "text": "学情判断：%s" % (text or "学生可能卡住的一步"), "evidence_ids": refs}], evidence)
    if sid == 4:
        target = text or "写出这节课学生要完成的可观察动作"
        return ([{"id": "b4_1", "text": "目标：%s" % target, "evidence_ids": refs}, {"id": "b4_2", "text": "判断标准：至少八成学生能完成上述动作，并用一句话说明依据。", "evidence_ids": refs}], evidence)
    if sid == 5:
        return ([{"id": "b5_1", "text": "重点：%s" % (text or "本课核心知识点"), "evidence_ids": refs}, {"id": "b5_2", "text": "难点突破：把难点落到一个学生动作，教师只追问依据。", "evidence_ids": refs}], evidence)
    if sid == 6:
        blocks = []
        for index, segment in enumerate(_default_process_segments(state)):
            blocks.append({
                "id": "b6_%d" % (index + 1),
                "text": "%s（%d 分钟）：%s" % (segment["name"], segment["duration_min"], DEFAULT_PROCESS_ACTIVITIES.get(segment["name"], "（待补）")),
                "name": segment["name"],
                "duration_min": segment["duration_min"],
                "evidence_ids": refs,
            })
        blocks.append({
            "id": "b6_%d" % (len(blocks) + 1),
            "text": "教师取舍：%s；教师开口合计 8 分钟。" % (text or "这节课不教的内容"),
            "note": True,
            "evidence_ids": refs,
        })
        return (blocks, evidence)
    if sid == 7:
        return ([{"id": "b7_1", "text": "出口题：%s" % (text or "本课出口题与判断标准"), "evidence_ids": refs}, {"id": "b7_2", "text": "判据：至少八成学生能独立完成，答案含依据句。", "evidence_ids": refs}], evidence)
    if sid == 8:
        return ([{"id": "b8_1", "text": "主板书：%s" % (text or "本课板书结构"), "evidence_ids": refs}], evidence)
    if sid == 9:
        return ([{"id": "b9_1", "text": "作业分层：%s" % (text or "基础、提升与拓展"), "evidence_ids": refs}], evidence)
    if sid == 10:
        return ([{"id": "b10_1", "text": text or "课后三行反思：哪段真动脑、哪段讲多了、明天先改哪。", "evidence_ids": refs}], evidence)
    return ([{"id": "b11_1", "text": "参考来源：教师回答、学情数据、知识库与常规教法。"}], [])


def _extract_llm_text(payload: dict) -> str:
    return "".join(str(block.get("text") or "") for block in payload.get("content") or [] if isinstance(block, dict)).strip()


def _llm_request(settings: Settings, payload: dict, timeout: int) -> dict:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        settings.center_url.rstrip("/") + "/api/llm/v1/messages",
        data=body, method="POST",
        headers={"Content-Type": "application/json", "x-api-key": settings.token or "", "anthropic-version": "2023-06-01", "x-edu-data-class": "private"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read() or b"{}")


def _http_error_message(exc: urllib.error.HTTPError) -> RuntimeError:
    detail = ""
    try:
        detail = exc.read().decode("utf-8", "replace")[:200]
    except Exception:
        detail = ""
    return RuntimeError("模型请求失败（HTTP %s）%s" % (exc.code, ("：" + detail) if detail else ""))


def _llm_text(settings: Settings, system: str, prompt: str, max_tokens: int = 1600) -> str:
    if not settings.center_url or not settings.token:
        raise RuntimeError("模型网关未配置")
    base_payload = {"max_tokens": max_tokens, "stream": False, "system": system, "messages": [{"role": "user", "content": prompt}]}
    timeout = 240 if int(max_tokens or 0) >= 3000 else 120
    # 推理模型（如 deepseek-flash）在 Anthropic 兼容端点默认开启思考，思考块会吃掉 max_tokens，
    # 轻则正文为空、重则正文被截断；这里默认关闭思考，不识别该字段的网关自动退回原请求重试。
    payload = dict(base_payload)
    payload["thinking"] = {"type": "disabled"}
    try:
        response_payload = _llm_request(settings, payload, timeout)
    except urllib.error.HTTPError as exc:
        if exc.code not in (400, 422):
            raise _http_error_message(exc) from None
        try:
            response_payload = _llm_request(settings, base_payload, timeout)
        except urllib.error.HTTPError as retry_exc:
            raise _http_error_message(retry_exc) from None
    text = _extract_llm_text(response_payload)
    if not text:
        raise RuntimeError("模型没有返回内容")
    return text


def _lesson_skill_dir(name: str) -> Path | None:
    """定位产品技能目录：优先 EDU_SKILLS_DIR，其次从仓库/演示包向上找。"""
    candidates: list[Path] = []
    env = os.environ.get("EDU_SKILLS_DIR")
    if env:
        candidates.append(Path(env) / name)
    here = Path(__file__).resolve()
    for parent in list(here.parents)[:6]:
        candidates.append(parent / "packages" / "composition" / "skills" / name)
    for path in candidates:
        if (path / "SKILL.md").is_file():
            return path
    return None


LESSON_SKILL_REFERENCES = (
    "references/workflow.md",
    "references/formal-lesson-plan.md",
    "references/templates.md",
    "references/qa-script.md",
    "references/layered-guidance.md",
    "references/yuwen-lesson-types.md",
    "references/question-bank.md",
    "references/word-output-spec.md",
    "references/pattern-interface.md",
    "references/knowledge-base.md",
    "references/style-profile.md",
    "references/sample-kongyiji.md",
    "references/primary-grades.md",
    "references/sample-primary.md",
    "references/subject-adapters.md",
)


def _lesson_skill_reference_files(skill: str = "lesson-plan-coach") -> tuple[str, ...]:
    """返回指定教案技能的全部参考文件：优先表里实际存在的在前，其余 .md 按文件名补上。"""
    root = _lesson_skill_dir(skill)
    if root is None:
        return ()
    names = [rel for rel in LESSON_SKILL_REFERENCES if (root / rel).is_file()]
    for path in sorted((root / "references").glob("*.md")):
        rel = "references/" + path.name
        if rel not in names:
            names.append(rel)
    return tuple(names)


def _skill_text(name: str, files: tuple[str, ...] = ()) -> str:
    """读技能正文与指定参考文件，去掉 frontmatter；完整返回，不做字数截断。"""
    root = _lesson_skill_dir(name)
    if root is None:
        return ""
    try:
        body = (root / "SKILL.md").read_text(encoding="utf-8")
    except OSError:
        return ""
    if body.startswith("---"):
        end = body.find("\n---", 3)
        if end > 0:
            body = body[end + 4:]
    parts: list[str] = [body.strip()]
    for rel in files:
        path = root / rel
        if not path.is_file():
            continue
        try:
            parts.append("## " + rel + "\n" + path.read_text(encoding="utf-8").strip())
        except OSError:
            continue
    return "\n\n".join(part for part in parts if part)


def _lesson_skill_disabled() -> bool:
    """回滚开关：EDU_LESSON_SKILL=legacy 时退回内置通用提示词。"""
    return os.environ.get("EDU_LESSON_SKILL", "").strip().lower() in ("legacy", "off", "0")


def _lesson_draft_system(state: dict | None = None) -> str:
    """教案初稿的系统提示：按学段自动选择小学/初中教案技能，完整加载正文与全部 references。"""
    if _lesson_skill_disabled():
        return ""
    meta = (state or {}).get("meta") or {}
    skill = _lesson_skill_name(meta)
    if skill != "lesson-plan-coach" and _lesson_skill_dir(skill) is None:
        skill = "lesson-plan-coach"
    return _skill_text(skill, _lesson_skill_reference_files(skill))


COURSEWARE_PRESETS = ("candy", "chalk", "nature", "paper", "picturebook", "craft", "editorial", "studio", "noir", "bloom")
COURSEWARE_LAYOUTS = ("c", "lr", "host", "rhost", "tb", "bt", "rows2", "cards3", "cards4", "quad")
COURSEWARE_KIND_MIN_PAGES = {"lesson": 8, "exercise": 5, "review": 5, "micro": 3, "card": 1}
COURSEWARE_KIND_MAX_PAGES = {"lesson": 26, "exercise": 24, "review": 22, "micro": 12, "card": 4}
COURSEWARE_KIND_TOTAL_RANGES = {"lesson": (25, 50), "exercise": (15, 50), "review": (15, 45), "micro": (3, 20), "card": (1, 15)}
COURSEWARE_REFERENCE_PRIORITY = (
    "references/layouts-and-props.md",
    "references/teaching-patterns.md",
    "references/interactions.md",
    "references/design-language.md",
    "references/design-systems.md",
    "references/qa-checklist.md",
    "references/html-architecture.md",
    "references/questioning.md",
    "references/export-pptx.md",
)


def _courseware_reference_files() -> tuple[str, ...]:
    """返回 primary-html-courseware 的全部参考文件：优先表在前，其余 .md 按文件名补上。"""
    names = list(COURSEWARE_REFERENCE_PRIORITY)
    root = _lesson_skill_dir("primary-html-courseware")
    if root is not None:
        for path in sorted((root / "references").glob("*.md")):
            rel = "references/" + path.name
            if rel not in names:
                names.append(rel)
    return tuple(names)


def _courseware_system() -> str:
    """课件系统提示：完整加载 primary-html-courseware 的正文、全部 references 与范例节选。"""
    if os.environ.get("EDU_COURSEWARE_SKILL", "").strip().lower() in ("legacy", "off", "0"):
        return COURSEWARE_SYSTEM
    skill = _skill_text("primary-html-courseware", _courseware_reference_files())
    if not skill:
        return COURSEWARE_SYSTEM
    sample = ""
    root = _lesson_skill_dir("primary-html-courseware")
    if root is not None:
        path = root / "assets" / "samples" / "分数-片段.html"
        if path.is_file():
            try:
                sample = "\n\n## 范例节选（assets/samples/分数-片段.html，只学结构与写法）\n" + path.read_text(encoding="utf-8")[:5000]
            except OSError:
                sample = ""
    return COURSEWARE_SYSTEM + "\n\n【技能规范：以下步骤、版式、道具与硬性约束必须逐条遵守】\n" + skill + sample


def _slides_valid(slides: str, kind: str = "lesson") -> tuple[bool, str]:
    """课件片段的准入校验：页数区间、页属性、版式白名单、禁止脚本。"""
    lower = COURSEWARE_KIND_MIN_PAGES.get(kind, 8)
    upper = COURSEWARE_KIND_MAX_PAGES.get(kind, 26)
    pages = len(re.findall(r"<section\b", slides))
    if pages < lower:
        return False, "页数不足（%d 页，%s至少 %d 页）" % (pages, kind, lower)
    if pages > upper:
        return False, "页数过多（%d 页，%s最多 %d 页）" % (pages, kind, upper)
    if "<script" in slides.lower():
        return False, "页面里不允许出现 <script>"
    if "onclick" in slides.lower():
        return False, "页面里不允许出现 onclick"
    sections = re.findall(r"<section\b.*?</section>", slides, re.S)
    if len(sections) != pages:
        return False, "有页面缺少 </section> 闭合"
    for index, section in enumerate(sections):
        head = section[:section.find(">") + 1]
        for attr in ("data-title", "data-duration", "data-layout", "data-notes"):
            if attr + '="' not in head:
                return False, "第 %d 页缺少 %s" % (index + 1, attr)
        match = re.search(r'data-layout="([^"]+)"', head)
        if not match or match.group(1) not in COURSEWARE_LAYOUTS:
            return False, "第 %d 页出现了未定义的版式：%s" % (index + 1, match.group(1) if match else "")
    return True, ""


def _courseware_precheck_issues(fragment: str, kind: str = "lesson", stage: str = "mid") -> str:
    """把构建脚本会拒绝的常见问题一次性合并反馈，避免模型每次只改一处来回震荡。"""
    sections = re.findall(r"<section\b.*?</section>", fragment or "", re.S)
    if not sections:
        return ""
    title_limit, body_limit = {"low": (12, 34), "mid": (14, 60), "high": (16, 80)}.get(stage, (14, 60))
    issues: list[str] = []
    layouts: list[str] = []
    for index, sec in enumerate(sections):
        head = sec[:sec.find(">") + 1]
        number = index + 1
        title_match = re.search(r'data-title="([^"]*)"', head)
        layout_match = re.search(r'data-layout="([^"]*)"', head)
        notes_match = re.search(r'data-notes="([^"]*)"', head)
        title = title_match.group(1) if title_match else ""
        layout = layout_match.group(1) if layout_match else ""
        notes = notes_match.group(1) if notes_match else ""
        layouts.append(layout)
        if len(title) > title_limit:
            issues.append("第 %d 页标题 %d 字超过%s学段上限 %d 字" % (number, len(title), stage, title_limit))
        if len(notes.strip()) < 30:
            issues.append("第 %d 页 data-notes 太短（%d 字，至少 30 字）" % (number, len(notes.strip())))
        body_match = re.search(r'<div\b[^>]*\bclass="([^"]*\bbd\b[^"]*)"', sec)
        if not body_match:
            issues.append("第 %d 页缺少 <div class=\"bd 版式\">" % number)
        else:
            classes = [item for item in body_match.group(1).split() if item != "bd"]
            if classes != [layout]:
                issues.append("第 %d 页 data-layout=\"%s\" 与 .bd 版式类（%s）不一致，版式类只能有一个" % (number, layout, " ".join(classes) or "无"))
        body_only = re.sub(r"(?is)<header\b.*?</header\s*>", "", sec)
        body_only = re.sub(r"(?is)<footer\b.*?</footer\s*>", "", body_only)
        body_only = re.sub(r"(?is)<button\b.*?</button\s*>", "", body_only)
        body_only = re.sub(r'(?is)<(\w+)\b[^>]*\bhidden\b[^>]*>.*?</\1\s*>', "", body_only)
        plain = re.sub(r"\s+", "", re.sub(r"<[^>]+>", "", body_only))
        if len(plain) > body_limit:
            issues.append("第 %d 页正文 %d 字超过%s学段上限 %d 字" % (number, len(plain), stage, body_limit))
    required_layouts = {"lesson": 4, "exercise": 3, "review": 3, "micro": 2, "card": 1}.get(kind, 4)
    if len(set(layouts)) < required_layouts:
        issues.append("全篇只用了 %d 种版式，至少需要 %d 种" % (len(set(layouts)), required_layouts))
    for index in range(1, len(layouts)):
        if layouts[index] == layouts[index - 1]:
            issues.append("第 %d、%d 页版式相同（%s），相邻两页不得同版式" % (index, index + 1, layouts[index]))
    if kind in ("lesson", "exercise", "review") and layouts and layouts[0] != "c":
        issues.append("第 1 页必须是封面版式 c")

    demo_every = {"lesson": 6, "exercise": 8, "review": 8, "micro": 4}.get(kind, 0)
    if demo_every:
        timeline_key = len(re.findall(r'data-timeline\s*=\s*["\']\d+["\']', fragment))
        demos = len(re.findall(r'data-(?:timeline|steps)\s*=\s*["\']\d+["\']', fragment))
        min_demos = max(1, round(len(sections) / float(demo_every)))
        if kind in ("lesson", "exercise", "review") and timeline_key < 1:
            issues.append("至少 1 页要在 .bd 上写 data-timeline=\"步数\"（键盘逐步演示）")
        if demos < min_demos:
            issues.append("过程演示不足（data-timeline/data-steps 共 %d 处，%d 页至少 %d 处）" % (demos, len(sections), min_demos))
    return "；".join(dict.fromkeys(issues))


def _json_pairs(text: str) -> dict:
    """从可能被截断的 JSON 文本里捞出已经完整的 "键": "值" 对（模型输出超长时仍能救回前面的小节）。"""
    pairs: dict = {}
    for match in re.finditer(r'"(\d+)"\s*:\s*"((?:[^"\\]|\\.)*)"', text):
        key = match.group(1)
        try:
            value = json.loads('"' + match.group(2) + '"')
        except ValueError:
            continue
        if str(value).strip():
            pairs[key] = str(value).strip()
    return pairs


def _fill_chunk(settings: Settings, prefix: str, listing: str, system: str = "") -> dict:
    """一个批次一次模型调用；JSON 不完整时先按完整键值救回，仍为空则要求更简短重试一次。"""
    for attempt in range(2):
        ask = listing if attempt == 0 else (listing + chr(10) + "上一版输出被截断：请保留每个模块的要求与要素，删去重复表述、用完整句子压缩重写，不得漏掉评价、作业或目标要素。")
        try:
            raw = _llm_text(settings, system or "你是备课共创助手。只输出 JSON 对象，不要代码围栏与解释。", prefix + chr(10) + ask, 3500)
        except Exception:
            continue
        text = str(raw or "").strip()
        if text.startswith("```"):
            text = re.sub(r"^```[a-zA-Z]*\n|```$", "", text).strip()
        head, tail = text.find("{"), text.rfind("}")
        data: dict = {}
        if head >= 0 and tail > head:
            try:
                parsed = json.loads(text[head:tail + 1])
            except (ValueError, TypeError):
                parsed = None
            if isinstance(parsed, dict):
                data = {str(k): v.strip() for k, v in parsed.items() if isinstance(v, str) and v.strip()}
        if not data:
            data = _json_pairs(text)
        if data:
            return data
    return {}


def _fill_missing_drafts(settings: Settings, state: dict, db: Database | None = None) -> int:
    """未写或跳过环节的兜底：按技能规范分批补齐可直接进入教案的正文（不编造课标与原文）。

    只补 3–9 节与自定义环节；基本信息、课标依据、教学反思、参考来源由程序/教师输入生成，不交给模型补写。
    """
    if _lesson_skill_disabled():
        return 0
    sections = [
        section for section in (state.get("sections") or [])
        if (int(section.get("id") or 0) in FLOW_IDS or section.get("custom")) and section.get("kind") != "teacher"
    ]
    def has_draft(section: dict) -> bool:
        draft = section.get("draft") or {}
        if str(draft.get("text") or "").strip():
            return True
        return any(str(block.get("text") or "").strip() for block in draft.get("blocks") or [])
    missing = [s for s in sections if not has_draft(s)]
    if not missing:
        return 0
    meta = state.get("meta") or {}
    topic = str(meta.get("topic") or "")
    material = _question_material(db, topic) or ("（%s）" % NO_EXCERPT_NOTE)
    prefix = ("课题：《%s》；学段学科：%s %s；课型：%s；课时：%s 分钟。\n"
              "课前预设：\n%s\n本课课文原文或摘录：\n%s\n"
              "下面这些小节教师没有逐条回答或已跳过，请按技能规范为每一节写足模块要素的直接可用正文（教学过程按环节逐行写）："
              "教学目标分条编号并标注素养维度；教学过程写清师生活动、分层任务或典型错误追问，并给出简洁评价关注点；评价设计写形成性对照与当堂检测/出口题及参考答案；"
              "只能使用教师回答、课前预设与课文材料，不得为凑篇幅编造课文原文、课标条目、数据或新增教师未定的教学环节；每节写成完整句子，不要写到一半停下；"
              "不编造课标条文与课文原句，没有原文依据时用不依赖具体原句的表述（例如「结合课文相关语句」）；"
              "正文不要 Markdown、不要符号或表情，不要写「待核对」「待补」等过程提示或对教师说的话。"
              "只返回 JSON 对象，键为小节编号字符串，值为该节正文，不要解释。") % (
                  topic, meta.get("grade"), meta.get("subject"),
                  meta.get("lesson_type") or "新授", meta.get("duration_min") or 45,
                  _preset_summary(state), material)
    system = "你是备课共创助手。只输出 JSON 对象，不要代码围栏与解释。\n\n" + _lesson_draft_system(state)
    filled = 0
    for start in range(0, len(missing), 4):
        chunk = missing[start:start + 4]
        listing = chr(10).join("%s. %s" % (s.get("id"), s.get("name")) for s in chunk)
        data = _fill_chunk(settings, prefix, listing, system)
        for section in chunk:
            value = data.get(str(section.get("id")))
            if not isinstance(value, str) or not value.strip():
                continue
            value = _repair_cut_text(_clean_formal_text(value))
            if not value:
                continue
            draft = section.get("draft") or {}
            draft["blocks"] = [{"id": "b%d_fb" % int(section["id"]), "text": value.strip(), "evidence_ids": ["preset"]}]
            draft["text"] = value.strip()
            draft["generated_at"] = now_iso()
            draft["source"] = "fallback"
            section["draft"] = draft
            filled += 1
    return filled


def _split_process_text(text: str) -> list[str]:
    """把教学过程初稿拆成逐环节段落：一行一个环节，或一段里连写多个「环节名（N 分钟）：」。"""
    value = str(text or "").strip()
    if not value:
        return []
    header = re.compile(r"(?:[一二三四五六七八九十]+|\d+)\s*[、.．]?\s*[\u4e00-\u9fffA-Za-z]{1,10}\s*[（(]\s*(?:预计用时[:：]?\s*)?\d+\s*分钟\s*[)）]\s*[:：]")
    parts: list[str] = []
    for line in [item.strip() for item in re.split(r"\r?\n+", value) if item.strip()]:
        matches = list(header.finditer(line))
        if len(matches) <= 1:
            parts.append(line)
            continue
        for index, match in enumerate(matches):
            end = matches[index + 1].start() if index + 1 < len(matches) else len(line)
            chunk = line[match.start():end].strip(" ；;，,。")
            if chunk:
                parts.append(chunk)
    return parts


def _ai_draft(settings: Settings, state: dict, section: dict, db: Database | None = None) -> str:
    meta = state.get("meta") or {}
    sid = int(section.get("id") or 0)
    answers = "\n".join(q["answer"]["text"] for q in section.get("questions", []) if q.get("answer"))
    base_system = (
        "你是备课共创助手。严格按所给技能规范写作：先问后写、每段带依据、不编造课标与课文。"
        "只输出本节可以直接放进正式教案的正文，把技能要求的模块要素写足写实（不压成提纲或一两句结论）；只能使用教师回答、预设、课文材料与常规教学专业知识，"
        "不得为凑篇幅编造课文原文、课标条目、数据或新增教师未定的教学环节。不要标题、不要 Markdown（不要 **、#、列表符号、代码围栏）、不要解释写作过程，"
        "不要出现「待核对」「待补」「待时间表定稿」「请以你手中的教材原文为准」这类过程提示或对教师说的话。"
    )
    coach = _lesson_draft_system(state)
    system = (coach + chr(10) + chr(10) + base_system) if coach else base_system
    material = _question_material(db, str(meta.get("topic") or ""))
    material_text = material or ("（%s）" % NO_EXCERPT_NOTE)
    lines = [
        "课题：《%s》" % (meta.get("topic") or ""),
        "学段年级：%s" % (meta.get("grade") or ""),
        "学科：%s" % (meta.get("subject") or ""),
        "课型：%s" % (meta.get("lesson_type") or "新授"),
        "文章类型（文体）：%s" % (meta.get("course_type") or "叙事类现代文"),
        "课时：%s 分钟" % (meta.get("duration_min") or 45),
        "本节：%s（第 %s 节）" % (section.get("name") or "", sid),
        "课前预设（教师已确认）：",
        _preset_summary(state),
        "教师对本节的回答：",
        answers or "（尚未回答）",
        "本课课文原文或摘录：",
        material_text,
    ]
    lines.insert(0, "写作依据：下面「教师对本节的回答」是本节唯一依据，必须把回答里的具体动词、课文细节、环节名、分钟数、句式、比例逐条写进正文，不得改写成通用套话。")
    stage = meta.get("stage") or _lesson_stage(meta)
    primary_stage = _is_primary(stage)
    if sid == 3:
        lines.append("写作要求：分内容分析、学情分析两部分写（便于模板拆成两行，两部分各起一段，段间空一行）：内容分析写教材版本与单元位置、前后联系、本课内容结构、教学价值与重点语段/知识点（不编造页码和原文）；学情分析写学生已有经验、具体卡点行为、可能认知障碍（没有实测数据时注明按年级一般水平推断）。必须使用教师回答里的单元、课文位置和学生卡点，两部分不能重复，按技能规范写足要素。")
    elif sid == 4:
        goal_count = ("低年级 1–2 条" if stage == "primary_low" else "中高年级 2–3 条") if primary_stage else "按本课实际需要编号列出 1..n 条"
        goal_note = "每条含行为动词+学习内容+达成程度，并在句末括号标注对应素养维度（如（语言运用））" if not primary_stage else "每条含行为动词+学习内容+达成程度"
        lines.append("写作要求：按技能规范写足：先用 1. 2. 3. 编号逐条列出可观察教学目标（%s；%s）；再写判断标准（比例/数量与句式要求）。必须使用教师回答中的具体数字、动词与细节，不要改成通用说法。" % (goal_count, goal_note))
    elif sid == 5:
        lines.append("写作要求：分教学重点、教学难点两部分写（便于模板拆成两行，两部分各起一段，段间空一行）：教学重点写清重点及其确定依据（来自课标、单元要素或学情）；教学难点写清难点、确定依据与突破策略（含支架、示范或分层处理，说明如何在教学过程中落实）。两部分不能重复，必须使用教师回答里的具体动词和细节，按技能规范写足要素。")
    elif sid == 6:
        lines.append("写作要求：请把教师回答里的教学过程整理成逐行环节稿：一行一个环节，格式固定为「环节名（N 分钟）：这一环节学生做什么、教师做什么（按技能写清师生活动、分层任务、关键活动的观察判断与学生典型错误时的追问或支架）；评价关注点：看什么表现、达标标准或证据」，必须用阿拉伯数字分钟数；保留教师回答里每个环节名称和分钟数，不得合并、删减或新增；所有环节分钟数相加等于 %s 分钟；不写「教师引导、学生讨论」这类空话，不写「时间紧/秒会/全班卡住」等预案；不要总述句、不要 Markdown。" % int(meta.get("duration_min") or 45))
    elif sid == 7:
        terminal = "终结性评价写 2–3 道当堂检测或出口题（按技能要求），覆盖重点目标，每题附参考答案与判断标准" if not primary_stage else "终结性评价写当堂出口题或练习、判断标准（按技能要求）"
        lines.append("写作要求：按技能规范分段写清评价设计：形成性评价按「目标编号 ↔ 评价任务/检视点」逐条对应；%s；第三部分写评价证据的收集方式（谁收集、何时收集、怎么判达标）。必须保留教师回答里的具体题目、比例与做法，不能只写空话。" % terminal)
    elif sid == 8:
        lines.append("写作要求：按技能规范写清板书设计：板书版面结构与分区（课题、主干、关键词/图示、副板书位置，体现知识结构并与教学流程呼应），以及教师逐步写什么、学生补写什么、何时呈现。必须使用教师回答里的分区和词句，内容具体可按需要分段。")
    elif sid == 9:
        lines.append("写作要求：按技能规范写清作业设计：分层写清基础达标（全体）/能力提升（多数）/拓展探究（选做）的具体任务、每题内容、建议完成时长与总时长（一二年级无书面作业时用朗读、口头、观察、操作任务替代），并写清作业反馈与讲评方式。必须保留教师回答里的具体任务与时长，不能只写「完成练习」这类空话。")
    else:
        lines.append("写作要求：按技能规范写足该环节的要素，给出可执行的课堂动作、师生活动与判断标准，内容具体不写空话，可按需要分段；不要 Markdown 或写作过程提示。")
    style = state.get("inherited_style") or {}
    if style:
        lines.append("参考教师已归档风格：动词=%s；判断标准=%s；追问=%s；取舍=%s；结构=%s。不要照抄内容，只沿用这种写法。" % (
            "、".join(style.get("verbs") or []), style.get("measure"), style.get("question"), style.get("cut"), style.get("structure")))
    prompt = "\n".join(lines)
    last_error: Exception | None = None
    for attempt in range(2):
        try:
            text = str(_llm_text(settings, system, prompt, 5000) or "").strip()
            if text:
                return text
            last_error = RuntimeError("模型没有返回内容")
        except Exception as exc:
            last_error = exc
        if attempt == 0:
            prompt = prompt + "\n\n上一次没有返回完整正文，请直接输出本节正文，不要解释或复述要求。"
    raise last_error or RuntimeError("模型没有返回内容")


def _ai_process_blocks(settings: Settings, state: dict, section: dict, db: Database | None = None) -> list[dict]:
    """教学过程单独用 JSON 约束生成：避免模型把多个环节写成一段，导致时间账与表格错乱。"""
    meta = state.get("meta") or {}
    duration = int(meta.get("duration_min") or 45)
    answers = "\n".join(q["answer"]["text"] for q in section.get("questions", []) if q.get("answer"))
    base_system = ("你是备课共创助手。只输出 JSON 数组，不要代码围栏、Markdown 或解释。"
                   "每项固定字段 name（环节名）、minutes（整数分钟）、activity（这一环节学生做什么、教师做什么，按技能写清分层任务、观察判断或典型错误追问/支架，内容具体不写空话）、"
                   "evaluation（这一环节的评价关注点：看学生什么表现、达标标准或收集什么证据，按技能要求写清楚）。")
    coach = _lesson_draft_system(state)
    system = (coach + "\n\n" + base_system) if coach else base_system
    prompt = (
        "课题：《%s》；学段年级：%s；学科：%s；课型：%s；课时：%s 分钟。\n"
        "教师对本节的回答：\n%s\n\n"
        "请把教师回答里的教学过程完整整理成按顺序的环节数组。硬约束：\n"
        "1. 保留教师回答里出现的每个环节名称和分钟数，不得合并、删减或新增教师未确定的环节；\n"
        "2. 所有环节 minutes 相加必须等于 %s 分钟；\n"
        "3. activity 写清这一环节学生做什么、教师做什么，并按技能补出分层任务、关键活动的观察判断或学生典型错误时的追问/支架，保留教师回答里的具体动作；不写空话，不写时间紧/秒会/全班卡住等预案；\n"
        "4. evaluation 写这一环节的评价关注点（看什么、达标标准或证据），保留教师回答里的评价做法，不能留空；\n"
        "5. 只输出 JSON 数组，如 [{\"name\":\"导入\",\"minutes\":3,\"activity\":\"...\",\"evaluation\":\"...\"}]，不要解释。"
    ) % (meta.get("topic") or "", meta.get("grade") or "", meta.get("subject") or "", meta.get("lesson_type") or "新授", duration, answers or "（尚未回答）", duration)
    last_error: Exception | None = None
    for attempt in range(2):
        try:
            raw = str(_llm_text(settings, system, prompt, 5000) or "").strip()
            match = re.search(r"\[.*\]", raw, re.S)
            if not match:
                raise ValueError("没有返回 JSON 数组")
            items = json.loads(match.group(0))
            blocks: list[dict] = []
            for item in (items[:12] if isinstance(items, list) else []):
                if not isinstance(item, dict):
                    continue
                name = _text(item.get("name"), 20)
                try:
                    minutes = int(item.get("minutes") or item.get("duration_min") or 0)
                except (TypeError, ValueError):
                    minutes = 0
                activity = str(item.get("activity") or item.get("text") or "").strip()
                evaluation = str(item.get("evaluation") or item.get("evaluate") or item.get("eval") or "").strip()
                if not name or minutes <= 0 or not activity:
                    continue
                activity, inline_evaluation = _split_activity_evaluation(activity)
                activity = _clean_formal_text(_repair_cut_text(activity))
                evaluation = _short_eval_focus(_clean_formal_text(_repair_cut_text(evaluation or inline_evaluation)))
                if not activity:
                    continue
                line = "%s（%d 分钟）：%s" % (name, minutes, activity)
                if evaluation:
                    line = line.rstrip("。；; ") + "。评价关注点：" + evaluation
                line = _clean_formal_text(_repair_cut_text(line))
                if not line:
                    continue
                blocks.append({"id": "b6_%d" % (len(blocks) + 1), "text": line[:1800],
                               "name": name, "duration_min": minutes, "activity": activity,
                               "evaluation": evaluation, "evidence_ids": []})
            if blocks:
                return blocks
            raise ValueError("环节数组为空")
        except Exception as exc:
            last_error = exc
            prompt = prompt + "\n\n上一次输出无法解析，请只输出符合要求的 JSON 数组，不要解释。"
    raise last_error or RuntimeError("模型没有返回合规教学环节")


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
    if int(sid) in AUTO_SECTION_IDS:
        raise BadRequest("前两节由系统自动完成，不需要生成初稿", code="section_auto")
    section = _section_by_id(state, sid)
    questions = section.get("questions") or []
    if not questions or not any(q.get("answer") for q in questions):
        raise BadRequest("先回答至少一个问题，再生成初稿", code="answer_required")
    if int(sid) in (4, 6) and not all(q.get("answer") for q in questions):
        raise BadRequest("先回答本节全部问题，再生成初稿", code="answer_required")
    if int(sid) == 4:
        combined_answers = " ".join(str((q.get("answer") or {}).get("text") or "") for q in questions)
        vague = ("理解", "体会", "掌握", "培养", "激发", "感受", "了解")
        if any(word in combined_answers for word in vague) and not any(word in combined_answers for word in OBSERVABLE):
            raise BadRequest("教学目标请换成可观察的动词（如圈出、说出、写出、比较），再生成初稿", code="answer_needs_observable")
    blocks, evidence = _draft_blocks(section, state)
    if use_ai and settings is not None:
        try:
            if int(sid) == 6:
                new_blocks: list[dict] = []
                try:
                    new_blocks = _ai_process_blocks(settings, state, section, db)
                except Exception:
                    ai_text = _clean_formal_text(_ai_draft(settings, state, section, db))
                    for index, part in enumerate(_split_process_text(ai_text)[:12]):
                        text = _repair_cut_text(part.strip()[:1800])
                        if not text:
                            continue
                        new_blocks.append({"id": "b6_%d" % (index + 1), "text": text,
                                           "evidence_ids": [item["id"] for item in evidence] or ["preset"],
                                           "name": _segment_name(text), "duration_min": _segment_minutes(text)})
                if new_blocks:
                    blocks = new_blocks
                    section["ai"] = {"used": True, "model": "center"}
            else:
                ai_text = _clean_formal_text(_ai_draft(settings, state, section, db))
                paragraphs = [part.strip() for part in re.split(r"\n+", ai_text) if part.strip()]
                if paragraphs:
                    new_blocks = []
                    for index, part in enumerate(paragraphs[:12]):
                        text = _repair_cut_text(part.strip()[:1800])
                        if not text:
                            continue
                        new_blocks.append({"id": "b%d_%d" % (int(sid), index + 1), "text": text,
                                           "evidence_ids": [item["id"] for item in evidence] or ["preset"]})
                    if new_blocks:
                        blocks = new_blocks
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
    _guard_not_generating(state)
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


def save_and_polish_block(db: Database, lesson_id: str, sid: int, block_id: str, text: str, expected_revision: int | None = None, settings: Settings | None = None) -> dict:
    """教师手改一段后：保存并加锁，再让 AI 只润色这一段；AI 不可用时保留手改原文。"""
    state = load_lesson(db, lesson_id)
    _guard_not_generating(state)
    section = _section_by_id(state, sid)
    draft = section.get("draft") or {}
    blocks = draft.get("blocks") or []
    if not blocks:
        raise BadRequest("还没有初稿可编辑", code="draft_required")
    raw = _text(text, 2000)
    if not raw:
        raise BadRequest("改动不能为空", code="empty_block")
    target = next((item for item in blocks if str(item.get("id")) == str(block_id or "")), None)
    if target is None:
        raise BadRequest("没有找到要润色的这一段", code="block_not_found")
    polished = raw
    applied = False
    if settings is not None:
        try:
            meta = state.get("meta") or {}
            prompt = (
                "课题：%s\n学科：%s\n年级：%s\n所在环节：%s\n教师手改后的这一段：\n%s\n"
                "请只润色上面这一段教案表述：保留教师手改后的全部意思、课堂事实与步骤，不增删内容，不编造；"
                "让语句更通顺、更适合教案阅读；直接输出润色后的这一段，不要标题、序号、引号或解释。"
            ) % (
                str(meta.get("topic") or ""),
                str(meta.get("subject") or ""),
                str(meta.get("grade") or ""),
                str(section.get("name") or ""),
                raw,
            )
            result = _llm_text(settings, "你是教案润色助手，只做通顺化与书面化，保留教师原意和课堂事实，不扩写、不删减、不编造。", prompt, 900).strip()
            if result:
                candidate = _text(result, 2000)
                if candidate:
                    polished = candidate
                    applied = polished != raw
        except Exception:
            applied = False
    target["text"] = polished
    target["locked"] = True
    section["status"] = "reviewing"
    _append_chat(state, "teacher", "edit", "教师手改并润色 1 段，已加锁；后续重生成不会覆盖。" if applied else "教师手改 1 段，已加锁；后续重生成不会覆盖。")
    _append_event(state, "draft_polished" if applied else "draft_edited", {"section_id": sid, "blocks": 1, "polished": applied})
    saved = _persist(db, state, expected_revision)
    return {"lesson": saved, "polish": {"applied": applied, "text": polished}}


def analyze_feedback(db: Database, lesson_id: str, sid: int, feedback: str, action: str = "revise", expected_revision: int | None = None, settings: Settings | None = None, use_ai: bool = False) -> dict:
    state = load_lesson(db, lesson_id)
    _guard_not_generating(state)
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
    _guard_not_generating(state)
    if int(sid) in AUTO_SECTION_IDS:
        raise BadRequest("前两节由系统自动完成，不需要教师定稿", code="section_auto")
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


def advance_section(db: Database, lesson_id: str, expected_revision: int | None = None, section_id: int | None = None, settings: Settings | None = None) -> dict:
    state = load_lesson(db, lesson_id)
    _guard_not_generating(state)
    current = int(section_id or state["meta"].get("current_section") or 3)
    if current in AUTO_SECTION_IDS:
        raise BadRequest("前两节由系统自动完成，不需要教师推进", code="section_auto")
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
    _ensure_section_questions(state, next_id, settings, db)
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
    if int(sid) in AUTO_SECTION_IDS:
        raise BadRequest("前两节由系统自动完成，不需要教师编辑", code="section_auto")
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
    if int(sid) in AUTO_SECTION_IDS:
        raise BadRequest("前两节由系统自动完成，不需要跳过", code="section_auto")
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
    segments = _process_segments(state)
    if segments:
        return sum(int(item["duration_min"]) for item in segments)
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
    c2 = bool(re.search(r"(至少\s*\d*|八成|七成|六成|半数|百分之|\d+\s*%)", text4 + text7))
    c3 = bool(re.search("|".join(INDEPENDENT), text6))
    c4_match = re.search(r"教师开口(?:合计)?\s*(\d+)\s*分钟", text6)
    c4_value = int(c4_match.group(1)) if c4_match else 8
    c4 = c4_value <= 10
    answer6 = _answer_text(_section_by_id(state, 6))
    c5 = any(word in text6 + answer6 for word in ("不教", "删", "砍", "舍弃", "放弃"))
    c6 = all(word in text6 + answer6 for word in ("时间紧", "秒会", "卡住"))
    duration = int(state["meta"].get("duration_min") or 45)
    timeline_total = _timeline_total(state)
    c7 = timeline_total == duration
    stage = state["meta"].get("stage") or _lesson_stage(state["meta"])
    course_type = state["meta"].get("course_type") or ("阅读" if _is_primary(stage) else "叙事类现代文")
    keywords = _course_type_keywords(stage, course_type)
    c8 = any(word in text6 + text7 + _section_text(state, 9) for word in keywords)
    text11 = "\n".join(_section_content(state, 11))
    c9 = ("出处" in text11) or ("KB" in text11) or ("参考来源" in text11)
    text2 = "\n".join(_section_content(state, 2))
    c10 = bool(text2.strip()) and "本课对应的课标条目与出处" not in text2 and "相应要求确定" not in text2
    mandatory = [
        ("M1", "教学目标有内容", _structure_ready(state, 4), "建议先完成教学目标，再生成教案", "建议写出这节课学生要完成的可观察动作"),
        ("M2", "教学过程有内容", _structure_ready(state, 6), "建议先完成教学过程，再生成教案", "建议写清环节、学生动作和教师动作"),
        ("M3", "评价设计有内容", _structure_ready(state, 7), "建议先完成评价设计，再生成教案", "建议写出一道出口题和判断标准"),
        ("M4", "作业设计有内容", _structure_ready(state, 9), "建议先完成作业设计，再生成教案", "建议写清基础、提升和拓展作业"),
    ]
    checks = [
        ("C1", "目标动词可观察", c1, "建议写一个学生课堂上看得到的动作", "建议把「体会人物情感」换成「圈出两处动作，说出人物处境」"),
        ("C2", "判断标准含比例/数量/句式", c2, "建议补「至少八成学生能…」或「用『这里写出…』说完整」", "建议至少八成学生能独立完成，并用一句话说明依据"),
        ("C3", "学生动作至少一项独处", c3, "建议加一段「独立圈画 4 分钟」", "建议独处 5 分钟，教师不说话，只巡视"),
        ("C4", "教师开口 ≤10 分钟", c4, "建议压缩到 10 分钟内，当前约 %d 分钟" % c4_value, "建议对话环节教师只追问依据，不评价"),
        ("C5", "每课至少砍一项", c5, "建议写清这节课不教什么", "建议删掉一段教师逐句讲解，保留学生圈画"),
        ("C6", "三套预案齐全", c6, "建议补齐时间紧/学生秒会/全班卡住三条", "建议时间紧删对话；秒会换同类片段；卡住退到圈一处"),
        ("C7", "时间合计 = 课时", c7, "建议按课时重排，当前合计 %d 分钟，课时 %d 分钟" % (timeline_total, duration), "建议 3+5+3+10+10+5+9=45"),
        ("C8", "课型专属底线", c8, "建议补上「%s」的课型底线" % _course_type_bottom_line(stage, course_type), "建议按课型加一条可检查的追问或动作"),
        ("C9", "引用有出处", c9, "建议给课标/课文引用补出处标记", "建议在参考来源里写出课标原文与课文的出处"),
        ("C10", "课标依据有具体内容", c10, "建议先在课前预设「课标依据」里填写本课对应条目", "建议写出课标条目或依据来源，不留占位句"),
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


def delete_lesson(db: Database, lesson_id: str, documents_dir: Path | None = None) -> dict:
    """删除这条备课记录及它生成的产物文件（不可恢复）。"""
    row = db.query_one("SELECT id, payload, status FROM lesson_cocreate WHERE id = ?", (lesson_id,))
    if row is None:
        raise NotFound("备课记录不存在", code="lesson_not_found")
    try:
        state = json.loads(row["payload"] or "{}")
    except ValueError:
        state = {}
    if state.get("generating"):
        _guard_not_generating(state)
    output = state.get("output") or {}
    base = (Path(documents_dir) / "lesson-cocreate").resolve() if documents_dir else None
    raw_paths = []
    for key in ("path", "html_path"):
        raw = str(output.get(key) or "").strip()
        if raw:
            raw_paths.append(raw)
    html_name = str(output.get("html_filename") or "").strip()
    if html_name and base is not None:
        raw_paths.append(str(base / Path(html_name).name))
    html_path = str(output.get("html_path") or "").strip()
    if html_path:
        stem = Path(html_path)
        raw_paths.append(str(stem.with_suffix(".pptx")))
        raw_paths.append(str(stem.with_suffix(".html.part")))
    removed = 0
    seen = set()
    for raw in raw_paths:
        candidate = Path(raw)
        if not candidate.is_absolute() and base is not None:
            candidate = base / candidate
        try:
            target = candidate.resolve()
        except OSError:
            continue
        if target in seen or base is None or not target.is_file():
            continue
        try:
            target.relative_to(base)
        except ValueError:
            continue
        seen.add(target)
        try:
            target.unlink()
            removed += 1
        except OSError:
            pass
    db.execute("DELETE FROM lesson_cocreate WHERE id = ?", (lesson_id,))
    return {"deleted": True, "id": lesson_id, "removed_files": removed}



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


_EMOJI_RE = re.compile(
    "[\u2190-\u21ff\u2300-\u23ff\u2460-\u24ff\u2500-\u27bf\u2b00-\u2bff\ufe0f\u200d"
    "\U0001f000-\U0001faff]"
)

# 写作过程提示（待核对/待补/对教师说话）不进入正式教案；整句删除，不做含糊替换。
_PROCESS_TRACE_MARKERS = (
    "待核对", "待确认", "待补充", "待补写", "待补", "待定",
    "待时间表", "待与单元要素", "此处不预填", "暂不写入本稿",
    "请以你手中", "以你手中的教材原文为准",
)
_MARKDOWN_HEADING_RE = re.compile(r"(?m)^[ \t]{0,3}#{1,6}[ \t]*")
_MARKDOWN_LABEL_LINE_RE = re.compile(r"(?m)^[ \t]*【[^】\r\n]{1,16}[ \t]*】[ \t]*(?:\r?\n|$)")
_PAREN_PLACEHOLDER_RE = re.compile(r"[（(]\s*(?:待[核对补充写认确]*|此处|略)\s*[)）]")
_DUP_PUNCT_RE = re.compile(r"([，。；：、])\1+")
_LEAD_PUNCT_RE = re.compile(r"^[，。；：、,.;:]+")
_TERMINAL_CHARS = "。！？…；!?;"


def _drop_process_sentences(value: str) -> str:
    """整句丢弃含「待核对/待补/请以你手中原文为准」等写作过程痕迹的句子。"""
    pieces = re.split(r"(?<=[。！？!?；;])", value)
    kept = [
        piece for piece in pieces
        if piece.strip() and not any(marker in piece for marker in _PROCESS_TRACE_MARKERS)
    ]
    return "".join(kept).strip()


def _clean_formal_text(text: str) -> str:
    """去掉正文里的 emoji、Markdown 标记、警示符号与写作过程痕迹。

    导出物是正式教案：技能规范要求不出现 ⚠️ 一类提示符、不出现写作过程痕迹；
    含「待核对/待补/请以你手中的教材原文为准」等提示的句子整句删除，不改成另一种含糊表述。
    """
    value = str(text or "")
    if not value.strip():
        return ""
    value = value.replace("\u200b", "").replace("\u00a0", " ")
    # 技能规范要求核心素养用 ☑/□ 复选框，它们落在符号区段里，清理 emoji 时必须保留。
    value = _EMOJI_RE.sub(lambda match: match.group(0) if match.group(0) in "☑☐□✓✔" else "", value)
    value = _MARKDOWN_HEADING_RE.sub("", value)
    value = _MARKDOWN_LABEL_LINE_RE.sub("", value)
    value = value.replace("**", "").replace("__", "").replace("`", "")
    value = _drop_process_sentences(value)
    value = _PAREN_PLACEHOLDER_RE.sub("", value)
    value = re.sub(r"[ \t]{2,}", " ", value)
    value = _DUP_PUNCT_RE.sub(r"\1", value)
    value = _LEAD_PUNCT_RE.sub("", value.strip())
    return value.strip()


def _repair_cut_text(text: str) -> str:
    """模型输出被 max_tokens 截断时，正文常停在一句话中间：回退到上一个完整句。

    只在"够长 + 句中已有句末标点 + 结尾没有收尾符"时才回退，
    避免把本来就不带句号的短行（标题、板书、清单）误删。
    """
    value = str(text or "").strip()
    if len(value) < 40 or not value:
        return value
    if value[-1] in _TERMINAL_CHARS or value[-1] in "」』）)】…":
        return value
    if value.startswith("草稿导出") or value.startswith("参考来源") or "门禁" in value:
        return value
    cut = max(value.rfind(ch) for ch in _TERMINAL_CHARS)
    if cut >= 12:
        return value[:cut + 1].strip()
    # 整段没有句末标点：只在“被丢掉的尾巴很短”时才退到最后一个停顿处，
    # 这样既修掉硬截断，又不会把本来就不带句号的长句整段砍掉。
    pause = max(value.rfind(ch) for ch in "，、,：:")
    if pause >= 20 and len(value) - pause <= 12:
        return value[:pause].strip()
    return value


def _clean_document_text(document) -> None:
    """导出前统一清理正文：emoji、占位提示、中途截断的句子。"""
    paragraphs = list(document.paragraphs)
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                paragraphs.extend(cell.paragraphs)
    seen: set = set()
    for paragraph in paragraphs:
        element = paragraph._element
        if element in seen:
            continue
        seen.add(element)
        original = paragraph.text or ""
        if not original.strip():
            continue
        style = (getattr(paragraph.style, "name", "") or "").lower()
        cleaned = _clean_formal_text(original)
        if not (style.startswith("heading") or style.startswith("title")):
            cleaned = _repair_cut_text(cleaned)
        if cleaned == original:
            continue
        if not cleaned:
            if style.startswith("heading") or style.startswith("title"):
                continue
            host = paragraph._p.getparent()
            if host is not None and host.tag.endswith("}tc"):
                _set_text_preserve(paragraph, "")
            elif host is not None:
                host.remove(paragraph._p)
            continue
        try:
            _set_text_preserve(paragraph, cleaned)
        except Exception:
            pass


def _is_placeholder(value: str) -> bool:
    text = (value or "").strip()
    if not text:
        return True
    return bool(re.match(r"^(请|填写|点击|此处|输入|内容|（|\()", text) or re.fullmatch(r"[_\-—\s]+", text))


def _reference_summary(state: dict) -> list[str]:
    """参考来源如实列出教师提供的预设/问答依据，不写没有用过的来源。"""
    presets = {str(p.get("key") or ""): str(p.get("value") or "").strip() for p in state.get("presets") or []}
    lines = ["参考来源：教师课前预设与逐节问答。"]
    details = []
    for key, label in (("textbook", "教材版本"), ("unit", "单元与课次"), ("standard", "课标依据"), ("text_source", "课文原文获取方式")):
        value = presets.get(key)
        if value and value not in ("未填写", "待定课题"):
            details.append("%s：%s" % (label, value))
    if details:
        lines.append("依据：" + "；".join(details) + "。")
    return lines


def _section_content(state: dict, sid: int) -> list[str]:
    meta = state["meta"]
    section_state = _section_by_id(state, sid)
    if sid == 1:
        return ["%s：%s" % (preset["label"], preset["value"]) for preset in state["presets"]]
    if sid == 2:
        text = _section_text(state, 2).strip()
        if text and "本课对应的课标条目与出处" not in text and "（待补）" not in text:
            return [text]
        presets = {str(p.get("key") or ""): str(p.get("value") or "").strip() for p in state.get("presets") or []}
        standard = re.sub(r"^课标依据\s*[:：]\s*", "", presets.get("standard") or "").strip()
        if standard and standard not in ("未填写", "待定课题") and "本课对应的课标条目与出处" not in standard:
            extra = presets.get("unit_element") or ""
            if extra and extra not in ("未填写", "待定课题"):
                return ["课标依据：%s；单元语文要素：%s。" % (standard, extra)]
            return ["课标依据：%s。" % standard]
        return ["课标依据：依据本课所在学段学科课程标准相应要求确定。"]
    if sid == 6:
        lines = _process_segment_lines(state)
        if lines:
            return lines
    if sid == 10:
        return [((state.get("reflection") or {}).get("text") or "（课后补写）")]
    if sid == 11:
        return _reference_summary(state)
    section = _section_by_id(state, sid)
    blocks = ((section.get("draft") or {}).get("blocks") or [])
    content = [str(block.get("text") or "") for block in blocks if str(block.get("text") or "").strip()]
    if content:
        return content
    if section_state.get("status") == "skipped" and sid in GENERIC_SECTION_TEXT:
        return [GENERIC_SECTION_TEXT[sid]]
    return ["（待补）"]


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


def _insert_paragraph_before_body(document, text: str, style=None):
    """在正文第一个块前插入段落（用于草稿提示；不新增标题）。"""
    from docx.oxml import OxmlElement
    from docx.text.paragraph import Paragraph

    for child in document.element.body.iterchildren():
        tag = child.tag.split("}")[-1]
        if tag == "p":
            return Paragraph(child, document).insert_paragraph_before(text, style=style)
        if tag == "tbl":
            element = OxmlElement("w:p")
            child.addprevious(element)
            created = Paragraph(element, document)
            created.text = text
            if style is not None:
                try:
                    created.style = style
                except Exception:
                    pass
            return created
    created = document.add_paragraph(text)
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
    paragraphs = list(cell.paragraphs)
    if not paragraphs:
        paragraphs = [cell.add_paragraph()]
    anchor = paragraphs[0]
    _set_text_preserve(anchor, contents[0] if contents else "")
    for paragraph in paragraphs[1:]:
        paragraph._p.getparent().remove(paragraph._p)
    for text in contents[1:]:
        created = _insert_paragraph_after(anchor, text, anchor.style)
        _copy_run_format(anchor, created)
        anchor = created


CORE_LITERACY_BY_SUBJECT = {
    "语文": ("文化自信", "语言运用", "思维能力", "审美创造"),
    "数学": ("数感", "量感", "符号意识", "运算能力", "几何直观", "空间观念", "推理意识", "数据意识", "模型意识", "应用意识", "创新意识"),
    "英语": ("语言能力", "文化意识", "思维品质", "学习能力"),
    "科学": ("科学观念", "科学思维", "探究实践", "态度责任"),
    "道德与法治": ("政治认同", "道德修养", "法治观念", "健全人格", "责任意识"),
    "历史": ("唯物史观", "时空观念", "史料实证", "历史解释", "家国情怀"),
    "地理": ("人地协调观", "综合思维", "区域认知", "地理实践力"),
    "物理": ("物理观念", "科学思维", "实验探究", "科学态度与责任"),
    "化学": ("宏观辨识与微观探析", "变化观念与平衡思想", "证据推理与模型认知", "科学探究与创新意识", "科学态度与社会责任"),
    "生物": ("生命观念", "科学思维", "探究实践", "态度责任"),
    "音乐": ("审美感知", "艺术表现", "创意实践", "文化理解"),
    "美术": ("审美感知", "艺术表现", "创意实践", "文化理解"),
    "体育": ("运动能力", "健康行为", "体育品德"),
    "信息科技": ("信息意识", "计算思维", "数字化学习与创新", "信息社会责任"),
    "劳动": ("劳动观念", "劳动能力", "劳动习惯和品质", "劳动精神"),
}
CORE_LITERACY_SUBJECT_ALIASES = {
    "道法": "道德与法治", "政治": "道德与法治", "思想品德": "道德与法治", "品德与生活": "道德与法治",
    "信息技术": "信息科技", "体育与健康": "体育", "生物学": "生物",
}
CORE_LITERACY_HINTS = {
    "文化自信": ("古诗", "文言", "传统", "文化", "爱国", "祖国", "革命", "节日", "经典", "名著", "汉字", "神话"),
    "语言运用": ("朗读", "认读", "拼读", "书写", "生字", "词语", "句子", "句式", "圈出", "圈画", "批注", "复述", "仿写", "写出", "说出", "表达", "背诵", "默读", "阅读"),
    "思维能力": ("比较", "分析", "依据", "理由", "判断", "推断", "概括", "为什么", "追问", "思考", "梳理", "对比", "质疑", "运用"),
    "审美创造": ("体会", "感受", "想象", "画面", "情感", "品味", "欣赏", "朗读", "描写", "修辞", "拟人", "比喻", "意境", "批注"),
}
CORE_LITERACY_PARTS = ("☑", "□", "✓", "✔", "☐")


def _core_literacy_dimensions(subject: str) -> tuple[str, ...]:
    raw = str(subject or "").strip()
    key = CORE_LITERACY_SUBJECT_ALIASES.get(raw, raw)
    return CORE_LITERACY_BY_SUBJECT.get(key, ())


def _core_literacy_text(dimensions: tuple[str, ...], selected: list[str]) -> str:
    chosen = set(selected)
    return "　".join(("☑ " if dim in chosen else "□ ") + dim for dim in dimensions)


def _normalize_core_literacy(raw: str, dimensions: tuple[str, ...]) -> str:
    """校验模型输出：只接受清单里的维度，统一 ☑/□ 与全角空格格式；不合法返回空串。"""
    marks: dict[str, str] = {}
    for mark, name in re.findall(r"([☑☐□✓✔])\s*([^\s☑☐□✓✔，,、；;。]+)", str(raw or "")):
        cleaned = name.strip("　 ，,、；;。")
        if cleaned in dimensions:
            marks[cleaned] = "☑" if mark in "☑✓✔" else "□"
    if not marks:
        return ""
    selected = [dim for dim, mark in marks.items() if mark == "☑"]
    if not selected:
        return ""
    return _core_literacy_text(dimensions, selected)


def _core_literacy_from_llm(settings: Settings | None, state: dict, dimensions: tuple[str, ...]) -> str:
    if settings is None or not dimensions:
        return ""
    meta = state.get("meta") or {}
    goals = _section_text(state, 4).strip() or "（未填写教学目标）"
    prompt = (
        "课题：《%s》；学段年级：%s；学科：%s。\n本课教学目标：\n%s\n\n"
        "请从本学科核心素养维度中勾选本课真正落实的维度（其余用 □），只输出一行。\n"
        "可选维度：%s\n"
        "格式：☑ 维度　□ 维度（☑ 或 □ 后加一个空格，多项之间用全角空格分隔）。不要解释。"
    ) % (meta.get("topic") or "", meta.get("grade") or "", meta.get("subject") or "", goals[:1200], "、".join(dimensions))
    try:
        raw = _llm_text(settings, "你是学科教研助手，只按本学科课程标准核心素养判断本课落实的维度，只输出一行复选框。", prompt, 120)
    except Exception:
        return ""
    return _normalize_core_literacy(raw, dimensions)


def _core_literacy_fallback(state: dict) -> str:
    meta = state.get("meta") or {}
    dimensions = _core_literacy_dimensions(str(meta.get("subject") or ""))
    if not dimensions:
        return "☑ 学科核心素养"
    text = " ".join(_section_text(state, sid) for sid in (4, 5, 6, 7, 9)) + " " + str(meta.get("topic") or "")
    selected = []
    for dim in dimensions:
        hints = CORE_LITERACY_HINTS.get(dim, (dim,))
        if dim in text or any(word in text for word in hints):
            selected.append(dim)
    if not selected:
        selected = [dimensions[0]]
    return _core_literacy_text(dimensions, selected)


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
    if text in ("文章类型", "文体"):
        return str(meta.get("course_type") or "")
    if text == "课型":
        return str(meta.get("lesson_type") or "")
    if "核心素养" in text:
        return str(meta.get("core_literacy") or "") or _core_literacy_fallback(state)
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
    if failed:
        title = next((paragraph for paragraph in document.paragraphs if (paragraph.style.name or "").lower().startswith("title")), None)
        notice = "草稿导出：以下硬门禁未通过，需教师复核：" + "、".join(item["rule"] for item in failed)
        if title is not None:
            _insert_paragraph_after(title, notice, normal_style)
        else:
            _insert_paragraph_before_body(document, notice, normal_style)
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
    paragraphs = list(cell.paragraphs)
    for paragraph in paragraphs:
        paragraph.text = ""
    for paragraph in paragraphs[1:]:
        paragraph._p.getparent().remove(paragraph._p)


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


def _resize_process_rows(table, start: int, end: int, count: int) -> None:
    """教学过程行数按环节数增减：多的删掉，少的照着最后一行补。"""
    from copy import deepcopy

    process = list(table._tbl.tr_lst)[start:end]
    while len(process) > count:
        table._tbl.remove(process.pop())
    while len(process) < count and process:
        clone = deepcopy(process[-1])
        process[-1].addnext(clone)
        process.append(clone)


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
        segments = _process_segments(state)
        evaluation_blocks = _section_content(state, 7)
        rows = list(table.rows[start:end])
        if segments:
            # 教学过程行数按环节数增减：多的删掉，少的照着最后一行补。
            _resize_process_rows(table, start, end, len(segments))
            rows = list(table.rows[start:start + len(segments)])
        else:
            # 教学过程还没写出来：保留模板的行数，第一行写待补，其余清空。
            segments = [{"name": "教学过程", "duration_min": int(state["meta"].get("duration_min") or 45), "texts": ["（待补）"], "evaluation": "", "section_id": None}]
            for row in list(table.rows[start + 1:end]):
                for cell in _unique_row_cells(row):
                    _clear_cell(cell)
            rows = rows[:1]
        exit_source = next((block for block in evaluation_blocks if any(word in block for word in ("出口题", "当堂检测", "终结性"))), evaluation_blocks[0] if evaluation_blocks else "")
        exit_focus = _exit_focus(exit_source)
        for offset, row in enumerate(rows):
            cells = _unique_row_cells(row)
            if len(cells) < 2:
                continue
            segment = segments[offset]
            _cell_set_text(cells[0], [_segment_label(offset, segment["name"], segment["duration_min"])])
            _cell_set_text(cells[1], list(segment["texts"]) or ["（待补）"])
            if len(cells) > 2:
                focus = _short_eval_focus(str(segment.get("evaluation") or ""))
                if not focus:
                    focus = "看学生能否当堂完成本环节动作"
                if offset == len(rows) - 1 and exit_focus and exit_focus not in focus:
                    focus = focus.rstrip("。；; ") + "；出口题：" + exit_focus
                _cell_set_text(cells[-1], [focus])
            if segment.get("section_id"):
                filled.add(int(segment["section_id"]))
        filled.add(6)
        filled.add(7)


def _clear_template_body(document, state: dict):
    """清空模板正文；只沿用模板自身已有的标题段，模板没有标题时绝不凭空新增标题。"""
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
    meta = state["meta"]
    if title is not None:
        _set_text_preserve(title, "《%s》教学设计" % (meta.get("topic") or "教案"))
        if subtitle is not None:
            subtitle_text = " ".join([str(meta.get("grade") or ""), str(meta.get("subject") or ""), str(meta.get("textbook") or ""), (str(meta.get("duration_min") or "") + "分钟") if meta.get("duration_min") else ""]).strip()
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
        if int(section["id"]) in filled:
            # 已经写进教学过程表格的环节不在文件末尾再写一遍。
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
            _insert_paragraph_before_body(document, notice, normal)
    return document

def _template_row_from_state(state: dict):
    template_id = state["meta"].get("template_id") or ""
    if not template_id:
        return None
    # The DB row is attached by generate_docx before rendering.
    return state.get("_template_row")


def generate_docx(db: Database, settings_documents_dir: Path, lesson_id: str, override: bool = False, override_reason: str = "", settings: Settings | None = None) -> tuple[dict, Path]:
    state = load_lesson(db, lesson_id)
    if settings is not None and not state.get("generating"):
        if _fill_missing_drafts(settings, state, db):
            _persist(db, state)
    if not state["meta"].get("core_literacy"):
        dimensions = _core_literacy_dimensions(str(state["meta"].get("subject") or ""))
        state["meta"]["core_literacy"] = _core_literacy_from_llm(settings, state, dimensions) or _core_literacy_fallback(state)
    checks = check_lesson(state)
    failed = [item for item in checks if item["status"] == "fail"]
    blocking = [item for item in failed if item.get("mandatory")]
    if blocking and not override:
        raise BadRequest("关键结构不完整，先补齐或勾选强制导出：" + "、".join(item["rule"] for item in blocking), code="checks_failed")
    from docx import Document
    from docx.shared import Pt
    if state.get("generating"):
        raise Conflict("正在生成中，请等生成结束后再操作", code="generation_in_progress")
    state["generating"] = True
    state["generating_at"] = now_iso()
    state["output"] = {}
    _persist(db, state)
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
        doc.add_heading("教学反思", 1)
        doc.add_paragraph((state.get("reflection") or {}).get("text") or "（课后补写）")
        doc.add_heading("参考来源", 1)
        doc.add_paragraph("参考来源：教师回答、学情数据、知识库与常规教法。")
    out_dir = Path(settings_documents_dir) / "lesson-cocreate"
    out_dir.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^\w\u4e00-\u9fff-]+", "_", state["meta"]["topic"])[:40] or "lesson"
    path = out_dir / ("《" + safe + "》教案.docx")
    _clean_document_text(doc)
    doc.save(str(path))
    state["status"] = "done"
    state["generating"] = False
    state.pop("generating_at", None)
    state["output"] = {"filename": path.name, "path": str(path), "generated_at": now_iso(), "checks_failed": [item["rule"] for item in failed], "override": bool(blocking and override), "override_reason": _text(override_reason) if blocking else "", "template_used": template_used, "default_template_used": bool(template_used and state["meta"].get("use_default_template"))}
    _append_event(state, "docx_generated", {"file": path.name})
    _persist(db, state)
    return state, path


def _courseware_skill_dir() -> Path | None:
    """定位 primary-html-courseware 的 assets 目录：优先环境变量，其次从仓库/演示包向上找。"""
    candidates: list[Path] = []
    skills_env = os.environ.get("EDU_SKILLS_DIR")
    if skills_env:
        candidates.append(Path(skills_env) / "primary-html-courseware" / "assets")
    here = Path(__file__).resolve()
    for parent in list(here.parents)[:6]:
        candidates.append(parent / "packages" / "composition" / "skills" / "primary-html-courseware" / "assets")
    for path in candidates:
        if (path / "kit.css").is_file() and (path / "shell.html").is_file():
            return path
    return None


COURSEWARE_KIND_LABELS = {"lesson": "新授课", "exercise": "习题讲评", "review": "复习课", "micro": "微课模块", "card": "单页练习"}
COURSEWARE_KIND_HINTS = {
    "lesson": "新授课：8–26 页（常用 14–18 页），总时长 25–50 分钟；封面、目标、情境、新授演示、练习、小结、收尾齐全；难点必须过程化（data-timeline）。",
    "exercise": "习题讲评：5–24 页，总时长 15–50 分钟；一页一题、错因可视化，含错因归纳、变式与收尾。",
    "review": "复习课：5–22 页，总时长 15–45 分钟；知识网、易错点、综合练、收尾。",
    "micro": "微课模块：3–12 页，总时长 3–20 分钟；只讲一件事，含引入、讲解演示、一个练习、收尾。",
    "card": "单页练习：1–4 页，总时长 1–15 分钟；题面与答案揭示。",
}
COURSEWARE_SYSTEM = (
    "你是小学课堂课件排版助手。只输出 primary-html-courseware 技能要求的课件片段（HTML），不要解释、不要代码围栏。"
    "输出格式：可选一段 <style>…</style>（只放本课特有样式，不能有 {{ }} 或外链），随后若干 "
    "<section class=\"sl\" data-layout=\"版式\" data-title=\"页标题\" data-duration=\"1-9 的整数\" data-notes=\"讲稿 40–120 字\">…</section>。"
    "不要输出 <script>、onclick、外链、<img>、<iframe>。版式只能取 c / lr / host / rhost / tb / bt / rows2 / cards3 / cards4 / quad；"
    "每页必须有 <header class=\"hd\"> 与 <div class=\"bd 版式\">，版式类必须和 data-layout 一致；页标题不超过对应学段上限（低 12 / 中 14 / 高 16 字），"
    "正文页身字数不超过学段上限（低 34 / 中 60 / 高 80 字，建议再留余量）。封面/结束页 header 里只放 .kicker，标题用页身 h1；其余页 h2 写在 header 里；"
    "每页一个结论、一个视觉锚点（道具）与一个课堂动作；讲稿写进 data-notes（40–120 字，写做什么、追问什么、几分钟）；"
    "全篇至少 4 种版式，相邻两页不得同版式；新授课必须有至少 1 页 data-timeline 过程演示；互动只用技能规定的 data-toggle/data-pick/data-steps/data-timer-btn/data-roll-call，按技能互动频率与练习页答案揭示要求设计；所有道具/图示必须服务本页内容，禁止用无文字说明的渐变圆/色块当课文景物。"
    "页面上不写「按 →」「点击下一页」等操作说明；不使用泛化空话，用教案里的真实情境、例题与术语。"
)


def _courseware_kind(meta: dict) -> str:
    text = " ".join(str(meta.get(key) or "") for key in ("lesson_type", "mode"))
    if "复习" in text or "review" in text:
        return "review"
    if any(word in text for word in ("习题", "讲评", "试卷", "exercise")):
        return "exercise"
    if "微课" in text or "micro" in text:
        return "micro"
    if "单页" in text or "card" in text:
        return "card"
    return "lesson"


def _courseware_stage(meta: dict) -> str:
    grade = str(meta.get("grade") or "")
    if re.search(r"[一二]年级", grade):
        return "low"
    if re.search(r"[五六七八九]年级", grade) or "初中" in grade:
        return "high"
    return "mid"


def _default_courseware_preset(meta: dict) -> str:
    subject = str(meta.get("subject") or "")
    course_type = str(meta.get("course_type") or "")
    if subject in ("数学", "信息科技", "信息技术"):
        return "studio"
    if subject == "语文":
        if any(word in course_type for word in ("古诗词", "文言文")):
            return "paper"
        if any(word in course_type for word in ("写作", "名著阅读")):
            return "picturebook"
        return "editorial"
    if subject in ("科学", "体育", "体育与健康"):
        return "nature"
    if subject in ("美术", "音乐", "劳动"):
        return "bloom"
    if subject in ("历史", "地理", "道德与法治", "政治"):
        return "editorial"
    return "studio"


COURSEWARE_BG_MAX_CHARS = 40000
COURSEWARE_BG_BAD_TAGS = {"script", "foreignobject", "image", "iframe", "object", "embed", "link", "a", "text", "tspan", "style", "audio", "video", "use"}


def _valid_courseware_bg_svg(text: str) -> tuple[bool, str]:
    """校验模型独立生成的背景 SVG：只允许离线、单色、无文字、无脚本的合法 SVG。"""
    raw = str(text or "").strip()
    match = re.search(r"<svg\b.*?</svg\s*>", raw, re.S | re.I)
    if not match:
        return False, "没有找到完整 <svg>…</svg>"
    svg = match.group(0).strip()
    if not svg or len(svg) > COURSEWARE_BG_MAX_CHARS:
        return False, "SVG 为空或超过 %d 字符" % COURSEWARE_BG_MAX_CHARS
    if "{{" in svg or "}}" in svg:
        return False, "SVG 含模板占位符"
    try:
        root = ET.fromstring(svg)
    except ET.ParseError as exc:
        return False, "SVG 不是合法 XML：%s" % exc
    def local(tag: object) -> str:
        return str(tag).split("}")[-1].lower()
    if local(root.tag) != "svg":
        return False, "根节点不是 <svg>"
    view_box = str(root.attrib.get("viewBox") or root.attrib.get("viewbox") or "")
    numbers = re.findall(r"-?\d+(?:\.\d+)?", view_box)
    if len(numbers) != 4 or float(numbers[2]) != 1280 or float(numbers[3]) != 720:
        return False, "viewBox 必须是 0 0 1280 720"
    for elem in root.iter():
        tag = local(elem.tag)
        if tag in COURSEWARE_BG_BAD_TAGS:
            return False, "SVG 不允许包含 <%s>" % tag
        for name, value in elem.attrib.items():
            attr_name = local(name)
            if attr_name == "xmlns" or attr_name.startswith("xmlns:"):
                continue
            if attr_name.startswith("on"):
                return False, "SVG 不允许事件属性 %s" % attr_name
            val = str(value or "").strip().lower()
            if any(bad in val for bad in ("http://", "https://", "javascript:", "data:")):
                return False, "SVG 不允许外链或 data URL"
            if "url(" in val and "url(#" not in val:
                return False, "SVG 不允许外部 url() 引用"
            if attr_name == "href" and not val.startswith("#"):
                return False, "SVG 不允许外部 href"
    return True, svg


def _courseware_bg_prompt(state: dict) -> str:
    meta = state.get("meta") or {}
    excerpts = []
    for section in state.get("sections") or []:
        if int(section.get("id") or 0) not in (3, 4, 6, 7):
            continue
        blocks = ((section.get("draft") or {}).get("blocks") or [])
        text = "\n".join(str(block.get("text") or "").strip() for block in blocks if str(block.get("text") or "").strip())
        if text:
            excerpts.append("【%s】%s" % (section.get("name") or "", text[:260]))
    summary = "\n".join(excerpts[:3]) or "（暂无草稿，只按课题与学科判断）"
    return (
        "课题：《%s》；学段年级：%s；学科：%s；课型：%s；文体/小学课型：%s。\n"
        "本课内容摘要：\n%s\n\n"
        "请为这节课件独立创作一张用于整份课件底层的装饰性主题背景插画（每次生成都重新创作，不要复用固定模板）。要求：\n"
        "1. 只输出一张完整的 SVG：<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 1280 720\">…</svg>，不要解释、Markdown 或代码围栏。\n"
        "2. 画面意象必须来自本课主题、学科或内容（如课文中的景物、事物、场景、学科符号），用简洁的几何形状、路径、曲线、圆/椭圆/矩形/多边形表现；不要画人像细节，不要出现任何文字或汉字。\n"
        "3. 只用黑色 fill=\"#000\" 或 stroke=\"#000\"（可带 0.3–0.9 的透明度）绘制，不使用颜色渐变；系统会按风格包主色统一着色为低透明度底纹。\n"
        "4. 形状集中在四个边角与边缘（约占画面 30–45%%），中间 50%% 以上留白，避免密集线条与大面积实心块挡住正文；整体雅致、有主题辨识度。\n"
        "5. 不使用 <style>、<script>、<text>、<foreignObject>、<image>、外链 URL 或事件属性。\n"
        "只输出 SVG 代码。"
    ) % (meta.get("topic") or "", meta.get("grade") or "", meta.get("subject") or "", meta.get("lesson_type") or "新授", meta.get("course_type") or "", summary)


def _fallback_bg_svg(state: dict) -> str:
    """模型背景 SVG 不可用时的保底：每次随机生成新的边缘构图（不复用固定模板）。"""
    rng = random.Random(uuid.uuid4().int)
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720">']
    corners = [(95, 95), (1185, 95), (1185, 625), (95, 625)]
    for cx, cy in corners:
        for _ in range(rng.randint(4, 7)):
            dx = rng.randint(-75, 75)
            dy = rng.randint(-55, 55)
            scale = rng.uniform(0.45, 1.12)
            angle = rng.uniform(-70, 70)
            opacity = rng.uniform(0.4, 0.85)
            parts.append('<g transform="translate(%d %d) rotate(%.1f) scale(%.2f)" fill="#000" opacity="%.2f"><path d="M0 0 C 22 -20 52 -20 74 0 C 52 20 22 20 0 0 Z"/></g>' % (int(cx + dx), int(cy + dy), angle, scale, opacity))
        parts.append('<path d="M%d %d C %d %d %d %d %d %d" fill="none" stroke="#000" stroke-width="3" stroke-linecap="round" opacity="%.2f"/>' % (
            int(cx + rng.randint(-120, 120)), int(cy + rng.randint(-60, 60)),
            int(cx + rng.randint(-60, 60)), int(cy + rng.randint(-90, -20)),
            int(cx + rng.randint(20, 100)), int(cy + rng.randint(10, 70)),
            int(cx + rng.randint(-150, 150)), int(cy + rng.randint(40, 90)), rng.uniform(0.35, 0.65)))
    for _ in range(rng.randint(6, 12)):
        side = rng.choice((0, 1))
        x = rng.randint(25, 230) if side == 0 else rng.randint(1050, 1255)
        y = rng.randint(120, 610)
        parts.append('<circle cx="%d" cy="%d" r="%d" fill="#000" opacity="%.2f"/>' % (x, y, rng.randint(3, 9), rng.uniform(0.4, 0.75)))
    parts.append("</svg>")
    return "".join(parts)


def _courseware_bg_from_model(settings: Settings | None, state: dict) -> tuple[str, str]:
    """每次生成独立创作一张背景 SVG；模型不可用或输出非法时回退到随机构图。"""
    if settings is not None:
        prompt = _courseware_bg_prompt(state)
        system = "你是课件背景视觉设计助手，只输出一张离线可用的单色矢量背景 SVG，不解释。"
        message = prompt
        for attempt in range(2):
            try:
                raw = _llm_text(settings, system, message, 2600)
            except Exception:
                raw = ""
            ok, payload = _valid_courseware_bg_svg(raw)
            if ok:
                return payload, "ai"
            if raw and attempt == 0:
                message = prompt + "\n\n上一次输出不合格：" + str(payload)[:160] + "。请重新输出完整 SVG，只输出 SVG 代码。"
    return _fallback_bg_svg(state), "fallback"

def _courseware_preset_choices(meta: dict) -> tuple[str, ...]:
    """技能 design-systems 只要求低年级避开 editorial/noir、高年级避开 bloom；其余交由模型按内容气质选择，工作台不按学科再缩小范围。"""
    stage = _courseware_stage(meta)
    allowed = [
        item for item in COURSEWARE_PRESETS
        if not (stage == "low" and item in ("editorial", "noir"))
        and not (stage == "high" and item == "bloom")
    ]
    default = _default_courseware_preset(meta)
    if default not in allowed:
        default = allowed[0] if allowed else "studio"
    ordered = [default] + [item for item in allowed if item != default]
    return tuple(ordered) if ordered else ("studio",)


def _courseware_prompt(state: dict) -> str:
    meta = state.get("meta") or {}
    kind = _courseware_kind(meta)
    preset_choices = "、".join(_courseware_preset_choices(meta))
    lines = [
        "课题：" + str(meta.get("topic") or ""),
        "学段年级：" + str(meta.get("grade") or ""),
        "学科：" + str(meta.get("subject") or ""),
        "课型（skill kind）：%s（%s）" % (kind, COURSEWARE_KIND_LABELS.get(kind, "")),
        "课时：" + str(meta.get("duration_min") or 45) + " 分钟",
        "文章类型（文体）：" + str(meta.get("course_type") or ""),
        "课型规范：" + COURSEWARE_KIND_HINTS.get(kind, ""),
        "课前预设：\n" + _preset_summary(state),
        "把下面已定稿的各环节改写成课件页（不要重新设计教学流程，只做呈现；教学内容取自下面的定稿）：",
    ]
    for section in state.get("sections") or []:
        name = str(section.get("name") or "")
        if name in ("基本信息", "教学反思", "参考来源"):
            continue
        draft = section.get("draft") or {}
        blocks = draft.get("blocks") or []
        text = "\n".join(str(block.get("text") or "").strip() for block in blocks if str(block.get("text") or "").strip())
        if not text:
            text = str(draft.get("text") or "").strip()
        if not text:
            continue
        lines.append("【" + (name or ("第 %s 节" % section.get("id"))) + "】")
        lines.append(text[:2400])
    stage = _courseware_stage(meta)
    body_limit = {"low": 34, "mid": 60, "high": 80}.get(stage, 60)
    suggest_body = max(24, body_limit - 6)

    demo_every = {"lesson": 6, "exercise": 8, "review": 8, "micro": 4}.get(kind, 0)
    suggest_demo = max(1, round(12 / float(demo_every))) if demo_every else 0
    page_hint = {"lesson": "8–26 页（常用 14–18 页，16 页左右）", "exercise": "5–24 页", "review": "5–22 页", "micro": "3–12 页", "card": "1–4 页"}.get(kind, "按技能课型页数区间")
    timeline_rule = ("新授课至少 " + str(suggest_demo) + " 页做过程演示（页数÷6 四舍五入，至少 1 页）；") if kind == "lesson" else (("过程演示至少 " + str(suggest_demo) + " 页；") if suggest_demo else "")
    lines.append(
        "输出要求（硬约束，构建与质检脚本逐条校验；写前先按下方清单逐页核对）：\n"
        "0. 第一行只输出风格包：PRESET: <" + preset_choices + ">（只能从这些里选；风格包只决定配色/底纹气质，不是课文图片）。\n"
        "1. 先列页面清单（第N页｜版式｜互动类型或无｜是否data-timeline｜预计正文字数），核对无误后再输出可选的 <style>…</style> 和若干 <section class=\"sl\" data-layout=\"版式\" data-title=\"页标题\" data-duration=\"1–9 整数\" data-notes=\"讲稿 40–120 字\">…</section>。\n"
        "2. 每页必须有 <header class=\"hd\"> 和唯一一个 <div class=\"bd 版式\">，版式类必须与 data-layout 完全一致（只能出现一个版式类）；封面/结束页 header 只放 .kicker、标题用 h1，其余页 h2 写在 header。\n"
        "3. 页数取 " + page_hint + "；每页 data-duration 1–9 分钟，全篇相加等于课时（当前 " + str(meta.get("duration_min") or 45) + " 分钟，必须在课型时长区间内）；正文每页不超过 " + str(body_limit) + " 字（建议 " + str(suggest_body) + " 字以内，写完逐页数 .bd 可见文字）；版式只用 c/lr/host/rhost/tb/bt/rows2/cards3/cards4/quad，全篇至少 4 种且相邻两页不得相同（可按 c→lr→cards3→host→rows2→quad→bt→cards4→rhost→tb 轮换）。\n"
        "4. " + timeline_rule + "过程演示写在 .bd 上：<div class=\"bd host\" data-timeline=\"3\">…<p class=\"tl-step\">0 / 3</p></div>，配 --s1…--s3 样式；data-steps 需配 data-step-next 按钮。\n"
        "5. 互动按技能 references/interactions.md 的五件套（data-pick 配 data-fb/data-submit/[data-feedback]、data-toggle=\"id\" 配 hidden 的 id 元素、data-timer-btn 配 section data-timer、data-roll-call、data-steps）与 references/teaching-patterns.md 的学段互动频率设计（低年级每 2 页约 1 次、中年级每 2–3 页约 1 次、高年级每 3 页约 1 次）；练习/判断/出口题页按技能要求给可揭示或可选择的答案，错误选项写引导反馈。\n"
        "6. 每页一个结论 + 一个服务内容的视觉锚点：用 .wordcard/.card/.mini/.bar/.pie/.sq/.numline/.frac/.tl/.flow 等并配可读文字；禁止用无文字说明的渐变圆、色块或 .obj 冒充课文景物（如菊花、秋天），不要为凑道具放装饰；主题背景插画由系统按本课内容独立生成并铺在底层，页面里不要写背景、图片或外链。\n"
        "7. 不用 <script>、onclick、外链、<img>、<iframe>；不写「按 →」「点击下一页」等操作说明。\n"
    )
    return "\n".join(lines)


def _normalize_courseware_durations(fragment: str, kind: str, duration_min: int) -> str:
    """按课型总时长区间与课时归一化每页 data-duration（保持每页 1–9 的整数，合计等于课时）。"""
    lo, hi = COURSEWARE_KIND_TOTAL_RANGES.get(kind, (25, 50))
    sections = re.findall(r"<section\b.*?</section>", fragment, re.S)
    if not sections:
        return fragment
    durations: list[int] = []
    for section in sections:
        head = section[:section.find(">") + 1]
        match = re.search(r'data-duration="(\d+)"', head)
        durations.append(int(match.group(1)) if match else 1)
    target = int(duration_min or 45)
    target = max(lo, min(hi, target))
    target = max(len(sections), min(9 * len(sections), target))
    current = sum(durations) or len(durations)
    if current != target:
        scaled = [max(1, min(9, int(round(value * target / float(current))))) for value in durations]
        diff = target - sum(scaled)
        index = 0
        guard = 20 * len(scaled) + 40
        while diff != 0 and guard > 0:
            slot = index % len(scaled)
            if diff > 0 and scaled[slot] < 9:
                scaled[slot] += 1
                diff -= 1
            elif diff < 0 and scaled[slot] > 1:
                scaled[slot] -= 1
                diff += 1
            index += 1
            guard -= 1
        durations = scaled
    out = fragment
    for section, minutes in zip(sections, durations):
        updated = re.sub(r'data-duration="\d+"', 'data-duration="%d"' % minutes, section, count=1)
        out = out.replace(section, updated, 1)
    return out


def _parse_courseware_output(text: str) -> tuple[str, str, str]:
    """从模型回复解析 PRESET 行与课件片段：返回 (preset, fragment, error)。"""
    raw = str(text or "").strip()
    preset = ""
    match = re.search(r"(?im)^\s*(?:PRESET|风格包)\s*[:：]\s*([a-zA-Z]+)\s*$", raw)
    if match:
        candidate = match.group(1).strip().lower()
        if candidate in COURSEWARE_PRESETS:
            preset = candidate
        raw = (raw[:match.start()] + raw[match.end():]).strip()
    start = raw.find("<section")
    end = raw.rfind("</section>")
    if start < 0 or end < start:
        return preset, "", "没有返回 <section> 页面"
    styles = re.findall(r"<style\b[^>]*>.*?</style>", raw[:start], re.S | re.I)
    fragment = ("\n".join(styles).strip() + "\n" if styles else "") + raw[start:end + len("</section>")]
    return preset, fragment, ""


def _pptx_matches_html(pptx_path: Path, html_path: Path) -> tuple[bool, str]:
    """验收 PPTX 是否这份 HTML 的完整拓印：页数一致、每页有整页图、每页有讲稿。

    以前只看"文件存在且非空"，于是一份旧占位 PPTX 会被当成本次产物交给教师；
    现在按页数与图片逐项核对，不合格就判定不可用。
    """
    try:
        expected = len(re.findall(r'<section class="sl', html_path.read_text(encoding="utf-8")))
    except OSError:
        return False, "读不到 HTML 母版"
    try:
        from pptx import Presentation
        from pptx.enum.shapes import MSO_SHAPE_TYPE
    except Exception:
        # 环境里没有 python-pptx 时不做否决，至少校验文件存在与非空。
        return (pptx_path.is_file() and pptx_path.stat().st_size > 0), ""
    try:
        slides = list(Presentation(str(pptx_path)).slides)
    except Exception as exc:
        return False, "导出文件无法解析（" + type(exc).__name__ + "）"
    if not slides:
        return False, "导出文件没有页面"
    if expected and len(slides) < expected:
        # 导出脚本会为带「看答案/选择」按钮的页面追加答案页（默认开），所以 PPTX 页数 ≥ HTML 页数。
        return False, "页数不足（HTML %d 页，PPTX %d 页）" % (expected, len(slides))
    pictures = 0
    notes = 0
    for slide in slides:
        if any(getattr(shape, "shape_type", None) == MSO_SHAPE_TYPE.PICTURE for shape in slide.shapes):
            pictures += 1
        try:
            if slide.has_notes_slide and (slide.notes_slide.notes_text_frame.text or "").strip():
                notes += 1
        except Exception:
            pass
    if pictures < len(slides):
        return False, "有 %d 页没有整页图" % (len(slides) - pictures)
    if notes < len(slides):
        return False, "有 %d 页没有讲稿" % (len(slides) - notes)
    return True, ""


def _export_courseware_pptx(assets: Path, html_path: Path) -> tuple[Path | None, str]:
    """HTML 是母版，PPTX 是一次性拓印：调技能自带的 export_pptx.py 截图成片。

    导出前先删同名旧文件，导出后逐项验收；不通过就删掉半成品并带回原因，
    调用方只交 HTML——绝不再把上一次/占位文件当成本次产物。
    """
    if os.environ.get("EDU_COURSEWARE_PPTX", "").strip().lower() in ("off", "0", "false"):
        return None, ""
    script = assets.parent / "scripts" / "export_pptx.py"
    if not script.is_file():
        return None, "缺少 export_pptx.py"
    out = html_path.with_suffix(".pptx")
    if out.exists():
        try:
            out.unlink()
        except OSError:
            return None, "旧 PPTX 无法覆盖"
    done = None
    try:
        done = subprocess.run([sys.executable, str(script), str(html_path), "--out", str(out)],
                              capture_output=True, timeout=420, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        return None, "导出中断（" + type(exc).__name__ + "）"
    if not out.is_file() or out.stat().st_size == 0:
        tail = ""
        if done is not None and done.stderr:
            tail = done.stderr[-160:].decode("utf-8", "replace").strip().replace(chr(10), " ")
        return None, "导出没有产出文件" + (("：" + tail) if tail else "")
    ok, reason = _pptx_matches_html(out, html_path)
    if not ok:
        try:
            out.unlink()
        except OSError:
            pass
        return None, reason
    return out, ""

def _run_courseware_script(script: Path, args: list[str], timeout: int = 180) -> tuple[int, str]:
    """运行技能自带脚本，返回 (退出码, 合并输出)；不抛异常，交给调用方决定重试或降级。"""
    if not script.is_file():
        return -1, "缺少脚本：" + script.name
    try:
        done = subprocess.run(
            [sys.executable, str(script)] + args,
            capture_output=True, timeout=timeout, check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return -1, "运行中断（" + type(exc).__name__ + "）"
    chunks = []
    for stream in (done.stdout, done.stderr):
        if stream:
            chunks.append(stream.decode("utf-8", "replace"))
    output = "\n".join(chunk.strip() for chunk in chunks if chunk and chunk.strip())
    return int(done.returncode or 0), output


def _script_feedback(code: int, output: str, fallback: str) -> str:
    text = str(output or "").strip()
    if len(text) > 700:
        text = text[-700:]
    return (fallback + "：" + text) if text else fallback


def _build_courseware(settings: Settings, state: dict, assets: Path, temp_html: Path, bg_svg: str = "") -> tuple[str, str, str, str]:
    """生成片段并跑技能脚本（build_deck → qa_deck → qa_render），不合格带原因重试。

    返回 (html_path, preset, kind, stage)；全部尝试失败抛 BadRequest。
    """
    meta = state.get("meta") or {}
    kind = _courseware_kind(meta)
    stage = _courseware_stage(meta)
    system = _courseware_system()
    base_prompt = _courseware_prompt(state)
    retry_note = ""
    scripts = assets.parent / "scripts"
    fragment_path = temp_html.with_suffix(".fragment.html")
    bg_path = temp_html.with_suffix(".bg.svg")
    bg_svg = bg_svg or _fallback_bg_svg(state)
    bg_path.write_text(bg_svg, encoding="utf-8")
    title = str(meta.get("topic") or "课件")
    subject = str(meta.get("subject") or "")
    grade = str(meta.get("grade") or "")
    last = ""
    history: list[str] = []
    try:
        for attempt in range(6):
            last = ""
            raw = _llm_text(settings, system, base_prompt + retry_note, 8000)
            preset, fragment, parse_error = _parse_courseware_output(raw)
            preset_choices = _courseware_preset_choices(meta)
            preset = preset if preset in preset_choices else preset_choices[0]
            if not fragment:
                last = parse_error or "没有返回 <section> 页面"
            else:
                ok, reason = _slides_valid(fragment, kind)
                if ok:
                    reason = _courseware_precheck_issues(fragment, kind, stage)
                    ok = not reason
                if not ok:
                    last = reason
                else:
                    fragment = _normalize_courseware_durations(fragment, kind, int(meta.get("duration_min") or 45))
                    fragment_path.write_text(fragment, encoding="utf-8")
                    if temp_html.exists():
                        try:
                            temp_html.unlink()
                        except OSError:
                            pass
                    build_args = [
                        str(fragment_path), "--title", title, "--subject", subject, "--grade", grade,
                        "--preset", preset, "--stage", stage, "--kind", kind, "--bg-svg", str(bg_path),
                        "--out", str(temp_html), "--assets", str(assets),
                    ]
                    code, output = _run_courseware_script(scripts / "build_deck.py", build_args, timeout=90)
                    if code != 0 or not temp_html.is_file() or temp_html.stat().st_size == 0:
                        last = _script_feedback(code, output, "课件构建未通过")
                    else:
                        code, output = _run_courseware_script(
                            scripts / "qa_deck.py", [str(temp_html), "--stage", stage, "--kind", kind], timeout=90)
                        if code != 0:
                            last = _script_feedback(code, output, "课件结构质检未通过")
                        else:
                            render_code, render_output = 0, ""
                            if os.environ.get("EDU_COURSEWARE_RENDER_QA", "").strip().lower() not in ("off", "0", "false"):
                                render_code, render_output = _run_courseware_script(
                                    scripts / "qa_render.py", [str(temp_html)], timeout=180)
                            if render_code == 3 and "找不到 Edge/Chrome" in render_output:
                                render_code = 0
                            if render_code != 0:
                                last = _script_feedback(render_code, render_output, "课件浏览器质检未通过")
                            else:
                                return str(temp_html), preset, kind, stage
            if last:
                history.append(last)
            if attempt + 1 < 6:
                retry_note = ("\n\n上一次输出不合格：" + last + "。请只修改不合格项，其余内容与版式保持不变，重新输出完整片段（保留 PRESET 行），不要解释。\n" 
                             "修正提示：练习/出口题页按技能给可揭示或可选择的答案（data-toggle 配 hidden 的 id 元素，或 data-pick 配 data-fb/data-submit/[data-feedback]）；过程演示不足就给难点页的 .bd 补 data-timeline=\"3\" 并配 .tl-step 和 --s1…--s3 样式；请逐条对照技能硬约束修正，写前先核对页数、data-timeline 处数、版式和时长。")
    finally:
        for cleanup_path in (fragment_path, bg_path):
            if cleanup_path.exists():
                try:
                    cleanup_path.unlink()
                except OSError:
                    pass
    detail = "；".join(history[-3:]) if history else last
    raise BadRequest("模型没有返回合规课件页面（" + detail + "），请重试", code="courseware_empty")


def generate_courseware(db: Database, settings: Settings | None, documents_dir: Path, lesson_id: str) -> tuple[dict, Path]:
    """课件：调模型 + 技能构建/质检流水线，产出可离线放映的 HTML 与配套 PPTX。"""
    state = load_lesson(db, lesson_id)
    meta = state.get("meta") or {}
    if settings is not None and not state.get("generating"):
        if _fill_missing_drafts(settings, state, db):
            _persist(db, state)
    assets = _courseware_skill_dir()
    if assets is None:
        raise BadRequest("缺少课件技能资源（primary-html-courseware/assets）", code="courseware_assets_missing")
    if settings is None:
        raise BadRequest(MODEL_UNAVAILABLE_MESSAGE, code="model_unavailable")
    if state.get("generating"):
        raise Conflict("正在生成课件，请稍候", code="already_generating")
    # 生成期间清空旧产物并打标记：前端不再显示上次/半成品文件
    state["generating"] = True
    state["generating_at"] = now_iso()
    state["output"] = {}
    _persist(db, state)
    out_dir = Path(documents_dir) / "lesson-cocreate"
    out_dir.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^\w\u4e00-\u9fff-]+", "_", str(meta.get("topic") or ""))[:40] or "lesson"
    path = out_dir / ("《" + safe + "》课件.html")
    temp_html = out_dir / ("《" + safe + "》课件.part.html")
    if temp_html.exists():
        try:
            temp_html.unlink()
        except OSError:
            pass
    bg_svg, bg_source = _courseware_bg_from_model(settings, state)
    try:
        built_html, preset, kind, stage = _build_courseware(settings, state, assets, temp_html, bg_svg=bg_svg)
        os.replace(built_html, path)
    except BadRequest:
        if temp_html.exists():
            try:
                temp_html.unlink()
            except OSError:
                pass
        state["generating"] = False
        state.pop("generating_at", None)
        _persist(db, state)
        raise
    except Exception as failure:
        if temp_html.exists():
            try:
                temp_html.unlink()
            except OSError:
                pass
        state["generating"] = False
        state.pop("generating_at", None)
        _persist(db, state)
        # 把真实原因（异常类型+消息）带出去，别让前端只看到笼统的「生成失败」
        raise BadRequest("课件生成失败：" + type(failure).__name__ + "：" + str(failure)[:160], code="courseware_failed") from None
    pptx_path, pptx_note = _export_courseware_pptx(assets, path)
    state["status"] = "done"
    state["generating"] = False
    state.pop("generating_at", None)
    if pptx_path is not None:
        state["output"] = {"filename": pptx_path.name, "path": str(pptx_path), "kind": "pptx", "generated_at": now_iso(),
                           "html_filename": path.name, "html_path": str(path),
                           "pptx_filename": pptx_path.name, "pptx_path": str(pptx_path),
                           "pptx_note": "", "preset": preset, "kind_detail": kind, "stage": stage, "bg_source": bg_source,
                           "checks_failed": [], "override": False}
        _append_event(state, "pptx_generated", {"file": pptx_path.name, "html": path.name, "preset": preset})
    else:
        state["output"] = {"filename": path.name, "path": str(path), "kind": "html", "generated_at": now_iso(),
                           "html_filename": path.name, "html_path": str(path),
                           "pptx_filename": "",
                           "pptx_note": pptx_note or "课件以网页交付，用浏览器打开即可放映",
                           "preset": preset, "kind_detail": kind, "stage": stage, "bg_source": bg_source,
                           "checks_failed": [], "override": False}
        _append_event(state, "html_generated", {"file": path.name, "preset": preset})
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


def _file_types(state: dict) -> list[str]:
    """最近备课的文件类型：教案（docx）与课件（pptx / HTML / courseware 成品）。"""
    kinds: set[str] = set()
    meta = state.get("meta") or {}
    declared = str(meta.get("file_type") or "").strip()
    output = state.get("output") or {}
    if output:
        name = str(output.get("filename") or output.get("path") or "").lower()
        kind = str(output.get("kind") or "").lower()
        if "pptx" in name or "html" in name or kind in ("pptx", "courseware", "课件", "html"):
            kinds.add("课件")
        elif "docx" in name or kind in ("docx", "lesson", "教案") or not (name or kind):
            kinds.add("教案")
    for item in state.get("files") or []:
        if not isinstance(item, dict):
            continue
        name = str(item.get("filename") or item.get("path") or item.get("name") or "").lower()
        kind = str(item.get("kind") or "").lower()
        if "pptx" in name or "html" in name or kind in ("pptx", "courseware", "课件", "html"):
            kinds.add("课件")
        elif "docx" in name or kind in ("docx", "lesson", "教案"):
            kinds.add("教案")
    for key in ("courseware", "courseware_output", "courseware_files", "slides", "slide_output"):
        value = state.get(key)
        if (isinstance(value, dict) and value) or (isinstance(value, list) and value):
            kinds.add("课件")
    # 课件成品通常是会话交付的 HTML，未必登记在 output 里：有产物时按备课类型补一条
    produced = bool(output) or bool(state.get("files")) or "课件" in kinds
    if produced and declared in ("幻灯片", "课件", "pptx", "courseware"):
        kinds.add("课件")
    # 一份产物只归一类：有课件成品就只标课件，避免同一份既算教案又算课件
    if "课件" in kinds:
        return ["课件"]
    if kinds:
        return ["教案"]
    return []


def _output_generated_at(state: dict) -> str:
    """卡牌显示的时间：产物文件的生成日期；其他编辑不改它，未生成文件返回空。"""
    output = state.get("output") or {}
    generated_at = str(output.get("generated_at") or "")
    if generated_at:
        return generated_at
    path_value = str(output.get("path") or "")
    if not path_value:
        return ""
    try:
        return datetime.fromtimestamp(Path(path_value).stat().st_mtime, tz=timezone.utc).isoformat(timespec="seconds")
    except OSError:
        return ""


def list_lessons(db: Database, limit: int = 30) -> list[dict]:
    rows = db.query("SELECT id, topic, subject, grade, status, revision, created_at, updated_at, payload FROM lesson_cocreate ORDER BY updated_at DESC LIMIT ?", (limit,))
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
        item["file_types"] = _file_types(state)
        item["output_generated_at"] = _output_generated_at(state)
        items.append(item)
    return items
