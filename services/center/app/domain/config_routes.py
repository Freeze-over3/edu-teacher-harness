"""教师端启动时拉取的配置：能力包、模型名、检索参数、待读事件数。

这一份响应是教师端离线缓存的来源：能连中心就整份刷新，连不上就用上次缓存，
并在界面标注"配置来自缓存"。所以它必须小、稳定、无副作用。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from app import __version__
from app.api.deps import Principal, current_principal, get_db, get_settings
from app.core.config import Settings
from app.core.db import Database
from app.domain import capabilities, events

router = APIRouter(prefix="/api", tags=["config"])


@router.get("/config")
def read_config(
    request: Request,
    principal: Principal = Depends(current_principal),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    embedder = request.app.state.embedder
    return {
        "app": settings.app_name,
        "version": __version__,
        "school": principal.school,
        "teacher": {
            "id": principal.teacher_id,
            "account": principal.teacher["account"],
            "name": principal.teacher["name"],
            "role": principal.teacher["role"],
        },
        "model": {
            "name": settings.llm_model,
            "configured": bool(settings.llm_base_url and settings.llm_api_key),
            "gateway": "/api/llm",
        },
        "retrieval": {
            "top_k": settings.retrieve_top_k,
            "embedding": embedder.name,
            "semantic": embedder.name != "hashing-v1",
        },
        "audit_retention_days": settings.audit_retention_days,
        "capabilities": capabilities.list_effective(db, principal),
        "pending_events": len(events.pending(db, principal.teacher_id, limit=50)),
    }
