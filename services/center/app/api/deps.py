"""请求身份：登录会话 + 教师 + 本校。

校内中心按"一所学校一套部署"设计：库里只有一所学校（`schools` 一行），
因此身份里不再出现学校编码选择，也没有跨校查询。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from fastapi import Depends, Request

from app.core.clock import is_past
from app.core.db import Database, Row
from app.core.errors import Forbidden, Unauthorized
from app.core.security import hash_token


@dataclass(frozen=True)
class Principal:
    session_id: str
    teacher: Row
    school: Row

    @property
    def teacher_id(self) -> str:
        return str(self.teacher["id"])

    @property
    def school_id(self) -> str:
        return str(self.school["id"])

    @property
    def display_name(self) -> str:
        return str(self.teacher["name"])

    @property
    def is_admin(self) -> bool:
        return self.teacher.get("role") == "school_admin"


def get_db(request: Request) -> Database:
    return request.app.state.db


def get_settings(request: Request) -> Any:
    return request.app.state.settings


def bearer_token(request: Request) -> str:
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip()
    return ""


def request_token(request: Request) -> str:
    """Bearer 优先，其次 cookie：启动器与工具用 Bearer，浏览器用 cookie。"""
    token = bearer_token(request)
    if token:
        return token
    cookie_name = request.app.state.settings.cookie_name
    return request.cookies.get(cookie_name, "")


def load_principal(db: Database, token: str) -> Principal:
    if not token:
        raise Unauthorized()
    row = db.query_one(
        """SELECT s.id AS session_id, s.expires_at, s.revoked_at,
                  t.id AS teacher_id, t.school_id, t.account, t.name AS teacher_name,
                  t.role, t.status AS teacher_status,
                  sc.id AS school_row_id, sc.code AS school_code, sc.name AS school_name, sc.stage
             FROM auth_sessions s
             JOIN teachers t ON t.id = s.teacher_id
             JOIN schools sc ON sc.id = s.school_id
            WHERE s.token_hash = ?""",
        (hash_token(token),),
    )
    if row is None or row["revoked_at"] is not None or row["teacher_status"] != "active":
        raise Unauthorized()
    if is_past(str(row["expires_at"])):
        raise Unauthorized("会话已过期，请重新登录")
    teacher = {
        "id": row["teacher_id"],
        "school_id": row["school_id"],
        "account": row["account"],
        "name": row["teacher_name"],
        "role": row["role"],
        "status": row["teacher_status"],
    }
    school = {
        "id": row["school_row_id"],
        "code": row["school_code"],
        "name": row["school_name"],
        "stage": row["stage"],
    }
    return Principal(session_id=str(row["session_id"]), teacher=teacher, school=school)


def current_principal(
    request: Request,
    db: Database = Depends(get_db),
) -> Principal:
    return load_principal(db, request_token(request))


def require_admin(principal: Principal = Depends(current_principal)) -> Principal:
    if not principal.is_admin:
        raise Forbidden("仅学校管理员可以执行此操作")
    return principal


__all__ = [
    "Principal",
    "bearer_token",
    "current_principal",
    "get_db",
    "get_settings",
    "load_principal",
    "request_token",
    "require_admin",
]
