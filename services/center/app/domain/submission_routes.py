"""教师投稿路由：教师提交与查看自己的投稿，管理员审核。

教师没有任何直接写知识库的接口；唯一的写入口是投稿，审核通过后由管理员身份入库。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.api.deps import Principal, current_principal, get_db, get_settings, require_admin
from app.core.config import Settings
from app.core.db import Database
from app.core.errors import Forbidden
from app.domain.knowledge import submissions

router = APIRouter(prefix="/api/kb/submissions", tags=["knowledge"])


class SubmitIn(BaseModel):
    corpus: str = Field(default="school", max_length=16)
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1)
    source: str = Field(default="", max_length=200)


class ReviewIn(BaseModel):
    note: str = Field(default="", max_length=500)
    permission: str = Field(default="", max_length=16)


@router.post("")
def submit(
    payload: SubmitIn,
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
) -> dict:
    return submissions.submit(
        db,
        principal,
        corpus=payload.corpus,
        title=payload.title,
        body=payload.body,
        source=payload.source,
    )


@router.get("/mine")
def my_submissions(
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
) -> dict:
    return {"items": submissions.list_mine(db, principal)}


@router.get("")
def list_submissions(
    status: str = Query(default="pending", max_length=16),
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
) -> dict:
    return {"items": submissions.list_pending(db, status=status)}


@router.get("/{submission_id}")
def read_submission(
    submission_id: str,
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
) -> dict:
    item = submissions.get(db, submission_id)
    if not principal.is_admin and item["teacher_id"] != principal.teacher_id:
        raise Forbidden("只能查看自己的投稿")
    return item


@router.post("/{submission_id}/approve")
def approve(
    submission_id: str,
    payload: ReviewIn,
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return submissions.approve(
        db,
        settings,
        principal,
        submission_id,
        note=payload.note,
        permission=payload.permission,
    )


@router.post("/{submission_id}/reject")
def reject(
    submission_id: str,
    payload: ReviewIn,
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
) -> dict:
    return submissions.reject(db, principal, submission_id, note=payload.note)
