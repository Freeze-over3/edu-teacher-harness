"""待办：本机版（去掉了云端的事件表与确认状态机）。

保留旧实现里真正影响教师体验的规则：

1. 同一对象同一类型只有一个开着的待办（去重键 + 部分唯一索引 + ``ON CONFLICT DO UPDATE``）；
2. 顺延不复制：未完成的行只累计 ``snooze_days``，第 3 天算逾期、第 7 天进积压；
3. 待办只在工作时间出现：周末与 18:00–7:00 攒到下一个工作日 7:30；
4. 事件类型白名单之外的请求直接报错，不静默忽略。

不保留 ``workflow_targets / transitions / confirmations``：本机页面只消费待办本身，
"确认"直接落在业务表（课程包、讲评稿）上，再由业务动作关闭对应待办。
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.core.clock import now_iso, to_iso
from app.core.db import Database
from app.core.errors import BadRequest, NotFound
from app.domain import audit


def _title_package(payload: dict) -> str:
    lesson = f" {payload['lesson']}" if payload.get("lesson") else ""
    return f"备《{payload.get('title', '未命名课程')}》{lesson}"


def _title_homework(payload: dict) -> str:
    klass = payload.get("class_name") or "本班"
    return f"讲评 {klass} {payload.get('title') or '作业'}"


def _title_school_task(payload: dict) -> str:
    deadline = f"（{payload['deadline']} 截止）" if payload.get("deadline") else ""
    return f"提交 {payload.get('title') or '学校任务'}{deadline}"


TODO_RULES: dict[str, dict] = {
    "lesson_plan.confirm_pending": {"label": "课程包待确认", "title": _title_package, "action": "打开并确认"},
    "homework.review_pending": {"label": "作业待讲评", "title": _title_homework, "action": "生成讲评稿"},
    "school.task_assigned": {"label": "学校任务派发", "title": _title_school_task, "action": "标记完成"},
}

FORBIDDEN_HINTS = ("notice", "rank", "usage", "unread", "score", "online")


# ---- 写入 ----


def emit_todo(
    db: Database,
    *,
    type: str,
    object_type: str = "",
    object_id: str = "",
    payload: dict | None = None,
    due_at: str | None = None,
    now: datetime | None = None,
    timezone: str = "Asia/Shanghai",
    defer: bool = True,
) -> dict:
    if type not in TODO_RULES:
        raise BadRequest(
            f"事件类型 {type!r} 不在白名单内；可选：{'、'.join(sorted(TODO_RULES))}",
            code="unknown_event",
        )
    if any(hint in type.lower() for hint in FORBIDDEN_HINTS):
        raise BadRequest(f"事件类型 {type!r} 属于明确排除的类别，不产生待办", code="forbidden_event")

    payload = payload or {}
    rule = TODO_RULES[type]
    title = rule["title"](payload)
    object_id = object_id or str(payload.get("id") or "")
    local_now = now or _local_now(timezone)
    due = _parse(due_at or payload.get("due_at") or "")
    deliver = next_delivery(local_now) if defer else local_now
    dedupe_key = f"{type}:{object_id}"
    event_id = uuid.uuid4().hex
    stamp = now_iso()

    with db.transaction() as conn:
        conn.execute(
            """INSERT INTO workflow_todos
                   (id, type, object_type, object_id, title, action_label,
                    due_at, deliver_at, state, dedupe_key, source_event, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'open', ?, ?, ?, ?)
               ON CONFLICT (dedupe_key) WHERE state = 'open' DO UPDATE SET
                   title = excluded.title,
                   action_label = excluded.action_label,
                   due_at = COALESCE(excluded.due_at, workflow_todos.due_at),
                   deliver_at = CASE WHEN workflow_todos.deliver_at < excluded.deliver_at
                                     THEN workflow_todos.deliver_at ELSE excluded.deliver_at END,
                   object_type = excluded.object_type,
                   object_id = excluded.object_id,
                   source_event = excluded.source_event,
                   updated_at = excluded.updated_at""",
            (
                uuid.uuid4().hex,
                type,
                object_type,
                object_id,
                title,
                rule["action"],
                to_iso(due) if due else None,
                to_iso(deliver),
                dedupe_key,
                event_id,
                stamp,
                stamp,
            ),
        )
    row = db.query_one(
        "SELECT * FROM workflow_todos WHERE dedupe_key = ? AND state = 'open'",
        (dedupe_key,),
    )
    view = _todo_view(row or {})
    audit.record(
        db,
        action="workflow.todo_emitted",
        subject=view.get("id", ""),
        detail={"type": type, "object_type": object_type, "object_id": object_id},
    )
    return view


def create_manual_todo(
    db: Database,
    *,
    title: str,
    type: str = "school.task_assigned",
    due_at: str = "",
    note: str = "",
    recurrence: str = "",
) -> dict:
    """教师自己加的待办：标题原样保留，直接可见，不套"免打扰时段"（那是给自动事件用的）。"""
    clean = (title or "").strip()
    if not clean:
        raise BadRequest("缺少待办标题", code="missing_title")
    clean_type = (type or "").strip() or "school.task_assigned"
    if any(hint in clean_type.lower() for hint in FORBIDDEN_HINTS):
        raise BadRequest(f"事件类型 {clean_type!r} 属于明确排除的类别，不产生待办", code="forbidden_event")
    due = _parse(due_at)
    if due_at and due is None:
        raise BadRequest("截止时间格式不正确", code="invalid_due_at")
    clean_recurrence = (recurrence or "").strip()
    if clean_recurrence not in ("", "daily", "weekdays", "weekly", "monthly"):
        raise BadRequest("重复周期不正确", code="invalid_recurrence")
    if clean_recurrence and due is None:
        raise BadRequest("重复待办需要先选择开始日期", code="missing_due_at")
    todo_id = uuid.uuid4().hex
    stamp = now_iso()
    db.execute(
        """INSERT INTO workflow_todos
               (id, type, object_type, object_id, title, action_label,
                due_at, deliver_at, state, dedupe_key, source_event, created_at, updated_at, recurrence)
           VALUES (?, ?, 'manual', ?, ?, '标记完成', ?, ?, 'open', ?, '', ?, ?, ?)""",
        (
            todo_id,
            clean_type,
            todo_id,
            clean[:120],
            to_iso(due) if due else None,
            stamp,
            f"{clean_type}:manual:{todo_id}",
            stamp,
            stamp,
            clean_recurrence,
        ),
    )
    audit.record(
        db,
        action="workflow.todo_created",
        subject=todo_id,
        detail={"type": clean_type, "title": clean[:120], "note": note.strip()[:200]},
    )
    return _todo_view(_get(db, todo_id))


def complete_todo(db: Database, todo_id: str) -> dict:
    row = _get(db, todo_id)
    recurrence = str(row.get("recurrence") or "")
    if recurrence:
        due = _next_occurrence(row, recurrence)
        db.execute(
            "UPDATE workflow_todos SET due_at = ?, deliver_at = ?, snooze_days = 0, updated_at = ? WHERE id = ?",
            (to_iso(due), to_iso(due), now_iso(), todo_id),
        )
        audit.record(db, action="workflow.todo_recurred", subject=todo_id, detail={"recurrence": recurrence})
        return _todo_view(_get(db, todo_id))
    return _set_state(db, todo_id, "done", touch_done=True)


def reopen_todo(db: Database, todo_id: str) -> dict:
    row = _get(db, todo_id)
    if str(row.get("state") or "") != "done":
        return _todo_view(row)
    db.execute(
        "UPDATE workflow_todos SET state = 'open', done_at = NULL, updated_at = ? WHERE id = ?",
        (now_iso(), todo_id),
    )
    audit.record(db, action="workflow.todo_reopened", subject=todo_id)
    return _todo_view(_get(db, todo_id))


def archive_todo(db: Database, todo_id: str) -> dict:
    return _set_state(db, todo_id, "archived")


def snooze_todo(db: Database, todo_id: str, *, days: int = 1) -> dict:
    row = _get(db, todo_id)
    current = _parse(str(row.get("due_at") or "")) or _local_now("Asia/Shanghai")
    deferred = current + timedelta(days=max(1, int(days)))
    db.execute(
        "UPDATE workflow_todos SET due_at = ?, updated_at = ? WHERE id = ?",
        (to_iso(deferred), now_iso(), todo_id),
    )
    audit.record(db, action="workflow.todo_snoozed", subject=todo_id, detail={"days": max(1, int(days))})
    return _todo_view(_get(db, todo_id))


def close_todos_for_object(db: Database, *, object_type: str, object_id: str) -> int:
    return db.execute(
        """UPDATE workflow_todos SET state = 'done', done_at = ?, updated_at = ?
            WHERE object_type = ? AND object_id = ? AND state = 'open'""",
        (now_iso(), now_iso(), object_type, object_id),
    )


# ---- 读取 ----


def list_todos(
    db: Database,
    *,
    limit: int | None = None,
    include_backlog: bool = False,
    include_done: bool = False,
    include_deferred: bool = False,
    now: datetime | None = None,
    timezone: str = "Asia/Shanghai",
) -> list[dict]:
    moment = now or _local_now(timezone)
    _reset_daily_todos(db, moment)
    states = ("open", "done") if include_done else ("open",)
    placeholders = ",".join("?" for _ in states)
    sql = f"""SELECT * FROM workflow_todos
               WHERE state IN ({placeholders})"""
    params: list[object] = list(states)
    if not include_deferred:
        sql += " AND deliver_at <= ?"
        params.append(to_iso(moment))
    sql += " ORDER BY CASE WHEN due_at IS NULL OR due_at = '' THEN 0 ELSE 1 END, due_at ASC, created_at ASC"
    items = [_todo_view(row) for row in db.query(sql, params)]
    if include_done:
        cutoff = to_iso(moment - timedelta(hours=24))
        items = [
            item for item in items
            if item["state"] == "open"
            or item["type"].startswith("daily.")
            or (item.get("done_at") and str(item["done_at"]) >= cutoff)
        ]
    if not include_backlog:
        items = [item for item in items if item["bucket"] != "backlog"]
    if limit:
        items = items[: max(0, int(limit))]
    return items


def _reset_daily_todos(db: Database, moment: datetime) -> None:
    """日常待办跨天重新打开：昨天划掉的保留在列表里，但新一天恢复成未完成。"""
    start = moment.replace(hour=0, minute=0, second=0, microsecond=0)
    db.execute(
        """UPDATE workflow_todos
              SET state = 'open', done_at = NULL, updated_at = ?
            WHERE state = 'done' AND type LIKE 'daily.%' AND done_at IS NOT NULL AND done_at < ?""",
        (now_iso(), to_iso(start)),
    )


def _next_occurrence(row: dict, recurrence: str) -> datetime:
    current = _parse(str(row.get("due_at") or "")) or _local_now("Asia/Shanghai")
    candidate = current
    for _ in range(400):
        if recurrence == "daily":
            candidate = candidate + timedelta(days=1)
        elif recurrence == "weekdays":
            candidate = candidate + timedelta(days=1)
            while candidate.weekday() >= 5:
                candidate = candidate + timedelta(days=1)
        elif recurrence == "weekly":
            candidate = candidate + timedelta(days=7)
        else:
            year = candidate.year + (1 if candidate.month == 12 else 0)
            month = 1 if candidate.month == 12 else candidate.month + 1
            day = min(candidate.day, _days_in_month(year, month))
            candidate = candidate.replace(year=year, month=month, day=day)
        if candidate > _local_now("Asia/Shanghai"):
            return candidate
    return candidate + timedelta(days=1)


def _days_in_month(year: int, month: int) -> int:
    if month == 12:
        nxt = date(year + 1, 1, 1)
    else:
        nxt = date(year, month + 1, 1)
    return (nxt - date(year, month, 1)).days


def next_delivery(now: datetime) -> datetime:
    """周末与 18:00–7:00 不新增可见待办，攒到下一个工作日 7:30。"""
    is_weekend = now.weekday() >= 5
    if is_weekend:
        cursor = now + timedelta(days=1)
        while cursor.weekday() >= 5:
            cursor += timedelta(days=1)
        return datetime.combine(cursor.date(), time(7, 30), tzinfo=now.tzinfo)
    if now.hour < 7:
        return datetime.combine(now.date(), time(7, 30), tzinfo=now.tzinfo)
    if now.hour >= 18:
        cursor = now + timedelta(days=1)
        while cursor.weekday() >= 5:
            cursor += timedelta(days=1)
        return datetime.combine(cursor.date(), time(7, 30), tzinfo=now.tzinfo)
    return now


def bucket_of(snooze_days: int) -> str:
    if snooze_days >= 7:
        return "backlog"
    if snooze_days >= 3:
        return "overdue"
    if snooze_days >= 1:
        return "snoozed"
    return "today"


def rollover(db: Database, *, today: date | None = None, timezone: str = "Asia/Shanghai") -> int:
    """顺延不复制：把拖了几天算进 snooze_days，而不是新建一行。"""
    local_today = today or _local_now(timezone).date()
    rows = db.query(
        """SELECT id, due_at FROM workflow_todos
            WHERE state = 'open' AND due_at IS NOT NULL"""
    )
    changed = 0
    for row in rows:
        due = _parse(str(row["due_at"]))
        if due is None:
            continue
        delta = (local_today - due.astimezone(ZoneInfo(timezone)).date()).days
        days = max(0, delta)
        current = db.query_one("SELECT snooze_days FROM workflow_todos WHERE id = ?", (row["id"],))
        if current is None or int(current["snooze_days"]) == days:
            continue
        db.execute(
            "UPDATE workflow_todos SET snooze_days = ?, updated_at = ? WHERE id = ?",
            (days, now_iso(), row["id"]),
        )
        changed += 1
    return changed


# ---- 内部 ----


def _set_state(db: Database, todo_id: str, state: str, *, touch_done: bool = False) -> dict:
    _get(db, todo_id)
    stamp = now_iso()
    done = ", done_at = ?" if touch_done else ""
    params: list[object] = [state, stamp]
    if touch_done:
        params.append(stamp)
    params.append(todo_id)
    db.execute(
        f"UPDATE workflow_todos SET state = ?, updated_at = ?{done} WHERE id = ?",
        params,
    )
    audit.record(
        db,
        action="workflow.todo_completed" if touch_done else f"workflow.todo_{state}",
        subject=todo_id,
        detail={"state": state},
    )
    return _todo_view(_get(db, todo_id))


def _get(db: Database, todo_id: str) -> dict:
    row = db.query_one("SELECT * FROM workflow_todos WHERE id = ?", (todo_id,))
    if row is None:
        raise NotFound("待办")
    return dict(row)


def _todo_view(row: dict) -> dict:
    item = {
        "id": str(row.get("id") or ""),
        "type": str(row.get("type") or ""),
        "object_type": str(row.get("object_type") or ""),
        "object_id": str(row.get("object_id") or ""),
        "title": str(row.get("title") or ""),
        "action_label": str(row.get("action_label") or ""),
        "due_at": row.get("due_at"),
        "deliver_at": str(row.get("deliver_at") or ""),
        "snooze_days": int(row.get("snooze_days") or 0),
        "state": str(row.get("state") or ""),
        "dedupe_key": str(row.get("dedupe_key") or ""),
        "source_event": str(row.get("source_event") or ""),
        "created_at": str(row.get("created_at") or ""),
        "updated_at": str(row.get("updated_at") or ""),
        "done_at": row.get("done_at"),
        "recurrence": str(row.get("recurrence") or ""),
    }
    item["bucket"] = bucket_of(item["snooze_days"])
    return item


def _parse(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace(" ", "T"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=ZoneInfo("UTC"))
    return parsed


def _local_now(timezone: str) -> datetime:
    try:
        zone = ZoneInfo(timezone)
    except Exception:
        zone = ZoneInfo("Asia/Shanghai")
    return datetime.now(zone)


__all__ = [
    "TODO_RULES",
    "archive_todo",
    "bucket_of",
    "close_todos_for_object",
    "complete_todo",
    "create_manual_todo",
    "emit_todo",
    "list_todos",
    "reopen_todo",
    "next_delivery",
    "rollover",
    "snooze_todo",
]
