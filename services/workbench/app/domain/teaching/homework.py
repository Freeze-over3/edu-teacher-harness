"""作业与讲评（本机版，不调模型、不发网络请求）。

保留旧实现的三条硬规则：

- 不存个体成绩：只有"第 3 题有 12 份错在概念混淆"这种聚合事实；
- 样本范围必填：讲评稿必须带着样本范围一起走，界面据此标「非全班统计」；
- 讲评稿是快照：生成时把当时的错因与顺序写进 steps，改错因不会改掉已发出的稿子。

生成边界也保留：讲评稿只做"按共性错因排序 + 按知识点归并补练建议"，不生成题目。
旧实现里这里本来就不调模型；本机版也不发 HTTP 请求，``origin`` 固定为 ``rule``。
"""

from __future__ import annotations

import json
import uuid

from app.core.clock import now_iso
from app.core.db import Database
from app.core.errors import BadRequest, Conflict, NotFound
from app.domain import audit
from app.domain.teaching import org, workflow

ERROR_HINTS = {
    "概念混淆": "用两个对比例子把概念分开，让学生自己说出区别。",
    "计算失误": "把计算过程拆成三步，逐步核对，先求准再求快。",
    "漏写单位": "每次列式后停一秒，专门检查单位与答句。",
    "拆分错误": "在同一张图上演示两条拆分路径，比较哪条步骤更少。",
    "审题不清": "把题干拆成「已知 / 要求」两栏，重读一遍再动笔。",
    "表述不清": "给一份可接受的表述范例，对照修改自己的答案。",
    "方法不会": "先做同结构的最简题，把方法固定下来，再回到原题。",
    "作图不规范": "用尺规现场示范一次，强调起笔位置与标注顺序。",
}
DEFAULT_HINT = "先请一名学生复述自己的思路，再针对卡住的那一步讲。"

PRACTICE_HINTS = {
    "A": "同知识点基础题 2–3 道，先保证会做，再谈速度。",
    "B": "换情境的变式题 1–2 道，检验方法是真会还是记套路。",
}

REQUIRED_CHECKS = ["error_cause_accurate", "practice_fit"]
MANUAL_CHECK_LABEL = {
    "error_cause_accurate": "错因记录与实际情况是否相符",
    "practice_fit": "补练的难度与题量是否合适",
}


def sample_label(total: int, count: int) -> str:
    """只有"翻看了全班每一份"才叫全班统计；空样本叫未填，不替教师说话。"""
    total, count = int(total or 0), int(count or 0)
    if total <= 0 or count <= 0:
        return "未填样本"
    return "全班统计" if count >= total else "非全班统计"


def list_assignments(db: Database, *, status: str = "", limit: int = 50) -> list[dict]:
    where = "a.deleted_at IS NULL"
    params: list[object] = []
    if status:
        where += " AND a.status = ?"
        params.append(status)
    rows = db.query(
        f"""SELECT a.*,
                  (SELECT COUNT(*) FROM homework_items i WHERE i.assignment_id = a.id) AS error_count,
                  r.id AS review_id, r.status AS review_status
             FROM homework_assignments a
             LEFT JOIN homework_reviews r ON r.assignment_id = a.id
            WHERE {where} ORDER BY a.updated_at DESC LIMIT ?""",
        (*params, max(1, min(limit, 200))),
    )
    return [_assignment_view(row) for row in rows]


def get_assignment(db: Database, assignment_id: str) -> dict:
    row = _row(db, assignment_id)
    items = db.query(
        """SELECT * FROM homework_items
            WHERE assignment_id = ? ORDER BY order_no, count DESC""",
        (assignment_id,),
    )
    review = db.query_one(
        "SELECT * FROM homework_reviews WHERE assignment_id = ?",
        (assignment_id,),
    )
    view = _assignment_view(row)
    view["items"] = [_item_view(item) for item in items]
    view["review"] = _review_view(review) if review is not None else None
    return view


def create_assignment(
    db: Database,
    *,
    title: str,
    subject: str = "",
    class_id: str = "",
    sample_total: int = 0,
    sample_count: int = 0,
) -> dict:
    clean_title = (title or "").strip()
    if not clean_title:
        raise BadRequest("缺少作业标题", code="missing_title")
    _check_sample(sample_total, sample_count)
    class_name = ""
    if class_id:
        class_row = org.get_class(db, class_id)
        class_name = str(class_row["name"])
    assignment_id = uuid.uuid4().hex
    stamp = now_iso()
    db.execute(
        """INSERT INTO homework_assignments
               (id, title, class_id, class_name, subject,
                sample_total, sample_count, status, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, 'draft', ?, ?)""",
        (
            assignment_id,
            clean_title,
            class_id,
            class_name,
            subject.strip(),
            int(sample_total),
            int(sample_count),
            stamp,
            stamp,
        ),
    )
    audit.record(
        db,
        action="homework.assignment_created",
        subject=assignment_id,
        detail={"title": clean_title, "class_id": class_id, "sample_total": int(sample_total), "sample_count": int(sample_count)},
    )
    _emit_todo(db, assignment_id)
    return get_assignment(db, assignment_id)


def update_assignment(
    db: Database,
    assignment_id: str,
    *,
    title: str | None = None,
    subject: str | None = None,
    sample_total: int | None = None,
    sample_count: int | None = None,
) -> dict:
    row = _row(db, assignment_id)
    fields: list[str] = []
    params: list[object] = []
    if title is not None:
        fields.append("title = ?")
        params.append(title.strip())
    if subject is not None:
        fields.append("subject = ?")
        params.append(subject.strip())
    if sample_total is not None or sample_count is not None:
        total = int(sample_total if sample_total is not None else row["sample_total"])
        count = int(sample_count if sample_count is not None else row["sample_count"])
        _check_sample(total, count)
        fields.extend(["sample_total = ?", "sample_count = ?"])
        params.extend([total, count])
    if fields:
        fields.append("updated_at = ?")
        params.extend([now_iso(), assignment_id])
        db.execute(f"UPDATE homework_assignments SET {', '.join(fields)} WHERE id = ?", params)
        audit.record(db, action="homework.assignment_updated", subject=assignment_id, detail={})
    return get_assignment(db, assignment_id)


def delete_assignment(db: Database, assignment_id: str) -> dict:
    _row(db, assignment_id)
    db.execute(
        "UPDATE homework_assignments SET deleted_at = ?, updated_at = ? WHERE id = ?",
        (now_iso(), now_iso(), assignment_id),
    )
    workflow.close_todos_for_object(db, object_type="homework", object_id=assignment_id)
    audit.record(db, action="homework.assignment_deleted", subject=assignment_id, detail={})
    return {"id": assignment_id, "deleted": True}


def upsert_item(
    db: Database,
    assignment_id: str,
    *,
    no: str,
    knowledge_point: str,
    error_type: str,
    count: int,
    note: str = "",
) -> dict:
    assignment = _row(db, assignment_id)
    for field, value in (("题号", no), ("知识点", knowledge_point)):
        if not str(value or "").strip():
            code = "missing_no" if field == "题号" else "missing_knowledge_point"
            raise BadRequest(f"缺少{field}", code=code)
    clean_no = str(no).strip()
    clean_point = str(knowledge_point).strip()
    clean_error = str(error_type or "").strip()
    clean_note = str(note or "").strip()
    if int(count) < 0:
        raise BadRequest("份数不能是负数", code="negative_count")
    limit = int(assignment["sample_count"])
    if limit and int(count) > limit:
        raise BadRequest(f"错因份数 {count} 超过翻看的 {limit} 份，请核对", code="count_exceeds_sample")

    order_no = int(
        db.scalar(
            "SELECT COALESCE(MAX(order_no), 0) + 1 FROM homework_items WHERE assignment_id = ?",
            (assignment_id,),
        )
        or 1
    )
    stamp = now_iso()
    item_id = uuid.uuid4().hex
    db.execute(
        """INSERT INTO homework_items
               (id, assignment_id, no, knowledge_point, error_type, count, note, order_no, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            item_id,
            assignment_id,
            clean_no,
            clean_point,
            clean_error,
            int(count),
            clean_note,
            order_no,
            stamp,
            stamp,
        ),
    )
    db.execute(
        "UPDATE homework_assignments SET item_count = item_count + 1, updated_at = ? WHERE id = ?",
        (stamp, assignment_id),
    )
    audit.record(
        db,
        action="homework.item_added",
        subject=item_id,
        detail={"assignment_id": assignment_id, "no": clean_no, "count": int(count)},
    )
    return get_assignment(db, assignment_id)


def delete_item(db: Database, assignment_id: str, item_id: str) -> dict:
    _row(db, assignment_id)
    row = db.query_one(
        "SELECT id FROM homework_items WHERE id = ? AND assignment_id = ?",
        (item_id, assignment_id),
    )
    if row is None:
        raise NotFound("错因记录")
    db.execute("DELETE FROM homework_items WHERE id = ?", (item_id,))
    db.execute(
        "UPDATE homework_assignments SET item_count = CASE WHEN item_count > 0 THEN item_count - 1 ELSE 0 END, updated_at = ? WHERE id = ?",
        (now_iso(), assignment_id),
    )
    audit.record(db, action="homework.item_deleted", subject=item_id, detail={"assignment_id": assignment_id})
    return {"id": item_id, "deleted": True}


def generate_review(db: Database, assignment_id: str) -> dict:
    """按规则生成讲评草稿：排序 + 归并补练建议，不生成题目、不调模型。"""
    assignment = get_assignment(db, assignment_id)
    items = assignment["items"]
    if not items:
        raise BadRequest("还没有录错因。先按题记 1–2 条共性问题，再来生成讲评稿。", code="items_empty")
    if sample_label(assignment["sample_total"], assignment["sample_count"]) == "未填样本":
        raise BadRequest("先填「全班份数」和「翻看了几份」——讲评稿必须带着样本范围一起走", code="sample_missing")

    ordered = sorted(items, key=lambda item: (-int(item["count"]), int(item["order_no"])))
    steps = [
        {
            "item_id": str(item["id"]),
            "no": str(item["no"]),
            "title": f"{item['no']} · {item['knowledge_point']}",
            "detail": _step_detail(item),
            "count": int(item["count"]),
            "error_type": str(item["error_type"]),
        }
        for item in ordered
    ]

    groups: dict[str, int] = {}
    for item in ordered:
        key = str(item["knowledge_point"])
        groups[key] = groups.get(key, 0) + int(item["count"])
    practice = []
    for knowledge, weight in sorted(groups.items(), key=lambda pair: -pair[1]):
        practice.append({"level": "A", "knowledge_point": knowledge, "suggestion": PRACTICE_HINTS["A"], "weight": weight})
        practice.append({"level": "B", "knowledge_point": knowledge, "suggestion": PRACTICE_HINTS["B"], "weight": weight})

    existing = assignment["review"]
    scope = f"{assignment['sample_count']}/{assignment['sample_total']}"
    label = sample_label(assignment["sample_total"], assignment["sample_count"])
    stamp = now_iso()
    if existing is None:
        review_id = uuid.uuid4().hex
        db.execute(
            """INSERT INTO homework_reviews
                   (id, assignment_id, steps, practice, sample_scope, sample_label,
                    origin, status, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, 'rule', 'draft', ?, ?)""",
            (
                review_id,
                assignment_id,
                json.dumps(steps, ensure_ascii=False),
                json.dumps(practice, ensure_ascii=False),
                scope,
                label,
                stamp,
                stamp,
            ),
        )
    else:
        review_id = str(existing["id"])
        db.execute(
            """UPDATE homework_reviews
                  SET steps = ?, practice = ?, sample_scope = ?, sample_label = ?,
                      origin = 'rule', model = '', status = 'draft', confirmed_at = NULL, updated_at = ?
                WHERE id = ?""",
            (
                json.dumps(steps, ensure_ascii=False),
                json.dumps(practice, ensure_ascii=False),
                scope,
                label,
                stamp,
                review_id,
            ),
        )
    db.execute(
        "UPDATE homework_assignments SET status = 'reviewing', updated_at = ? WHERE id = ?",
        (stamp, assignment_id),
    )
    audit.record(
        db,
        action="homework.review_generated",
        subject=review_id,
        detail={"assignment_id": assignment_id, "steps": len(steps), "origin": "rule"},
    )
    return get_assignment(db, assignment_id)


def confirm_review(
    db: Database,
    assignment_id: str,
    *,
    manual: list[str],
    note: str = "",
) -> dict:
    assignment = get_assignment(db, assignment_id)
    review = assignment["review"]
    if review is None:
        raise BadRequest("还没有讲评稿", code="review_missing")
    if review["status"] == "confirmed":
        raise Conflict("讲评稿已确认；要修改请重新生成", code="review_confirmed")

    normalized = {str(item) for item in manual}
    missing = [key for key in REQUIRED_CHECKS if key not in normalized]
    if missing:
        labels = [MANUAL_CHECK_LABEL.get(key, key) for key in missing]
        raise BadRequest(
            f"还有 {len(missing)} 项必审未勾选：{'；'.join(labels)}",
            code="checks_incomplete",
        )

    stamp = now_iso()
    db.execute(
        "UPDATE homework_reviews SET status = 'confirmed', confirmed_at = ?, updated_at = ? WHERE id = ?",
        (stamp, stamp, review["id"]),
    )
    db.execute(
        "UPDATE homework_assignments SET status = 'done', updated_at = ? WHERE id = ?",
        (stamp, assignment_id),
    )
    workflow.close_todos_for_object(db, object_type="homework", object_id=assignment_id)
    audit.record(
        db,
        action="homework.review_confirmed",
        subject=str(review["id"]),
        detail={
            "assignment_id": assignment_id,
            "manual": sorted(normalized),
            "note": (note or "").strip()[:200],
        },
    )
    return get_assignment(db, assignment_id)


def _step_detail(item: dict) -> str:
    hint = ERROR_HINTS.get(str(item["error_type"]), DEFAULT_HINT)
    tail = f"（{item['note']}）" if item["note"] else ""
    return f"{item['count']} 份 · {item['error_type']}。{hint}{tail}"


def _emit_todo(db: Database, assignment_id: str) -> None:
    assignment = db.query_one(
        "SELECT title, class_name FROM homework_assignments WHERE id = ?",
        (assignment_id,),
    )
    if assignment is None:
        return
    workflow.emit_todo(
        db,
        type="homework.review_pending",
        object_type="homework",
        object_id=assignment_id,
        payload={
            "id": assignment_id,
            "title": str(assignment["title"]),
            "class_name": str(assignment["class_name"]),
        },
    )


def _check_sample(total: int, count: int) -> None:
    total, count = int(total or 0), int(count or 0)
    if total < 0 or count < 0:
        raise BadRequest("份数不能是负数", code="negative_count")
    if total and count > total:
        raise BadRequest(f"翻看了 {count} 份，超过全班的 {total} 份；这两个数字要能对上", code="count_exceeds_total")
    if count and not total:
        raise BadRequest("先填全班份数，再填翻看了几份", code="total_missing")


def _row(db: Database, assignment_id: str) -> dict:
    row = db.query_one(
        "SELECT * FROM homework_assignments WHERE id = ? AND deleted_at IS NULL",
        (assignment_id,),
    )
    if row is None:
        raise NotFound("作业")
    return dict(row)


def _assignment_view(row: dict) -> dict:
    total, count = int(row["sample_total"]), int(row["sample_count"])
    label = sample_label(total, count)
    return {
        "id": str(row["id"]),
        "title": str(row["title"]),
        "class_id": str(row["class_id"]),
        "class_name": str(row["class_name"]),
        "subject": str(row["subject"]),
        "item_count": int(row["item_count"]),
        "sample_total": total,
        "sample_count": count,
        "sample_label": label,
        "scope_limited": label != "全班统计",
        "status": str(row["status"]),
        "error_count": int(row.get("error_count") or 0),
        "review_id": row.get("review_id"),
        "review_status": row.get("review_status"),
        "created_at": str(row["created_at"]),
        "updated_at": str(row["updated_at"]),
    }


def _item_view(row: dict) -> dict:
    return {
        "id": str(row["id"]),
        "assignment_id": str(row["assignment_id"]),
        "no": str(row["no"]),
        "knowledge_point": str(row["knowledge_point"]),
        "error_type": str(row["error_type"]),
        "count": int(row["count"]),
        "note": str(row["note"]),
        "order_no": int(row["order_no"]),
        "created_at": str(row["created_at"]),
        "updated_at": str(row["updated_at"]),
    }


def _review_view(row: dict) -> dict:
    return {
        "id": str(row["id"]),
        "steps": _loads(row["steps"]),
        "practice": _loads(row["practice"]),
        "sample_scope": str(row["sample_scope"]),
        "sample_label": str(row["sample_label"]),
        "origin": str(row["origin"]),
        "status": str(row["status"]),
        "confirmed_at": row.get("confirmed_at"),
        "updated_at": str(row["updated_at"]),
    }


def _loads(text: str | None) -> list:
    try:
        value = json.loads(text or "[]")
    except ValueError:
        return []
    return value if isinstance(value, list) else []


__all__ = [
    "ERROR_HINTS",
    "PRACTICE_HINTS",
    "REQUIRED_CHECKS",
    "confirm_review",
    "create_assignment",
    "delete_assignment",
    "delete_item",
    "generate_review",
    "get_assignment",
    "list_assignments",
    "sample_label",
    "update_assignment",
    "upsert_item",
]
