"""本机服务健康检查。

返回"能不能用"的三个事实：数据库是否可写、工作区是否可达、中心是否连得上。
中心连不上不算不健康——断网仍要能查个人资料、改课程包。
"""

from __future__ import annotations

from fastapi import APIRouter, Request

from app import __version__

router = APIRouter(tags=["health"])


@router.get("/api/health")
def health(request: Request) -> dict:
    settings = request.app.state.settings
    database = request.app.state.db
    try:
        database.scalar("SELECT 1")
        db_ok = True
    except Exception:  # 数据库不可用时仍然要能回答，让启动器知道该报什么错
        db_ok = False
    return {
        "ok": db_ok,
        "app": settings.app_name,
        "version": __version__,
        "db": db_ok,
        "workspace_root": str(settings.workspace_root),
        "workspace_exists": settings.workspace_root.is_dir(),
        "center_configured": bool(settings.center_url),
        "center_reachable": request.app.state.center_reachable,
    }
