"""健康检查：给容器探针、启动脚本与管理首页用，不返回任何账号信息。"""

from __future__ import annotations

from fastapi import APIRouter, Request

from app import __version__

router = APIRouter(tags=["health"])


@router.get("/api/health")
def health(request: Request) -> dict:
    settings = request.app.state.settings
    school = request.app.state.school or {}
    return {
        "ok": True,
        "app": settings.app_name,
        "version": __version__,
        "school": school.get("name", ""),
        "school_code": school.get("code", ""),
        "model_configured": bool(settings.llm_base_url and settings.llm_api_key),
        "embedding": request.app.state.embedder.name,
        "semantic": request.app.state.embedder.name != "hashing-v1",
    }
