"""账号管理路由：管理员建号、改角色、停用、重置口令、CSV 批量导入。

批量导入的格式只有三列：``账号,姓名,角色``。角色留空按 ``teacher`` 处理；
导入时生成随机口令，返回一次性的"账号→初始口令"清单，由管理员线下发给教师。
中心不留明文口令，也不提供"查看口令"的接口。
"""

from __future__ import annotations

import secrets

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import Principal, get_db, require_admin
from app.core.db import Database
from app.core.errors import AppError
from app.domain import teacher_assignments
from app.domain.auth import service

router = APIRouter(prefix="/api/school", tags=["accounts"])


class TeacherIn(BaseModel):
    account: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=8, max_length=256)
    role: str = Field(default="teacher", max_length=32)


class TeacherPatch(BaseModel):
    name: str | None = Field(default=None, max_length=64)
    role: str | None = Field(default=None, max_length=32)
    status: str | None = Field(default=None, max_length=32)


class PasswordIn(BaseModel):
    password: str = Field(min_length=8, max_length=256)


class ImportIn(BaseModel):
    csv: str = Field(min_length=1, max_length=200_000)


@router.get("/teachers")
def list_teachers(
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
) -> dict:
    return {"items": service.list_teachers(db, principal.school_id)}


@router.post("/teachers")
def create_teacher(
    payload: TeacherIn,
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
) -> dict:
    teacher_id = service.create_teacher(
        db,
        school_id=principal.school_id,
        account=payload.account,
        name=payload.name,
        password=payload.password,
        role=payload.role,
    )
    return {"id": teacher_id}


@router.patch("/teachers/{teacher_id}")
def update_teacher(
    teacher_id: str,
    payload: TeacherPatch,
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
) -> dict:
    return service.update_teacher(
        db,
        principal,
        teacher_id,
        name=payload.name,
        role=payload.role,
        status=payload.status,
    )


@router.post("/teachers/{teacher_id}/password")
def reset_password(
    teacher_id: str,
    payload: PasswordIn,
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
) -> dict:
    return service.set_password(db, principal, teacher_id, payload.password)


@router.post("/teachers/import")
def import_teachers(
    payload: ImportIn,
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
) -> dict:
    created: list[dict] = []
    skipped: list[dict] = []
    for line_no, raw in enumerate(payload.csv.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [part.strip() for part in line.replace("\t", ",").split(",")]
        if line_no == 1 and parts and parts[0].lower() in ("account", "账号"):
            continue  # 表头
        if len(parts) < 2:
            skipped.append({"line": line_no, "reason": "missing_name"})
            continue
        account, name = parts[0], parts[1]
        role = parts[2] if len(parts) > 2 and parts[2] in service.ROLES else "teacher"
        password = secrets.token_urlsafe(9)
        try:
            service.create_teacher(
                db,
                school_id=principal.school_id,
                account=account,
                name=name,
                password=password,
                role=role,
            )
        except AppError as exc:
            skipped.append({"line": line_no, "reason": exc.code})
            continue
        created.append({"account": account.strip().lower(), "name": name, "role": role, "initial_password": password})
    return {"created": created, "skipped": skipped}


class AssignmentImportIn(BaseModel):
    csv: str = Field(min_length=1, max_length=200_000)


@router.post("/assignments/import")
def import_assignments(
    payload: AssignmentImportIn,
    principal: Principal = Depends(require_admin),
    db: Database = Depends(get_db),
) -> dict:
    """批量导入任职关系；表头：账号,班级,学科,职责,生效日期,失效日期。"""
    accounts = {str(item["account"]) for item in service.list_teachers(db, principal.school_id)}
    grouped: dict[str, list[dict]] = {}
    skipped = []
    for line_no, raw in enumerate(payload.csv.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [part.strip() for part in line.replace("\t", ",").split(",")]
        if line_no == 1 and parts and parts[0].lower() in ("account", "账号"):
            continue
        if len(parts) < 4:
            skipped.append({"line": line_no, "reason": "缺少账号/班级/学科/职责"})
            continue
        account, class_name, subject, role = parts[:4]
        if account not in accounts:
            skipped.append({"line": line_no, "reason": "账号不存在：" + account})
            continue
        if role not in teacher_assignments.ROLES:
            skipped.append({"line": line_no, "reason": "未知职责：" + role})
            continue
        grouped.setdefault(account, []).append({
            "class_name": class_name, "subject": subject, "role": role,
            "valid_from": parts[4] if len(parts) > 4 else "",
            "valid_to": parts[5] if len(parts) > 5 else "",
        })
    saved = 0
    for account, rows in grouped.items():
        teacher_assignments.replace_account(db, principal.school_id, account, rows, source="manual")
        saved += len(rows)
    return {"saved": saved, "accounts": len(grouped), "skipped": skipped}
