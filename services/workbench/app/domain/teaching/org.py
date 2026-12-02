"""班级与我的周课表（本机单教师版）。

规则从云端旧实现逐条搬过来，只去掉多租户与 ``Principal``：

- 班级名归一化后判重（「五（2）班」「五(2)班」是同一件事）；
- 同格已有课不静默覆盖，先回告旧值，教师确认后才写（``force``）；
- 空学科表示"清掉这一格"，不另设删除接口；
- "我的课"按周几展开未来几天，跳过周末。

本机只有一位教师，所以没有 ``org_assignments``：所有本机班级都算这位教师的任课班级。
"""

from __future__ import annotations

import re
import uuid
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from app.core.clock import now_iso
from app.core.db import Database
from app.core.errors import BadRequest, Conflict, NotFound
from app.domain import audit

_FULLWIDTH = str.maketrans("（）０１２３４５６７８９", "()0123456789")
_BRACKETS = re.compile(r"[()\s]")

WEEKDAY_LABEL = {1: "周一", 2: "周二", 3: "周三", 4: "周四", 5: "周五"}


def normalize_name(name: str) -> str:
    return _BRACKETS.sub("", (name or "").translate(_FULLWIDTH)).lower()


def list_classes(db: Database) -> list[dict]:
    rows = db.query(
        """SELECT c.*,
                  (SELECT COUNT(*) FROM org_timetable t WHERE t.class_id = c.id) AS slot_count
             FROM org_classes c
            WHERE c.deleted_at IS NULL
            ORDER BY c.grade, c.name"""
    )
    return [_class_view(row) for row in rows]


def get_class(db: Database, class_id: str) -> dict:
    row = db.query_one(
        "SELECT * FROM org_classes WHERE id = ? AND deleted_at IS NULL",
        (class_id,),
    )
    if row is None:
        raise NotFound("班级")
    return dict(row)


def create_class(
    db: Database,
    *,
    name: str,
    grade: str = "",
    student_count: int = 0,
    head_teacher: str = "",
) -> dict:
    clean = _clean_name(name)
    _assert_unique(db, clean)
    class_id = uuid.uuid4().hex
    stamp = now_iso()
    db.execute(
        """INSERT INTO org_classes
               (id, name, grade, student_count, head_teacher, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (class_id, clean, grade.strip(), max(0, int(student_count)), head_teacher.strip(), stamp, stamp),
    )
    audit.record(
        db,
        action="org.class_created",
        subject=class_id,
        detail={"name": clean, "grade": grade.strip()},
    )
    return _class_view(get_class(db, class_id))


def update_class(
    db: Database,
    class_id: str,
    *,
    name: str | None = None,
    grade: str | None = None,
    student_count: int | None = None,
    head_teacher: str | None = None,
) -> dict:
    get_class(db, class_id)
    fields: list[str] = []
    params: list[object] = []
    if name is not None:
        clean = _clean_name(name)
        _assert_unique(db, clean, ignore_id=class_id)
        fields.append("name = ?")
        params.append(clean)
    if grade is not None:
        fields.append("grade = ?")
        params.append(grade.strip())
    if student_count is not None:
        fields.append("student_count = ?")
        params.append(max(0, int(student_count)))
    if head_teacher is not None:
        fields.append("head_teacher = ?")
        params.append(head_teacher.strip())
    if fields:
        fields.append("updated_at = ?")
        params.extend([now_iso(), class_id])
        db.execute(f"UPDATE org_classes SET {', '.join(fields)} WHERE id = ?", params)
        audit.record(
            db,
            action="org.class_updated",
            subject=class_id,
            detail={key: value for key, value in {"name": name, "grade": grade}.items() if value is not None},
        )
    return _class_view(get_class(db, class_id))


def delete_class(db: Database, class_id: str) -> dict:
    get_class(db, class_id)
    db.execute(
        "UPDATE org_classes SET deleted_at = ?, updated_at = ? WHERE id = ?",
        (now_iso(), now_iso(), class_id),
    )
    audit.record(db, action="org.class_deleted", subject=class_id, detail={})
    return {"id": class_id, "deleted": True}


def week_timetable(db: Database, class_id: str) -> dict:
    room = get_class(db, class_id)
    rows = db.query(
        """SELECT weekday, period, subject, room, note, adjusted
             FROM org_timetable WHERE class_id = ?
            ORDER BY weekday, period""",
        (class_id,),
    )
    slots: dict[int, list[dict]] = {day: [] for day in range(1, 6)}
    for row in rows:
        slots[int(row["weekday"])].append(dict(row))
    return {
        "class": _class_view(room),
        "weekdays": [
            {"day": day, "label": WEEKDAY_LABEL[day], "slots": slots[day]}
            for day in range(1, 6)
        ],
    }


def upsert_slot(
    db: Database,
    class_id: str,
    *,
    weekday: int,
    period: int,
    subject: str,
    room: str = "",
    note: str = "",
    force: bool = False,
) -> dict:
    get_class(db, class_id)
    if weekday not in range(1, 6):
        raise BadRequest("周几只支持周一到周五（1–5）", code="invalid_weekday")
    if period not in range(1, 13):
        raise BadRequest("节次必须在 1–12 之间", code="invalid_period")

    existing = db.query_one(
        """SELECT * FROM org_timetable
            WHERE class_id = ? AND weekday = ? AND period = ?""",
        (class_id, weekday, period),
    )
    if existing is not None and not force:
        return {
            "conflict": True,
            "existing": dict(existing),
            "message": f"{WEEKDAY_LABEL[weekday]}第 {period} 节已有「{existing['subject']}」，确认替换吗？",
        }

    clean_subject = subject.strip()
    if not clean_subject:
        if existing is not None:
            db.execute("DELETE FROM org_timetable WHERE id = ?", (existing["id"],))
            audit.record(
                db,
                action="org.timetable_cleared",
                subject=class_id,
                detail={"weekday": weekday, "period": period},
            )
        return {"conflict": False, "slot": None}

    stamp = now_iso()
    if existing is not None:
        db.execute(
            """UPDATE org_timetable
                  SET subject = ?, room = ?, note = ?, adjusted = 1, updated_at = ?
                WHERE id = ?""",
            (clean_subject, room.strip(), note.strip(), stamp, existing["id"]),
        )
        slot_id = str(existing["id"])
    else:
        slot_id = uuid.uuid4().hex
        db.execute(
            """INSERT INTO org_timetable
                   (id, class_id, weekday, period, subject, room, note, adjusted, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?)""",
            (slot_id, class_id, weekday, period, clean_subject, room.strip(), note.strip(), stamp, stamp),
        )
    audit.record(
        db,
        action="org.timetable_updated",
        subject=class_id,
        detail={"weekday": weekday, "period": period, "subject": clean_subject},
    )
    return {"conflict": False, "slot": dict(db.query_one("SELECT * FROM org_timetable WHERE id = ?", (slot_id,)))}


def my_week(
    db: Database,
    *,
    days: int = 3,
    today: date | None = None,
    timezone: str = "Asia/Shanghai",
) -> list[dict]:
    """我的课：按周几取未来几天的课表，跳过周末。"""
    start = today or _local_today(timezone)
    wanted: list[tuple[date, int]] = []
    cursor = start
    while len(wanted) < max(1, min(int(days), 10)):
        if cursor.isoweekday() <= 5:
            wanted.append((cursor, cursor.isoweekday()))
        cursor += timedelta(days=1)

    weekdays = sorted({weekday for _day, weekday in wanted})
    placeholders = ",".join("?" for _ in weekdays)
    rows = db.query(
        f"""SELECT t.weekday, t.period, t.subject, t.room, t.note,
                   c.id AS class_id, c.name AS class_name
              FROM org_timetable t
              JOIN org_classes c ON c.id = t.class_id AND c.deleted_at IS NULL
             WHERE t.weekday IN ({placeholders})
             ORDER BY t.weekday, t.period""",
        (*weekdays,),
    )
    by_day: dict[int, list[dict]] = {}
    for row in rows:
        by_day.setdefault(int(row["weekday"]), []).append(dict(row))
    return [
        {
            "date": day.isoformat(),
            "weekday": weekday,
            "label": WEEKDAY_LABEL[weekday],
            "slots": by_day.get(weekday, []),
        }
        for day, weekday in wanted
    ]


def _local_today(timezone: str) -> date:
    try:
        zone = ZoneInfo(timezone)
    except Exception:  # 时区配置写错时退回产品默认值，不因配置让课表不可用
        zone = ZoneInfo("Asia/Shanghai")
    return datetime.now(zone).date()


def _clean_name(name: str) -> str:
    clean = (name or "").strip()
    if not clean:
        raise BadRequest("缺少班级名称", code="missing_name")
    return clean


def _assert_unique(db: Database, name: str, *, ignore_id: str | None = None) -> None:
    rows = db.query("SELECT id, name FROM org_classes WHERE deleted_at IS NULL")
    target = normalize_name(name)
    for row in rows:
        if row["id"] == ignore_id:
            continue
        if normalize_name(str(row["name"])) == target:
            raise Conflict(f"已存在同名班级「{row['name']}」", code="class_exists")


def _class_view(row: dict) -> dict:
    return {
        "id": str(row["id"]),
        "name": str(row["name"]),
        "grade": str(row["grade"]),
        "student_count": int(row["student_count"]),
        "head_teacher": str(row["head_teacher"]),
        # 本机只有一位教师：班级列表里的每一行都属于"我"。
        "my_assignment_count": 1,
        "slot_count": int(row.get("slot_count") or 0),
        "updated_at": str(row.get("updated_at") or ""),
    }


__all__ = [
    "WEEKDAY_LABEL",
    "create_class",
    "delete_class",
    "get_class",
    "list_classes",
    "my_week",
    "normalize_name",
    "update_class",
    "upsert_slot",
    "week_timetable",
]
