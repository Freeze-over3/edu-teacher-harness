"""启动守卫上报：教师端组合自检结果写进审计，学校可查。

守卫在教师机器上决定要不要把某行改回启用；云服务只记录发生了什么，
不参与判断——组合层是产品的一部分，不随学校配置漂移。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import Principal, current_principal, get_db, require_admin
from app.core.db import Database
from app.domain import audit

router = APIRouter(prefix="/api", tags=["guard"])


class Finding(BaseModel):
    id: str
    status: str
    message: str = ""


class GuardReport(BaseModel):
    findings: list[Finding] = Field(default_factory=list)
    profile: str = "edu"


@router.post("/guard/events")
def report_guard_event(
    payload: GuardReport,
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
) -> dict:
    for finding in payload.findings:
        audit.record(
            db,
            school_id=principal.school_id,
            teacher_id=principal.teacher_id,
            action="harness.guard",
            subject=finding.id,
            detail={"status": finding.status, "message": finding.message, "profile": payload.profile},
        )
    return {"recorded": len(payload.findings)}


@router.get("/school/guard-events")
def list_guard_events(
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
) -> dict:
    rows = db.query(
        """SELECT id, teacher_id, subject, detail, created_at FROM audit_log
            WHERE school_id = ? AND action = 'harness.guard'
            ORDER BY created_at DESC LIMIT 100""",
        (principal.school_id,),
    )
    return {"items": [dict(row) for row in rows]}


__all__ = ["router"]
