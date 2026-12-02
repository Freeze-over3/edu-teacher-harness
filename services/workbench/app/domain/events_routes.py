"""事件与审计的 HTTP 适配层。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request

from app.api.deps import get_db, get_settings
from app.core.config import Settings
from app.core.db import Database
from app.domain import audit, events, state
from app.domain.center import Center

router = APIRouter(prefix="/api", tags=["events"])


@router.get("/events")
def list_events(
    unread: bool = Query(default=False),
    limit: int = Query(default=100, ge=1, le=500),
    db: Database = Depends(get_db),
) -> dict:
    return {"items": events.list_items(db, limit=limit, unread_only=unread)}


@router.post("/events/sync")
def sync_events(
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    center: Center = request.app.state.center
    token = state.session(db, settings)["token"]
    return events.sync(db, center, token)


@router.post("/events/{event_id}/read")
def read_event(
    event_id: str,
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    center: Center = request.app.state.center
    token = state.session(db, settings)["token"]
    return events.ack(db, center, token, event_id)


@router.get("/audit")
def list_audit(
    action: str = Query(default="", max_length=120),
    limit: int = Query(default=100, ge=1, le=500),
    db: Database = Depends(get_db),
) -> dict:
    return {
        "items": audit.query(db, action=action, limit=limit),
        "pending_upload": audit.pending_count(db),
    }


@router.post("/audit/flush")
def flush_audit(
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    center: Center = request.app.state.center
    token = state.session(db, settings)["token"]
    return audit.flush(db, center, token)
