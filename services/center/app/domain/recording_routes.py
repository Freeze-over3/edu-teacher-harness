"""录音卡路由：管理员绑定账号，教师读取自己的录音。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.api.deps import Principal, current_principal, get_db, get_settings, require_admin
from app.core.config import Settings
from app.core.db import Database
from app.domain import recording

router = APIRouter(prefix="/api", tags=["recording"])


class BindIn(BaseModel):
    account: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=6, max_length=128)


@router.post("/school/teachers/{teacher_id}/recording-account")
def bind_account(
    teacher_id: str,
    payload: BindIn,
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return recording.bind(
        db, settings, principal, teacher_id=teacher_id, account=payload.account, password=payload.password
    )


@router.delete("/school/teachers/{teacher_id}/recording-account")
def unbind_account(
    teacher_id: str,
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
) -> dict:
    return recording.unbind(db, principal, teacher_id)


@router.get("/meetings/recordings")
def list_recordings(
    limit: int = Query(default=20, ge=1, le=50),
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return recording.recordings(db, settings, principal, limit=limit)


@router.get("/meetings/recordings/{record_id}")
def read_recording(
    record_id: str,
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return recording.recording_detail(db, settings, principal, record_id)
