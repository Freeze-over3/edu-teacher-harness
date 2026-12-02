"""校内系统的数据入口：作业提交、成绩导入、家长留言由外部系统推进队列。

为什么用共享口令而不是教师令牌：学校侧的教务/作业系统不是"某位教师"，
它代表学校推送事件；因此它只拿到一个用途单一、可随时轮换的口令，
既不能登录，也不能读知识库或调模型。
"""

from __future__ import annotations

import hmac

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app.api.deps import get_db, get_settings
from app.core.config import Settings
from app.core.db import Database
from app.core.errors import AppError, Unauthorized
from app.domain import audit, events

router = APIRouter(prefix="/api/ingest", tags=["ingest"])


class IngestIn(BaseModel):
    kind: str = Field(max_length=32)
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(default="", max_length=4000)
    payload: dict = Field(default_factory=dict)
    ttl_hours: int = Field(default=72, ge=1, le=24 * 30)


@router.post("/events")
def ingest_event(
    payload: IngestIn,
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    if not settings.ingest_token:
        raise AppError(503, "ingest_not_configured", "学校还没有配置数据入口口令（EDU_INGEST_TOKEN）")
    provided = (request.headers.get("x-edu-ingest-token") or "").strip()
    if not provided or not hmac.compare_digest(provided, settings.ingest_token):
        raise Unauthorized("数据入口口令不正确")

    school_id = str(db.scalar("SELECT id FROM schools LIMIT 1") or "")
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
        school_id=school_id,
        teacher_id=None,
        action="event.ingested",
        subject=event["id"],
        detail={"kind": payload.kind, "source": "external"},
    )
    return event


__all__ = ["router"]
