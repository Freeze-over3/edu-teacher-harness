"""录音卡 → 会议记录：本机代理与导入。

录音的令牌与调用都在中心；本机服务只做三件事：列录音、看详情、把选中的转写/摘要
写进本机会议记录（摘要分点需教师确认后才转为待办，不自动派发）。
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, Request

from app.api.deps import get_db, get_settings
from app.core.config import Settings
from app.core.db import Database
from app.core.errors import AppError
from app.domain import meetings, state
from app.domain.center import Center

router = APIRouter(prefix="/api", tags=["recording"])


def _center(request: Request) -> Center:
    return request.app.state.center


def _token(db: Database, settings: Settings) -> str:
    return state.session(db, settings)["token"]


@router.get("/meetings/recordings")
def list_recordings(
    limit: int = Query(default=20, ge=1, le=50),
    request: Request = None,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    result = _center(request).get(f"/api/meetings/recordings?limit={limit}", _token(db, settings))
    if not result.ok or result.data is None:
        raise AppError(502, "recording_unavailable", result.error or "录音服务不可用")
    return result.data


@router.get("/meetings/recordings/{record_id}")
def read_recording(
    record_id: str,
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    result = _center(request).get(f"/api/meetings/recordings/{record_id}", _token(db, settings), params=None)
    if not result.ok or result.data is None:
        raise AppError(502, "recording_unavailable", result.error or "录音服务不可用")
    return result.data


def _import_detail(request: Request, db: Database, settings: Settings, record_id: str) -> dict:
    result = _center(request).get(f"/api/meetings/recordings/{record_id}", _token(db, settings))
    if not result.ok or result.data is None:
        raise AppError(502, "recording_unavailable", result.error or "录音服务不可用")
    detail = result.data
    record = detail.get("record") or {}
    transcript = detail.get("transcript") or {}
    summary = detail.get("summary") or {}

    minutes = str(transcript.get("text") or "").strip()
    if not minutes:
        segments = transcript.get("segments") or []
        minutes = "\n".join(str(item.get("text", "")) for item in segments if isinstance(item, dict)).strip()
    if not minutes:
        raise AppError(400, "recording_empty", "这条录音还没有转写文本")

    actions = []
    for item in summary.get("actionItems") or []:
        if isinstance(item, str):
            actions.append({"text": item})
        elif isinstance(item, dict):
            actions.append(
                {
                    "text": str(item.get("text") or item.get("content") or ""),
                    "owner": str(item.get("owner") or ""),
                    "due": str(item.get("due") or item.get("dueDate") or ""),
                }
            )
    points = []
    for key in ("bullets", "keyPoints", "key_points", "points", "items", "highlights"):
        value = summary.get(key)
        if isinstance(value, list):
            points = value
            break
    if not points and isinstance(summary.get("sections"), list):
        for section in summary["sections"]:
            if isinstance(section, dict):
                for key in ("points", "bullets", "items"):
                    if isinstance(section.get(key), list):
                        points.extend(section[key])
    summary_points = []
    for item in points:
        text = item.get("text") or item.get("content") if isinstance(item, dict) else item
        if str(text or "").strip():
            summary_points.append(str(text).strip())
    held_at = ""
    recorded = record.get("recordedAt")
    if isinstance(recorded, (int, float)):
        held_at = datetime.fromtimestamp(recorded / 1000, tz=timezone.utc).astimezone().date().isoformat()
    title = meetings.suggest_title(
        minutes,
        summary=str(summary.get("oneLine") or ""),
        held_at=held_at,
        meeting_type=str(summary.get("meetingType") or record.get("meetingType") or ""),
    ) or str(record.get("fileName") or "").strip() or f"录音会议 {held_at or ''}".strip()

    return meetings.create_meeting(
        db,
        title=title,
        minutes=minutes,
        held_at=held_at,
        summary=str(summary.get("oneLine") or ""),
        summary_points=summary_points,
        source_record_id=record_id,
        actions=[item for item in actions if item["text"]],
        timezone=settings.timezone,
    )


@router.post("/meetings/recordings/{record_id}/import")
def import_recording(
    record_id: str,
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return _import_detail(request, db, settings, record_id)


@router.post("/meetings/recordings/sync")
def sync_recordings(
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """登录后自动同步当前录音账号下的新录音。"""
    result = _center(request).get("/api/meetings/recordings?limit=50", _token(db, settings))
    if not result.ok or result.data is None:
        return {
            "imported": 0,
            "skipped": 0,
            "available": False,
            "message": result.error or "录音服务暂不可用",
        }
    imported = 0
    skipped = 0
    for item in result.data.get("items", []):
        record_id = str(item.get("recordId") or "")
        if not record_id:
            continue
        if db.query_one("SELECT id FROM meetings WHERE source_record_id = ?", (record_id,)):
            skipped += 1
            continue
        try:
            _import_detail(request, db, settings, record_id)
            imported += 1
        except AppError:
            skipped += 1
    return {"imported": imported, "skipped": skipped, "available": True}
