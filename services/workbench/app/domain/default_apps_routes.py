"""默认打开方式：告诉页面这台电脑上会用哪个程序打开该类文件，以及它的图标。"""

from __future__ import annotations

from fastapi import APIRouter, Query

from app.domain import default_apps

router = APIRouter(prefix="/api", tags=["default-apps"])


@router.get("/default-apps")
def list_default_apps(exts: str = Query(".docx,.html")) -> dict:
    """按扩展名返回本机默认打开程序与图标（PNG 的 data URL）。"""
    wanted = [item.strip() for item in str(exts).split(",") if item.strip()][:8]
    return default_apps.resolve_default_apps(tuple(wanted))
