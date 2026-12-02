"""确认中心：风险分档 + 单点策略。

规则（ADR-0013 D6，采用明思未来的分档）：

- **high**：逐条确认，必须显式 ``acknowledge_risk``，不能批量；
- **medium**：可批量，但要逐条留痕；
- **low**：可批量，且确认后有一个撤销窗口（默认 30 秒），窗口内可撤回。

页面直接写入与工具调用共用这一个入口：两处都必须先建确认、再按同一规则处理，
不存在"页面写就走另一条路"的旁路。
"""

from __future__ import annotations

import json
import uuid
from datetime import timedelta

from app.core.clock import now as clock_now
from app.core.clock import now_iso, parse_iso
from app.core.db import Database
from app.core.errors import BadRequest, Conflict, NotFound
from app.domain import audit

RISKS = ("low", "medium", "high")


def create(
    db: Database,
    *,
    kind: str,
    title: str,
    risk: str,
    summary: str = "",
    payload: dict | None = None,
) -> dict:
    clean_title = (title or "").strip()
    if not clean_title:
        raise BadRequest("缺少确认标题", code="missing_title")
    if risk not in RISKS:
        raise BadRequest("风险等级只能是 low/medium/high", code="bad_risk")
    if risk == "high" and not (payload or {}).get("rationale"):
        raise BadRequest("高风险确认必须写明理由（payload.rationale）", code="missing_rationale")
    confirmation_id = uuid.uuid4().hex
    db.execute(
        """INSERT INTO confirmations (id, kind, title, summary, risk, payload, status, created_at)
           VALUES (?, ?, ?, ?, ?, ?, 'pending', ?)""",
        (
            confirmation_id,
            (kind or "generic").strip()[:60],
            clean_title,
            (summary or "").strip()[:1000],
            risk,
            json.dumps(payload or {}, ensure_ascii=False, sort_keys=True),
            now_iso(),
        ),
    )
    audit.record(db, action="confirm.created", subject=confirmation_id, detail={"risk": risk, "kind": kind})
    return get(db, confirmation_id)


def get(db: Database, confirmation_id: str) -> dict:
    row = db.query_one("SELECT * FROM confirmations WHERE id = ?", (confirmation_id,))
    if row is None:
        raise NotFound("确认项")
    return _view(row)


def list_items(db: Database, *, status: str = "pending", limit: int = 100) -> list[dict]:
    sql = "SELECT * FROM confirmations"
    params: list[object] = []
    if status:
        sql += " WHERE status = ?"
        params.append(status)
    sql += " ORDER BY created_at DESC LIMIT ?"
    params.append(max(1, min(limit, 500)))
    return [_view(row) for row in db.query(sql, params)]


def decide(
    db: Database,
    confirmation_id: str,
    *,
    approved: bool,
    actor: str = "teacher",
    note: str = "",
    acknowledge_risk: bool = False,
    undo_window_seconds: int = 30,
) -> dict:
    item = get(db, confirmation_id)
    if item["status"] != "pending":
        raise Conflict("这条确认已经处理过了", code="already_decided")
    if approved and item["risk"] == "high" and not acknowledge_risk:
        raise BadRequest("高风险操作需要二次确认（acknowledge_risk=true）", code="risk_ack_required")
    if not approved and not note.strip():
        raise BadRequest("驳回必须写明原因", code="missing_reason")

    now = now_iso()
    undo_until = ""
    if approved and item["risk"] == "low":
        undo_until = (clock_now() + timedelta(seconds=max(0, undo_window_seconds))).isoformat(timespec="seconds")
    # 乐观锁：仅当仍是 pending 时才落决定，避免并发双击重复批准/重复留痕。
    updated = db.execute(
        """UPDATE confirmations SET status = ?, decided_at = ?, decided_by = ?, undo_until = ?, note = ?
            WHERE id = ? AND status = 'pending'""",
        ("approved" if approved else "rejected", now, actor, undo_until, note.strip()[:500], confirmation_id),
    )
    if not updated:
        raise Conflict("这条确认已经处理过了", code="already_decided")
    audit.record(
        db,
        action="confirm.approved" if approved else "confirm.rejected",
        subject=confirmation_id,
        detail={"risk": item["risk"], "note": note.strip()[:200]},
    )
    return get(db, confirmation_id)


def batch_decide(
    db: Database,
    ids: list[str],
    *,
    actor: str = "teacher",
    note: str = "",
    acknowledge_risk: bool = False,
) -> dict:
    """批量确认：高风险永远拒绝进入批量。"""
    if not ids:
        raise BadRequest("没有选中任何确认项", code="empty_selection")
    approved: list[dict] = []
    blocked: list[dict] = []
    for confirmation_id in ids:
        item = get(db, confirmation_id)
        if item["risk"] == "high":
            blocked.append({"id": confirmation_id, "reason": "high_risk_requires_single"})
            continue
        if item["status"] != "pending":
            blocked.append({"id": confirmation_id, "reason": "already_decided"})
            continue
        approved.append(decide(db, confirmation_id, approved=True, actor=actor, note=note, acknowledge_risk=acknowledge_risk))
    return {"approved": approved, "blocked": blocked}


def undo(db: Database, confirmation_id: str) -> dict:
    item = get(db, confirmation_id)
    if item["status"] != "approved":
        raise Conflict("只有已确认的低风险操作可以撤销", code="not_undoable")
    if item["risk"] != "low":
        raise Conflict("只有低风险操作有撤销窗口", code="not_undoable")
    if not item["undo_until"] or parse_iso(str(item["undo_until"])) <= parse_iso(now_iso()):
        raise Conflict("撤销窗口已结束", code="undo_expired")
    updated = db.execute(
        "UPDATE confirmations SET status = 'pending', decided_at = NULL, undo_until = '' WHERE id = ? AND status = 'approved'",
        (confirmation_id,),
    )
    if not updated:
        raise Conflict("只有已确认的低风险操作可以撤销", code="not_undoable")
    audit.record(db, action="confirm.undone", subject=confirmation_id)
    return get(db, confirmation_id)


def _view(row: dict) -> dict:
    try:
        payload = json.loads(str(row["payload"] or "{}"))
    except ValueError:
        payload = {}
    return {
        "id": str(row["id"]),
        "kind": str(row["kind"]),
        "title": str(row["title"]),
        "summary": str(row["summary"]),
        "risk": str(row["risk"]),
        "payload": payload if isinstance(payload, dict) else {},
        "status": str(row["status"]),
        "created_at": str(row["created_at"]),
        "decided_at": row["decided_at"],
        "decided_by": str(row["decided_by"]),
        "undo_until": row["undo_until"],
        "note": str(row["note"]),
    }


__all__ = ["RISKS", "batch_decide", "create", "decide", "get", "list_items", "undo"]
