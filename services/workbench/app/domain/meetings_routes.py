"""会议记录的 HTTP 适配层。

路径与 ``packages/client-education/lib/client.js`` 的调用、以及
``packages/composition/tools/index.js`` 的三个 ``edu_*meeting*`` 工具逐一对应。
``/edu/api`` 由桥接层转发到本服务的 ``/api``，因此这里统一 ``prefix="/api"``。

这一层只做参数适配：校验、错误码与审计都在 ``app.domain.meetings`` 里；
会议记录是本机数据，所有接口都不访问网络。
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.api.deps import get_db, get_settings
from app.core.config import Settings
from app.core.db import Database
from app.domain import meetings

router = APIRouter(prefix="/api", tags=["meetings"])


class MeetingIn(BaseModel):
    """新建会议：``title`` 与 ``minutes`` 必填，但空值交给领域层报 400 + 稳定错误码。"""

    title: str = Field(default="", max_length=500)
    held_at: str = Field(default="", max_length=40)
    meeting_type: str = Field(default="", max_length=32)
    participants: str = Field(default="", max_length=2000)
    summary: str = Field(default="", max_length=5000)
    summary_points: list[Any] = Field(default_factory=list)
    point_due: dict[str, Any] | None = None
    minutes: str = Field(default="", max_length=100000)
    actions: list[Any] = Field(default_factory=list)


class MeetingPatch(BaseModel):
    """可选字段更新：没传的键不动，传空字符串表示清空（标题与纪要除外）。"""

    title: str | None = Field(default=None, max_length=500)
    held_at: str | None = Field(default=None, max_length=40)
    meeting_type: str | None = Field(default=None, max_length=32)
    participants: str | None = Field(default=None, max_length=2000)
    summary: str | None = Field(default=None, max_length=5000)
    summary_points: list[Any] | None = None
    point_due: dict[str, Any] | None = None
    minutes: str | None = Field(default=None, max_length=100000)
    actions: list[Any] | None = None


@router.post("/meetings/retitle")
def retitle_meetings(force: bool = False, db: Database = Depends(get_db)) -> dict:
    return meetings.retitle_meetings(db, force=force)


@router.get("/meetings")
def list_meetings(
    limit: int = Query(default=50, ge=1, le=meetings.MAX_LIMIT),
    db: Database = Depends(get_db),
) -> dict:
    return {"items": meetings.list_meetings(db, limit=limit)}


@router.post("/meetings")
def create_meeting(
    payload: MeetingIn,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return meetings.create_meeting(
        db,
        title=payload.title,
        held_at=payload.held_at,
        meeting_type=payload.meeting_type,
        participants=payload.participants,
        summary=payload.summary,
        summary_points=payload.summary_points,
        point_due=payload.point_due,
        minutes=payload.minutes,
        actions=payload.actions,
        timezone=settings.timezone,
    )


@router.get("/meetings/{meeting_id}")
def get_meeting(meeting_id: str, db: Database = Depends(get_db)) -> dict:
    return meetings.get_meeting(db, meeting_id)


@router.patch("/meetings/{meeting_id}")
def update_meeting(
    meeting_id: str,
    payload: MeetingPatch,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return meetings.update_meeting(
        db,
        meeting_id,
        title=payload.title,
        held_at=payload.held_at,
        meeting_type=payload.meeting_type,
        participants=payload.participants,
        summary=payload.summary,
        summary_points=payload.summary_points,
        point_due=payload.point_due,
        minutes=payload.minutes,
        actions=payload.actions,
        timezone=settings.timezone,
    )


@router.delete("/meetings/{meeting_id}")
def delete_meeting(meeting_id: str, db: Database = Depends(get_db)) -> dict:
    return meetings.delete_meeting(db, meeting_id)


__all__ = ["router"]
