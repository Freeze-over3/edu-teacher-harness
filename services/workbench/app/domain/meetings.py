"""会议记录：本机存储的会议纪要与待办。

三条规则：

- 标题与纪要必填，缺了回 400 + 稳定错误码（``missing_title`` / ``missing_minutes``）；
- 待办是 JSON 数组 ``[{text, owner, due}]``，每项 ``text`` 必填（``bad_action``），
  不建第二张表：待办只随会议整体读写，没有跨会议的查询需求；
- 会议记录属于本机数据：这里不调用任何网络或中心接口，写操作只落本地审计。
  审计里只留标题、时间与待办条数——纪要和参会人姓名不进待上报队列。

``held_at`` 缺省为教师本地的"今天"（按 ``Settings.timezone``），存成 ``YYYY-MM-DD``，
列表因此可以直接按字符串倒序排出"最新在前"。
"""

from __future__ import annotations

import calendar
import json
import re
import uuid
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from app.core.clock import now
from app.core.db import Database
from app.core.errors import BadRequest, NotFound
from app.domain import audit
from app.domain.teaching import workflow

MAX_TITLE = 120
MAX_PARTICIPANTS = 200
MAX_SUMMARY = 500
MAX_MINUTES = 20000
MAX_ACTION_TEXT = 300
MAX_ACTION_OWNER = 40
MAX_ACTION_DUE = 40
MAX_ACTIONS = 50
MAX_LIMIT = 200

DEFAULT_TIMEZONE = "Asia/Shanghai"

MEETING_TEMPLATES: dict[str, dict] = {
    "safety_training": {
        "label": "安全培训",
        "sections": ["培训要求", "风险与操作要点", "责任分工", "整改或演练时限"],
        "emphasis": "强调安全要求、风险点、责任到人和完成时限。",
    },
    "research": {
        "label": "教学研讨",
        "sections": ["研讨主题与目标", "教学问题与共识", "课堂实施建议", "后续教研任务"],
        "emphasis": "强调教学目标、课堂问题、形成的共识和后续教研动作。",
    },
    "general": {
        "label": "常规会议",
        "sections": ["会议议题", "形成的决定", "待办与责任人", "下次会议"],
        "emphasis": "强调议题、决定、待办与下次会议安排。",
    },
}


def meeting_template(meeting_type: str) -> dict:
    key = meeting_type if meeting_type in MEETING_TEMPLATES else "general"
    data = MEETING_TEMPLATES[key]
    return {"type": key, "label": data["label"], "sections": list(data["sections"]), "emphasis": data["emphasis"]}



# ---- 读 ----


def list_meetings(db: Database, *, limit: int = 50) -> list[dict]:
    """列表只带摘要字段：纪要和待办正文留给 ``get_meeting``。"""
    rows = db.query(
        """SELECT id, title, held_at, participants, actions, meeting_type, created_at
             FROM meetings
            ORDER BY held_at DESC, created_at DESC
            LIMIT ?""",
        (max(1, min(int(limit), MAX_LIMIT)),),
    )
    return [
        {
            "id": str(row["id"]),
            "title": str(row["title"]),
            "held_at": str(row["held_at"]),
            "participants": str(row["participants"]),
            "meeting_type": str(row.get("meeting_type") or "general"),
            "action_count": len(_load_actions(row["actions"])),
            "created_at": str(row["created_at"]),
        }
        for row in rows
    ]


def get_meeting(db: Database, meeting_id: str) -> dict:
    return _meeting_view(_meeting_row(db, meeting_id))


# ---- 写 ----


def create_meeting(
    db: Database,
    *,
    title: str,
    minutes: str,
    held_at: str = "",
    meeting_type: str = "",
    participants: str = "",
    summary: str = "",
    summary_points: list | None = None,
    point_due: dict | None = None,
    source_record_id: str = "",
    actions: list | None = None,
    today: date | None = None,
    timezone: str = DEFAULT_TIMEZONE,
) -> dict:
    clean_title = _required_text(title, "会议标题", MAX_TITLE, code="missing_title")
    clean_minutes = _required_text(minutes, "会议纪要", MAX_MINUTES, code="missing_minutes")
    clean_held = _clean_held_at(held_at, today=today, timezone=timezone)
    clean_participants = _optional_text(participants, "参会人", MAX_PARTICIPANTS)
    clean_summary = _optional_text(summary, "摘要", MAX_SUMMARY)
    clean_type = _classify_meeting(meeting_type, clean_title, clean_minutes)
    clean_points = _load_points(_dump_points(summary_points))
    if not clean_points:
        clean_points = _template_points(clean_type, clean_minutes)
    clean_due = _clean_point_due(point_due)
    for point in clean_points:
        if point in clean_due:
            continue
        inferred = _infer_point_due(point, clean_held)
        if inferred:
            clean_due[point] = inferred
    clean_actions = _clean_actions(actions)
    for item in clean_actions:
        if not item.get("due"):
            item["due"] = clean_due.get(item["text"], "")
    clean_actions = _sync_action_todos(db, clean_actions)

    meeting_id = uuid.uuid4().hex
    stamp = _stamp()
    db.execute(
        """INSERT INTO meetings
               (id, title, held_at, participants, summary, summary_points, point_due, source_record_id, meeting_type, minutes, actions, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            meeting_id,
            clean_title,
            clean_held,
            clean_participants,
            clean_summary,
            _dump_points(clean_points),
            _dump_point_due(clean_due),
            str(source_record_id or "")[:120],
            clean_type,
            clean_minutes,
            _dump_actions(clean_actions),
            stamp,
            stamp,
        ),
    )
    audit.record(
        db,
        action="meeting.saved",
        subject=meeting_id,
        detail={
            "title": clean_title,
            "held_at": clean_held,
            "action_count": len(clean_actions),
        },
    )
    return get_meeting(db, meeting_id)


def update_meeting(
    db: Database,
    meeting_id: str,
    *,
    title: str | None = None,
    held_at: str | None = None,
    meeting_type: str | None = None,
    participants: str | None = None,
    summary: str | None = None,
    summary_points: list | None = None,
    point_due: dict | None = None,
    minutes: str | None = None,
    actions: list | None = None,
    today: date | None = None,
    timezone: str = DEFAULT_TIMEZONE,
) -> dict:
    """只改传进来的字段；一个字段都没传就原样返回，不制造一次空更新。"""
    row = _meeting_row(db, meeting_id)

    fields: list[str] = []
    params: list[object] = []
    changed: list[str] = []

    if title is not None:
        fields.append("title = ?")
        params.append(_required_text(title, "会议标题", MAX_TITLE, code="missing_title"))
        changed.append("title")
    if held_at is not None:
        fields.append("held_at = ?")
        params.append(_clean_held_at(held_at, today=today, timezone=timezone))
        changed.append("held_at")
    if participants is not None:
        fields.append("participants = ?")
        params.append(_optional_text(participants, "参会人", MAX_PARTICIPANTS))
        changed.append("participants")
    if summary is not None:
        fields.append("summary = ?")
        params.append(_optional_text(summary, "摘要", MAX_SUMMARY))
        changed.append("summary")
    if minutes is not None:
        fields.append("minutes = ?")
        params.append(_required_text(minutes, "会议纪要", MAX_MINUTES, code="missing_minutes"))
        changed.append("minutes")
    if meeting_type is not None:
        fields.append("meeting_type = ?")
        # 只传 meeting_type 时按这条会议真实的标题与纪要分类，别拿空串判成 general。
        base_title = str(title) if title is not None else str(row["title"])
        base_minutes = str(minutes) if minutes is not None else str(row["minutes"])
        params.append(_classify_meeting(meeting_type, base_title, base_minutes))
        changed.append("meeting_type")
    if summary_points is not None:
        next_points = _load_points(_dump_points(summary_points))
        fields.append("summary_points = ?")
        params.append(_dump_points(next_points))
        changed.append("summary_points")
        if point_due is None:
            # 改过的要点按新文本重新推断；已删掉/改名的要点不再保留旧的截止日期
            existing_due = _load_point_due(row.get("point_due"))
            next_due = {point: existing_due[point] for point in next_points if point in existing_due}
            for point in next_points:
                if point in next_due:
                    continue
                inferred = _infer_point_due(point, str(row["held_at"]))
                if inferred:
                    next_due[point] = inferred
            if next_due != existing_due:
                fields.append("point_due = ?")
                params.append(_dump_point_due(next_due))
                changed.append("point_due")
    if point_due is not None:
        fields.append("point_due = ?")
        params.append(_dump_point_due(_clean_point_due(point_due)))
        changed.append("point_due")
    if actions is not None:
        clean_actions = _clean_actions(actions)
        stored_due = _load_point_due(row.get("point_due"))
        for item in clean_actions:
            if not item.get("due"):
                item["due"] = stored_due.get(item["text"], "")
        old_todos = {str(item.get("todo_id") or "") for item in _load_actions(row["actions"])}
        clean_actions = _sync_action_todos(db, clean_actions)
        new_todos = {str(item.get("todo_id") or "") for item in clean_actions}
        # 被删掉的待办要归档，否则待办列表里留着孤儿。
        for todo_id in old_todos - new_todos:
            if not todo_id:
                continue
            try:
                workflow.archive_todo(db, todo_id)
            except NotFound:
                pass
        fields.append("actions = ?")
        params.append(_dump_actions(clean_actions))
        changed.append("actions")

    if not fields:
        return get_meeting(db, meeting_id)

    fields.append("updated_at = ?")
    params.extend([_stamp(), meeting_id])
    db.execute(f"UPDATE meetings SET {', '.join(fields)} WHERE id = ?", params)
    audit.record(
        db,
        action="meeting.updated",
        subject=meeting_id,
        detail={"fields": changed},
    )
    return get_meeting(db, meeting_id)


def delete_meeting(db: Database, meeting_id: str) -> dict:
    """真删除本机会议；从它生成的待办归档，录音服务原记录不动。"""
    row = _meeting_row(db, meeting_id)
    for item in _load_actions(row["actions"]):
        todo_id = str(item.get("todo_id") or "")
        if todo_id:
            try:
                workflow.archive_todo(db, todo_id)
            except NotFound:
                pass
    db.execute("DELETE FROM meetings WHERE id = ?", (meeting_id,))
    audit.record(
        db,
        action="meeting.deleted",
        subject=meeting_id,
        detail={"title": str(row["title"]), "held_at": str(row["held_at"])},
    )
    return {"id": meeting_id, "deleted": True}


# ---- 内部 ----


def _meeting_row(db: Database, meeting_id: str) -> dict:
    row = db.query_one("SELECT * FROM meetings WHERE id = ?", (meeting_id,))
    if row is None:
        raise NotFound("会议记录")
    return dict(row)


def suggest_title(minutes: str, *, summary: str = "", held_at: str = "", meeting_type: str = "") -> str:
    """从转写/摘要提炼短标题：日期 + 会议类型 + 关键词短语。"""
    clean_minutes = re.sub(r"^[^\n：:]{1,40}\(\d{1,2}:\d{2}(?::\d{2})?\)[:：]?\s*", "", minutes or "", flags=re.MULTILINE)
    clean_minutes = re.sub(r"\s+", " ", clean_minutes).strip()
    clean_summary = re.sub(r"\s+", " ", str(summary or "")).strip()
    source = clean_summary or clean_minutes
    phrase = ""
    if source:
        sentences = [item.strip(" ，,。；;！!？?\n\t") for item in re.split(r"[。！？!?；;\n]", source) if item.strip()]
        keywords = ("安全", "消防", "教学", "教研", "备课", "作业", "考试", "成绩", "学生", "家长", "德育", "课堂", "整改", "演练", "培训", "会议")
        sentences = [item for item in sentences if item and not re.match(r"^(大家好|各位|我们|今天|本次会议|会议开始)", item)]
        sentences.sort(key=lambda item: sum(1 for word in keywords if word in item), reverse=True)
        if sentences:
            phrase = sentences[0]
            phrase = re.sub(r"^[^：:]{1,20}[：:]", "", phrase).strip()
            phrase = phrase[:36].strip()
    return (phrase or "会议记录")[:120]


def retitle_meetings(db: Database, *, force: bool = False) -> dict:
    """给历史会议补提炼标题；默认只改旧录音文件名式标题。"""
    rows = db.query(
        "SELECT id, title, held_at, summary, minutes, meeting_type FROM meetings ORDER BY held_at DESC"
    )
    updated: list[dict] = []
    skipped = 0
    for row in rows:
        current = str(row.get("title") or "").strip()
        legacy = bool(re.search(r"^(note|call)\b", current, re.IGNORECASE)) or bool(
            re.search(r"\.[A-Za-z0-9]{2,5}$", current)
        ) or bool(re.match(r"^\d{4}-\d{2}-\d{2}\s+(安全培训|教学研讨|常规会议)[：:]", current)) or not current
        if not legacy and not force:
            skipped += 1
            continue
        title = suggest_title(
            str(row.get("minutes") or ""),
            summary=str(row.get("summary") or ""),
            held_at=str(row.get("held_at") or ""),
            meeting_type=str(row.get("meeting_type") or ""),
        )
        if not title or title == current:
            skipped += 1
            continue
        db.execute(
            "UPDATE meetings SET title = ?, updated_at = ? WHERE id = ?",
            (title[:120], _stamp(), str(row["id"])),
        )
        updated.append({"id": str(row["id"]), "from": current, "to": title})
    return {"updated": len(updated), "skipped": skipped, "items": updated}


def _meeting_view(row: dict) -> dict:
    actions = _load_actions(row["actions"])
    return {
        "id": str(row["id"]),
        "title": str(row["title"]),
        "held_at": str(row["held_at"]),
        "participants": str(row["participants"]),
        "summary": str(row["summary"]),
        "summary_points": _load_points(row.get("summary_points")),
        "point_due": _load_point_due(row.get("point_due")),
        "source_record_id": str(row.get("source_record_id") or ""),
        "meeting_type": str(row.get("meeting_type") or "general"),
        "template": meeting_template(str(row.get("meeting_type") or "general")),
        "minutes": str(row["minutes"]),
        "actions": actions,
        "action_count": len(actions),
        "created_at": str(row["created_at"]),
        "updated_at": str(row["updated_at"]),
    }


def _classify_meeting(value: str, title: str, minutes: str) -> str:
    explicit = str(value or "").strip()
    if explicit in ("safety_training", "research", "general"):
        return explicit
    text = (title + "\n" + minutes)[:4000]
    if any(word in text for word in ("安全", "消防", "应急", "培训", "演练")):
        return "safety_training"
    if any(word in text for word in ("教研", "备课", "课题", "教学", "研讨", "听课", "评课")):
        return "research"
    return "general"


def _template_points(meeting_type: str, minutes: str) -> list[str]:
    """纪要没有分点时，按会议类型给出固定侧重模板，避免所有会议一个摘要结构。"""
    sections = meeting_template(meeting_type)["sections"]
    parts = [
        re.sub(r"^\s*\d+[.、]\s*", "", part).strip()
        for part in re.split(r"[。；;\n]", minutes)
        if part.strip()
    ]
    points: list[str] = []
    for index, section in enumerate(sections):
        content = parts[index] if index < len(parts) else ""
        points.append(section + ("：" + content[:120] if content else "：待补充"))
    return points


def _load_points(value) -> list[str]:
    import json
    try:
        data = json.loads(value or "[]")
    except (TypeError, ValueError):
        return []
    return [str(item)[:300] for item in data if str(item).strip()][:30]


def _dump_points(value) -> str:
    import json
    return json.dumps([str(item)[:300] for item in (value or []) if str(item).strip()][:30], ensure_ascii=False)

WEEKDAY_INDEX = {"一": 0, "二": 1, "三": 2, "四": 3, "五": 4, "六": 5, "日": 6, "天": 6, "七": 6}


def _parse_due(value: object) -> str:
    """把各种日期写法收敛成 YYYY-MM-DD；解析不了就当没设置。"""
    text = str(value or "").strip()
    if not text:
        return ""
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).date().isoformat()
    except ValueError:
        return ""


def _clean_point_due(value: object) -> dict[str, str]:
    """要点 → 截止日期；空值表示无截止，直接丢掉这个键。"""
    if not isinstance(value, dict):
        return {}
    cleaned: dict[str, str] = {}
    for key, raw in list(value.items())[:MAX_ACTIONS * 4]:
        text = str(key or "").strip()[:MAX_ACTION_TEXT]
        if not text:
            continue
        due = _parse_due(raw)
        if due:
            cleaned[text] = due
    return cleaned


def _dump_point_due(value: dict[str, str]) -> str:
    return json.dumps(value, ensure_ascii=False)


def _load_point_due(raw: object) -> dict[str, str]:
    """坏 JSON 当作没有截止日期，不影响整页会议记录。"""
    try:
        parsed = json.loads(raw) if isinstance(raw, str) else raw
    except ValueError:
        return {}
    return _clean_point_due(parsed)


def _infer_point_due(text: str, held_at: str) -> str:
    """按要点里出现的时间词推断截止日期；推断不出就返回空（无截止）。"""
    body = str(text or "").strip()
    if not body:
        return ""
    base = _parse_due(held_at)
    try:
        base_date = date.fromisoformat(base) if base else _local_today(DEFAULT_TIMEZONE)
    except ValueError:
        base_date = _local_today(DEFAULT_TIMEZONE)
    if any(word in body for word in ("今天", "今日", "当天")):
        return base_date.isoformat()
    if any(word in body for word in ("明天", "次日")):
        return (base_date + timedelta(days=1)).isoformat()
    if "后天" in body:
        return (base_date + timedelta(days=2)).isoformat()
    if "月底" in body or "月末" in body:
        last_day = calendar.monthrange(base_date.year, base_date.month)[1]
        return date(base_date.year, base_date.month, last_day).isoformat()
    if "下月初" in body:
        return (base_date.replace(day=28) + timedelta(days=4)).replace(day=1).isoformat()
    explicit = re.search(r"(\d{1,2})\s*月\s*(\d{1,2})\s*[日号]?", body)
    if not explicit:
        # 只认「12.20」「12/20」这类日期写法：「3-4 课时」不算日期
        explicit = re.search(r"(\d{1,2})\s*[./]\s*(\d{1,2})\s*(?![\d])", body)
    if explicit:
        month, day = int(explicit.group(1)), int(explicit.group(2))
        try:
            decided = date(base_date.year, month, day)
        except ValueError:
            return ""
        # 截止日期写成过去没有意义，当作没写
        return "" if decided < base_date else decided.isoformat()
    weekday = re.search(r"(下下周|下周|本周|这周|周|星期|礼拜)\s*([一二三四五六日天七])", body)
    if weekday:
        index = WEEKDAY_INDEX.get(weekday.group(2))
        if index is None:
            return ""
        prefix = weekday.group(1)
        if prefix == "下下周":
            delta = 7 - base_date.weekday() + 7 + index
        elif prefix == "下周":
            delta = 7 - base_date.weekday() + index
        else:
            delta = (index - base_date.weekday()) % 7
        return (base_date + timedelta(days=delta)).isoformat()
    return ""


def _required_text(value: str, field: str, limit: int, *, code: str) -> str:
    clean = str(value or "").strip()
    if not clean:
        raise BadRequest(f"缺少{field}", code=code)
    return _bounded(clean, field, limit)


def _optional_text(value: str | None, field: str, limit: int) -> str:
    clean = str(value or "").strip()
    return _bounded(clean, field, limit)


def _bounded(clean: str, field: str, limit: int) -> str:
    if len(clean) > limit:
        raise BadRequest(f"{field}过长：最多 {limit} 字", code="text_too_long")
    return clean


def _clean_held_at(value: str, *, today: date | None, timezone: str) -> str:
    clean = str(value or "").strip()
    if not clean:
        return (today or _local_today(timezone)).isoformat()
    try:
        # 页面给的是 <input type="date"> 的 2026-11-12；带时间的 ISO 也接受，只取日期。
        parsed = datetime.fromisoformat(clean.replace("Z", "+00:00"))
    except ValueError:
        raise BadRequest(
            "会议时间要写成 2026-11-12（或带时间的 ISO 格式）",
            code="bad_held_at",
        ) from None
    return parsed.date().isoformat()


def _sync_action_todos(db: Database, actions: list[dict]) -> list[dict]:
    """待办落库时同步生成待办记录；已有 todo_id 的不重复创建。"""
    for item in actions:
        todo_type = _action_todo_type(item.get("category"))
        if item.get("todo_id"):
            db.execute(
                "UPDATE workflow_todos SET type = ? WHERE id = ? AND object_type = 'manual'",
                (todo_type, str(item["todo_id"]),),
            )
            continue
        try:
            todo = workflow.create_manual_todo(db, title=item["text"], type=todo_type, due_at=item.get("due") or "")
        except BadRequest:
            todo = workflow.create_manual_todo(db, title=item["text"], type=todo_type)
        item["todo_id"] = str(todo.get("id") or "")
    return actions


def _clean_category(value: object) -> str:
    key = str(value or "").strip().lower()
    return key if key in ("school", "class") else ""


def _action_todo_type(category: object) -> str:
    """会议待办分类：学校事务 / 班级事务；缺省沿用 meeting.action。"""
    key = str(category or "").strip().lower()
    if key == "school":
        return "school.meeting.action"
    if key == "class":
        return "class.meeting.action"
    return "meeting.action"


def _clean_actions(actions: list | None) -> list[dict]:
    if actions is None:
        return []
    if not isinstance(actions, list):
        raise BadRequest("待办必须是数组：每条写 {text, owner, due}", code="bad_action")
    if len(actions) > MAX_ACTIONS:
        raise BadRequest(f"待办过多：最多 {MAX_ACTIONS} 条", code="bad_action")
    cleaned: list[dict] = []
    for item in actions:
        if not isinstance(item, dict):
            raise BadRequest("每条待办都要写成 {text, owner, due}", code="bad_action")
        text = _optional_text(item.get("text"), "待办", MAX_ACTION_TEXT)
        if not text:
            raise BadRequest("待办缺少 text：写清做什么", code="bad_action")
        cleaned.append(
            {
                "text": text,
                "owner": _optional_text(item.get("owner"), "负责人", MAX_ACTION_OWNER),
                "due": _optional_text(item.get("due"), "截止时间", MAX_ACTION_DUE),
                "todo_id": _optional_text(item.get("todo_id"), "待办", 64),
                "category": _clean_category(item.get("category")),
            }
        )
    return cleaned


def _dump_actions(actions: list[dict]) -> str:
    return json.dumps(actions, ensure_ascii=False)


def _load_actions(raw: object) -> list[dict]:
    """坏 JSON 当作没有待办：一条脏行不该让整页会议记录打不开。"""
    try:
        parsed = json.loads(raw) if isinstance(raw, str) else raw
    except ValueError:
        return []
    if not isinstance(parsed, list):
        return []
    return [
        {
            "text": str(item.get("text", "")),
            "owner": str(item.get("owner", "")),
            "due": str(item.get("due", "")),
            "todo_id": str(item.get("todo_id", "")),
            "category": str(item.get("category", "")),
        }
        for item in parsed
        if isinstance(item, dict)
    ]


def _local_today(timezone: str) -> date:
    try:
        zone = ZoneInfo(timezone)
    except Exception:  # 时区配置写错时退回产品默认值，不因配置让会议记录不可用
        zone = ZoneInfo(DEFAULT_TIMEZONE)
    return datetime.now(zone).date()


def _stamp() -> str:
    """带微秒的 UTC 时间戳。

    列表按 ``held_at DESC, created_at DESC`` 排序；同一天连续保存多条会议时，
    秒级时间戳会相同，"最新在前"就退化成数据库的实现细节。这里多留微秒，
    让同一秒内的先后也能稳定区分（其余领域仍用 ``clock.now_iso``）。
    """
    return now().isoformat(timespec="microseconds")


__all__ = [
    "MAX_ACTIONS",
    "MAX_LIMIT",
    "create_meeting",
    "delete_meeting",
    "get_meeting",
    "list_meetings",
    "retitle_meetings",
    "update_meeting",
]
