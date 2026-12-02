"""请求上下文：数据库、配置、工作区、中心客户端。

本机服务没有 Principal：一台机器只服务一位教师。身份来自启动环境，
第一次连上中心后缓存在本地，断网时用缓存并标注"离线"。
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from fastapi import Depends, Request

from app.core.config import Settings
from app.core.db import Database


@dataclass(frozen=True)
class CenterResult:
    """一次中心调用的结果：要么有数据，要么有可展示的原因。"""

    ok: bool
    data: dict | None = None
    error: str = ""


def get_db(request: Request) -> Database:
    return request.app.state.db


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def workspace_root(settings: Settings = Depends(get_settings)) -> Path:
    return settings.workspace_root


def center(request: Request) -> "object":
    return request.app.state.center


__all__ = ["CenterResult", "center", "get_db", "get_settings", "workspace_root"]
