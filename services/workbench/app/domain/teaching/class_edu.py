"""班级育人：最小化的未成年人数据面。

字段与规则沿用 ADR-0006 与旧实现，只去掉租户过滤：

- 身份只有班级、姓名、学号、座位号；
- 观察记录三类（observation / communication / evidence）；
- 跟进卡三段式（观察、证据、下一步），状态 watching → acted → closed，每次推进写结论；
- 不做分数、排名、标签，也不做家校发送；命中标签/排名用语的文本直接拒绝。
"""

from __future__ import annotations

import json
import uuid

from app.core.clock import now_iso
from app.core.db import Database
from app.core.errors import BadRequest, Conflict, NotFound
from app.domain import audit
from app.domain.teaching import org

NOTE_KINDS = {"observation", "communication", "evidence"}
CARD_STATES = ("watching", "acted", "closed")
NEXT_STATES = {"watching": {"acted", "closed"}, "acted": {"closed"}, "closed": set()}

# 命中即拒绝：这些词意味着"给学生贴标签/排名"，属于明确不存的内容。
FORBIDDEN_TERMS = ("差生", "优等生", "优生", "后进生", "排名", "倒数", "低能", "笨蛋")


# ---- 学生 ----


def create_student(
    db: Database,
    *,
    class_id: str,
    name: str,
    student_no: str = "",
    seat_no: str = "",
    idempotency_key: str = "",
) -> dict:
    org.get_class(db, class_id)  # 班级必须存在
    key = (idempotency_key or "").strip()
    # 幂等重放短路：同一 idempotency_key 已建档，直接返回，不重复校验与审计。
    student_id = uuid.uuid5(uuid.NAMESPACE_URL, "edu-student:" + key).hex if key else None
    if student_id is not None and db.query_one("SELECT id FROM class_edu_students WHERE id = ?", (student_id,)):
        return get_student(db, student_id)
    clean_name = _text(name, "姓名", 40)
    clean_no = _text(student_no, "学号", 32, required=False)
    clean_seat = _text(seat_no, "座位号", 16, required=False)
    if clean_no:
        exists = db.query_one(
            """SELECT id FROM class_edu_students
                WHERE class_id = ? AND student_no = ? AND deleted_at IS NULL""",
            (class_id, clean_no),
        )
        if exists is not None:
            raise Conflict("该学号在本班已存在", code="student_no_exists")
    if student_id is None:
        student_id = uuid.uuid4().hex
    stamp = now_iso()
    created = db.execute(
        """INSERT INTO class_edu_students
               (id, class_id, name, student_no, seat_no, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(id) DO NOTHING""",
        (student_id, class_id, clean_name, clean_no, clean_seat, stamp, stamp),
    )
    if not created:
        return get_student(db, student_id)
    audit.record(
        db,
        action="class_edu.student_created",
        subject=student_id,
        detail={"class_id": class_id, "name": clean_name},
    )
    return get_student(db, student_id)


def list_students(db: Database, *, class_id: str) -> list[dict]:
    org.get_class(db, class_id)
    rows = db.query(
        """SELECT s.*, c.name AS class_name
             FROM class_edu_students s
             JOIN org_classes c ON c.id = s.class_id AND c.deleted_at IS NULL
            WHERE s.class_id = ? AND s.deleted_at IS NULL
            ORDER BY s.seat_no, s.name""",
        (class_id,),
    )
    return [_student_view(row) for row in rows]


def list_all_students(db: Database, *, class_id: str = "") -> list[dict]:
    """跨班名册：班级育人页选择班级前也可能先要一份全部学生。"""
    sql = """SELECT s.*, c.name AS class_name
               FROM class_edu_students s
               JOIN org_classes c ON c.id = s.class_id AND c.deleted_at IS NULL
              WHERE s.deleted_at IS NULL"""
    params: list[object] = []
    if class_id:
        sql += " AND s.class_id = ?"
        params.append(class_id)
    sql += " ORDER BY c.grade, c.name, s.seat_no, s.name"
    return [_student_view(row) for row in db.query(sql, params)]


def get_student(db: Database, student_id: str) -> dict:
    return _student_view(_student_row(db, student_id))


PROFILE_TEXT_FIELDS = {
    "gender": 8, "birthday": 10, "role": 40, "family": 500,
    "family_note": 500, "health": 500, "study": 500, "personality": 500,
}


def _clean_profile(profile: dict) -> dict:
    if not isinstance(profile, dict):
        raise BadRequest("档案内容格式不正确", code="bad_profile")
    clean: dict = {}
    for key, limit in PROFILE_TEXT_FIELDS.items():
        value = profile.get(key)
        if value is not None:
            clean[key] = str(value).strip()[:limit]
    clean["boarding"] = bool(profile.get("boarding"))
    parents = profile.get("parents")
    if isinstance(parents, list):
        clean_parents = []
        for parent in parents[:8]:
            if not isinstance(parent, dict):
                continue
            name = str(parent.get("name") or "").strip()[:40]
            rel = str(parent.get("rel") or "").strip()[:20]
            phone = str(parent.get("phone") or "").strip()[:32]
            if name or rel or phone:
                clean_parents.append({"name": name, "rel": rel, "phone": phone})
        clean["parents"] = clean_parents
    encoded = json.dumps(clean, ensure_ascii=False)
    if len(encoded) > 12000:
        raise BadRequest("档案内容过长", code="profile_too_large")
    return clean


def update_student(
    db: Database,
    student_id: str,
    *,
    name: str | None = None,
    student_no: str | None = None,
    seat_no: str | None = None,
    profile: dict | None = None,
) -> dict:
    row = _student_row(db, student_id)
    fields: list[str] = []
    params: list[object] = []
    if name is not None:
        fields.append("name = ?")
        params.append(_text(name, "姓名", 40))
    if student_no is not None:
        clean_no = _text(student_no, "学号", 32, required=False)
        if clean_no:
            exists = db.query_one(
                """SELECT id FROM class_edu_students
                    WHERE class_id = ? AND student_no = ? AND deleted_at IS NULL AND id != ?""",
                (row["class_id"], clean_no, student_id),
            )
            if exists is not None:
                raise Conflict("该学号在本班已存在", code="student_no_exists")
        fields.append("student_no = ?")
        params.append(clean_no)
    if seat_no is not None:
        fields.append("seat_no = ?")
        params.append(_text(seat_no, "座位号", 16, required=False))
    if profile is not None:
        fields.append("profile = ?")
        params.append(json.dumps(_clean_profile(profile), ensure_ascii=False))
    if fields:
        fields.append("updated_at = ?")
        params.extend([now_iso(), student_id])
        db.execute(f"UPDATE class_edu_students SET {', '.join(fields)} WHERE id = ?", params)
        audit.record(db, action="class_edu.student_updated", subject=student_id, detail={})
    return get_student(db, student_id)


def delete_student(db: Database, student_id: str) -> dict:
    _student_row(db, student_id)
    db.execute(
        "UPDATE class_edu_students SET deleted_at = ?, updated_at = ? WHERE id = ?",
        (now_iso(), now_iso(), student_id),
    )
    audit.record(db, action="class_edu.student_deleted", subject=student_id, detail={})
    return {"id": student_id, "deleted": True}


# ---- 观察记录 ----


def add_note(
    db: Database,
    student_id: str,
    *,
    kind: str,
    detail: str,
    title: str = "",
    occurred_on: str = "",
    idempotency_key: str = "",
) -> dict:
    _student_row(db, student_id)
    if kind not in NOTE_KINDS:
        raise BadRequest(f"记录类型只能是：{'、'.join(sorted(NOTE_KINDS))}", code="invalid_note_kind")
    clean_detail = _text(detail, "记录内容", 1000)
    clean_title = _text(title, "标题", 60, required=False)
    key = (idempotency_key or "").strip()
    note_id = uuid.uuid5(uuid.NAMESPACE_URL, "edu-note:" + key).hex if key else uuid.uuid4().hex
    created = db.execute(
        """INSERT INTO class_edu_notes
               (id, student_id, kind, title, detail, occurred_on, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(id) DO NOTHING""",
        (note_id, student_id, kind, clean_title, clean_detail, occurred_on, now_iso()),
    )
    if not created:
        return _note_view(_note_row(db, note_id))
    audit.record(
        db,
        action="class_edu.note_created",
        subject=note_id,
        detail={"student_id": student_id, "kind": kind},
    )
    return _note_view(_note_row(db, note_id))


def list_notes(db: Database, student_id: str) -> list[dict]:
    _student_row(db, student_id)
    rows = db.query(
        """SELECT * FROM class_edu_notes
            WHERE student_id = ? AND deleted_at IS NULL
            ORDER BY created_at DESC""",
        (student_id,),
    )
    return [_note_view(row) for row in rows]


def delete_note(db: Database, note_id: str) -> dict:
    _note_row(db, note_id)
    db.execute("UPDATE class_edu_notes SET deleted_at = ? WHERE id = ?", (now_iso(), note_id))
    audit.record(db, action="class_edu.note_deleted", subject=note_id, detail={})
    return {"id": note_id, "deleted": True}


# ---- 跟进卡 ----


def create_card(
    db: Database,
    student_id: str,
    *,
    observe: str,
    evidence: str,
    next_step: str,
    due_on: str = "",
    idempotency_key: str = "",
) -> dict:
    _student_row(db, student_id)
    clean_observe = _text(observe, "观察", 500)
    clean_evidence = _text(evidence, "证据", 500)
    clean_next = _text(next_step, "下一步", 500)
    if clean_observe == clean_evidence:
        raise BadRequest("证据不能与观察相同：需要写清你看到的具体事实", code="evidence_not_specific")
    key = (idempotency_key or "").strip()
    card_id = uuid.uuid5(uuid.NAMESPACE_URL, "edu-card:" + key).hex if key else uuid.uuid4().hex
    stamp = now_iso()
    created = db.execute(
        """INSERT INTO class_edu_cards
               (id, student_id, observe, evidence, next_step, state, due_on, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, 'watching', ?, ?, ?)
           ON CONFLICT(id) DO NOTHING""",
        (card_id, student_id, clean_observe, clean_evidence, clean_next, due_on, stamp, stamp),
    )
    if not created:
        return _card_view(_card_row(db, card_id))
    audit.record(
        db,
        action="class_edu.card_created",
        subject=card_id,
        detail={"student_id": student_id},
    )
    return _card_view(_card_row(db, card_id))


def review_card(
    db: Database,
    card_id: str,
    *,
    state: str,
    note: str,
    next_due_on: str = "",
) -> dict:
    _card_row(db, card_id)  # 存在性校验，保持 NotFound 语义
    clean_note = _text(note, "复查结论", 500)
    stamp = now_iso()
    with db.transaction() as conn:
        row = conn.execute("SELECT state FROM class_edu_cards WHERE id = ?", (card_id,)).fetchone()
        if row is None:
            raise NotFound("跟进卡")
        current = str(row["state"])
        if state not in NEXT_STATES.get(current, set()):
            raise Conflict(f"当前状态 {current} 不能推进到 {state}", code="card_transition_not_allowed")
        conn.execute(
            """INSERT INTO class_edu_card_reviews
                   (id, card_id, state, note, next_due_on, reviewed_on, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (uuid.uuid4().hex, card_id, state, clean_note, next_due_on, stamp, stamp),
        )
        # 乐观锁：仅当状态仍是读到的 current 时才推进，避免并发双击重复推进/覆盖。
        updated = conn.execute(
            """UPDATE class_edu_cards
                  SET state = ?, closed_on = ?, updated_at = ?
                WHERE id = ? AND state = ?""",
            (state, stamp if state == "closed" else None, stamp, card_id, current),
        ).rowcount
        if not updated:
            raise Conflict("跟进卡状态已变更，请刷新后重试", code="card_transition_not_allowed")
    audit.record(
        db,
        action="class_edu.card_reviewed",
        subject=card_id,
        detail={"from": current, "to": state},
    )
    return get_card(db, card_id)


def get_card(db: Database, card_id: str) -> dict:
    card = _card_row(db, card_id)
    reviews = db.query(
        """SELECT state, note, next_due_on, reviewed_on FROM class_edu_card_reviews
            WHERE card_id = ? ORDER BY created_at""",
        (card_id,),
    )
    view = _card_view(card)
    view["reviews"] = [dict(row) for row in reviews]
    return view


def list_cards(
    db: Database,
    *,
    student_id: str | None = None,
    state: str = "",
) -> list[dict]:
    sql = "SELECT * FROM class_edu_cards WHERE 1 = 1"
    params: list[object] = []
    if student_id:
        sql += " AND student_id = ?"
        params.append(student_id)
    if state:
        sql += " AND state = ?"
        params.append(state)
    sql += " ORDER BY updated_at DESC"
    return [_card_view(row) for row in db.query(sql, params)]


# ---- 概览 ----


def overview(db: Database) -> dict:
    students = int(
        db.scalar(
            "SELECT COUNT(*) FROM class_edu_students WHERE deleted_at IS NULL"
        )
        or 0
    )
    cards = int(
        db.scalar("SELECT COUNT(*) FROM class_edu_cards WHERE state != 'closed'") or 0
    )
    due = db.query(
        """SELECT id, student_id, due_on FROM class_edu_cards
            WHERE state = 'watching' AND due_on != ''
            ORDER BY due_on LIMIT 10"""
    )
    return {"students": students, "open_cards": cards, "due_cards": [dict(row) for row in due]}


# ---- 内部 ----


def _student_row(db: Database, student_id: str) -> dict:
    row = db.query_one(
        """SELECT s.*, c.name AS class_name
             FROM class_edu_students s
             JOIN org_classes c ON c.id = s.class_id AND c.deleted_at IS NULL
            WHERE s.id = ? AND s.deleted_at IS NULL""",
        (student_id,),
    )
    if row is None:
        raise NotFound("学生")
    return dict(row)


def _note_row(db: Database, note_id: str) -> dict:
    row = db.query_one(
        "SELECT * FROM class_edu_notes WHERE id = ? AND deleted_at IS NULL",
        (note_id,),
    )
    if row is None:
        raise NotFound("记录")
    return dict(row)


def _card_row(db: Database, card_id: str) -> dict:
    row = db.query_one("SELECT * FROM class_edu_cards WHERE id = ?", (card_id,))
    if row is None:
        raise NotFound("跟进卡")
    return dict(row)


def _text(value: str, field: str, limit: int, *, required: bool = True) -> str:
    clean = (value or "").strip()
    if required and len(clean) < 2:
        raise BadRequest(f"{field}太短：至少写 2 个字", code="text_too_short")
    if len(clean) > limit:
        raise BadRequest(f"{field}过长：最多 {limit} 字", code="text_too_long")
    lowered = clean.lower()
    for term in FORBIDDEN_TERMS:
        if term in lowered:
            raise BadRequest(
                f"内容包含「{term}」这类标签或排名用语；未成年人记录不接受等级标签与排名",
                code="label_forbidden",
            )
    return clean


def _student_view(row: dict) -> dict:
    try:
        profile = json.loads(row["profile"] or "{}")
    except (KeyError, ValueError, TypeError):
        profile = {}
    if not isinstance(profile, dict):
        profile = {}
    return {
        "id": str(row["id"]),
        "class_id": str(row["class_id"]),
        "name": str(row["name"]),
        "student_no": str(row["student_no"]),
        "seat_no": str(row["seat_no"]),
        "gender": str(profile.get("gender") or ""),
        "birthday": str(profile.get("birthday") or ""),
        "role": str(profile.get("role") or ""),
        "boarding": bool(profile.get("boarding")),
        "family": str(profile.get("family") or ""),
        "family_note": str(profile.get("family_note") or ""),
        "health": str(profile.get("health") or ""),
        "study": str(profile.get("study") or ""),
        "personality": str(profile.get("personality") or ""),
        "parents": profile.get("parents") if isinstance(profile.get("parents"), list) else [],
        "updated_at": str(row["updated_at"]),
    }


def _note_view(row: dict) -> dict:
    return {
        "id": str(row["id"]),
        "student_id": str(row["student_id"]),
        "kind": str(row["kind"]),
        "title": str(row["title"]),
        "detail": str(row["detail"]),
        "occurred_on": str(row["occurred_on"]),
        "created_at": str(row["created_at"]),
    }


def _card_view(row: dict) -> dict:
    return {
        "id": str(row["id"]),
        "student_id": str(row["student_id"]),
        "observe": str(row["observe"]),
        "evidence": str(row["evidence"]),
        "next_step": str(row["next_step"]),
        "state": str(row["state"]),
        "due_on": str(row["due_on"]),
        "closed_on": row.get("closed_on"),
        "updated_at": str(row["updated_at"]),
    }


__all__ = [
    "CARD_STATES",
    "FORBIDDEN_TERMS",
    "NOTE_KINDS",
    "add_note",
    "create_card",
    "create_student",
    "delete_note",
    "delete_student",
    "get_card",
    "get_student",
    "list_all_students",
    "list_cards",
    "list_notes",
    "list_students",
    "overview",
    "review_card",
    "update_student",
]
