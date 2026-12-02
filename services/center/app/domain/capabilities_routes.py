"""能力包路由：教师读有效列表，管理员按学校开关。"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.deps import Principal, current_principal, get_db, require_admin
from app.core.db import Database
from app.domain import capabilities

router = APIRouter(prefix="/api", tags=["capabilities"])


class ToggleIn(BaseModel):
    enabled: bool


@router.get("/capabilities")
def list_capabilities(
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
) -> dict:
    return {"items": capabilities.list_effective(db, principal)}


@router.put("/school/capabilities/{key}")
def set_capability(
    key: str,
    payload: ToggleIn,
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
) -> dict:
    return capabilities.set_enabled(db, principal, key, payload.enabled)
