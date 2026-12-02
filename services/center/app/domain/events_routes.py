"""事件与审计路由。

职责边界：

- 教师端把本机审计（登录、生成、确认、写入、删除）按批上报，中心只追加，不修改；
- 中心自己记账号、检索、模型调用三类元数据；
- 管理员按动作与时间查，不提供"导出全部正文"这类能力。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.api.deps import Principal, current_principal, get_db, get_settings, require_admin
from app.core.clock import now_iso, parse_iso, to_iso
from app.core.config import Settings
from app.core.db import Database
from app.core.errors import BadRequest
from app.domain import audit, events
from app.ops.retention import purge_expired

router = APIRouter(prefix="/api", tags=["events"])


class EventIn(BaseModel):
    kind: str = Field(max_length=32)
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(default="", max_length=4000)
    payload: dict = Field(default_factory=dict)
    ttl_hours: int = Field(default=72, ge=1, le=24 * 30)


class LocalEvent(BaseModel):
    action: str = Field(min_length=1, max_length=120)
    subject: str = Field(default="", max_length=200)
    detail: dict = Field(default_factory=dict)
    occurred_at: str = Field(default="", max_length=40)


class AuditBatch(BaseModel):
    items: list[LocalEvent] = Field(default_factory=list, max_length=200)


@router.get("/events")
def list_pending_events(
    limit: int = Query(default=50, ge=1, le=200),
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
) -> dict:
    return {"items": events.pending(db, principal.teacher_id, limit=limit)}


@router.post("/events/{event_id}/ack")
def ack_event(
    event_id: str,
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
) -> dict:
    return events.ack(db, principal.teacher_id, event_id)


@router.post("/school/events")
def push_event(
    payload: EventIn,
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
) -> dict:
    event = events.push(
        db,
        kind=payload.kind,
        title=payload.title,
        body=payload.body,
        payload=payload.payload,
        ttl_hours=payload.ttl_hours,
    )
    audit.record(
        db,
        school_id=principal.school_id,
        teacher_id=principal.teacher_id,
        action="event.pushed",
        subject=event["id"],
        detail={"kind": payload.kind},
    )
    return event


@router.get("/school/events")
def list_all_events(
    limit: int = Query(default=100, ge=1, le=500),
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
) -> dict:
    return {"items": events.list_all(db, limit=limit)}


@router.post("/audit/events")
def ingest_audit(
    payload: AuditBatch,
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
) -> dict:
    for item in payload.items:
        audit.record(
            db,
            school_id=principal.school_id,
            teacher_id=principal.teacher_id,
            action=item.action,
            subject=item.subject,
            detail={"source": "teacher-client", **item.detail},
            occurred_at=_when(item.occurred_at),
        )
    return {"recorded": len(payload.items)}


@router.get("/audit")
def query_audit(
    action: str = Query(default="", max_length=120),
    limit: int = Query(default=100, ge=1, le=500),
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
) -> dict:
    sql = "SELECT id, action, subject, detail, teacher_id, created_at FROM audit_log WHERE school_id = ?"
    params: list[object] = [principal.school_id]
    if action:
        sql += " AND action = ?"
        params.append(action)
    sql += " ORDER BY created_at DESC LIMIT ?"
    params.append(limit)
    rows = db.query(sql, params)
    return {"items": [dict(row) for row in rows]}


@router.post("/audit/purge")
def purge_audit(
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """按保留期手工清理一次（后台每天也会自动跑）。"""
    return purge_expired(db, settings.audit_retention_days, school_id=principal.school_id)


def _when(raw: str) -> str:
    value = (raw or "").strip()
    if not value:
        return now_iso()
    try:
        return to_iso(parse_iso(value))
    except ValueError as exc:
        raise BadRequest("occurred_at 必须是 ISO-8601 时间", code="bad_timestamp") from exc
