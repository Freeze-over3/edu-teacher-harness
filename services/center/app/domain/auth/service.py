"""登录、会话与账号管理。

三条规则：

1. 登录失败不区分"账号不存在"和"口令错误"，避免枚举账号；
2. 令牌只存哈希，明文只出现在登录响应里；
3. 教师停用、会话撤销、会话过期都走同一条拒绝路径：401，不带原因差异。

账号由学校统一建（管理员在控制台或 CSV 导入），教师端没有注册入口，
也没有"用第三方账号登录"这条路（ADR-0007）。
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import timedelta

from app.api.deps import Principal
from app.core.clock import after_hours, after_minutes, now, now_iso, parse_iso, to_iso
from app.core.config import Settings
from app.core.db import Database, Row
from app.core.errors import BadRequest, Conflict, NotFound, TooManyAttempts, Unauthorized
from app.core.security import MIN_PASSWORD_LENGTH, hash_password, hash_token, issue_token, verify_password
from app.domain import audit

DEFAULT_CLIENT = "unknown"
ROLES = ("teacher", "school_admin")


@dataclass(frozen=True)
class LoginResult:
    token: str
    expires_at: str
    teacher: dict
    school: dict


def ensure_school(db: Database, settings: Settings) -> dict:
    """首次启动写入本校与管理员账号；重复启动不改任何已有数据。"""
    school = db.query_one("SELECT id, code, name, stage FROM schools LIMIT 1")
    if school is None:
        school_id = uuid.uuid4().hex
        db.execute(
            """INSERT INTO schools (id, code, name, stage, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            (school_id, settings.school_code, settings.school_name, settings.school_stage, now_iso()),
        )
        admin_id = uuid.uuid4().hex
        stamp = now_iso()
        db.execute(
            """INSERT INTO teachers
                   (id, school_id, account, name, role, password_hash, status, created_at, updated_at)
               VALUES (?, ?, ?, ?, 'school_admin', ?, 'active', ?, ?)""",
            (
                admin_id,
                school_id,
                settings.admin_account.strip().lower(),
                "学校管理员",
                hash_password(settings.admin_password),
                stamp,
                stamp,
            ),
        )
        audit.record(db, school_id=school_id, teacher_id=admin_id, action="school.initialized")
        return {"id": school_id, "code": settings.school_code, "name": settings.school_name, "stage": settings.school_stage}

    school_id = str(school["id"])
    # 配置里改了校名/编码时以配置为准，避免"装完才发现名字写错"要重装。
    if str(school["name"]) != settings.school_name or str(school["code"]) != settings.school_code:
        db.execute(
            "UPDATE schools SET name = ?, code = ?, stage = ? WHERE id = ?",
            (settings.school_name, settings.school_code, settings.school_stage, school_id),
        )
        school = db.query_one("SELECT id, code, name, stage FROM schools WHERE id = ?", (school_id,))
    if db.query_one("SELECT id FROM teachers WHERE school_id = ? AND role = 'school_admin'", (school_id,)) is None:
        create_teacher(
            db,
            school_id=school_id,
            account=settings.admin_account,
            name="学校管理员",
            password=settings.admin_password,
            role="school_admin",
        )
    return {"id": school_id, "code": str(school["code"]), "name": str(school["name"]), "stage": str(school["stage"])}


def login(
    db: Database,
    settings: Settings,
    *,
    account: str,
    password: str,
    client: str = DEFAULT_CLIENT,
) -> LoginResult:
    normalized = account.strip().lower()
    if not normalized or not password:
        raise Unauthorized("账号或口令不正确")
    _assert_not_locked(db, settings, normalized)

    row = db.query_one(
        """SELECT t.id, t.school_id, t.account, t.name, t.role, t.password_hash, t.status,
                  s.code AS school_code, s.name AS school_name, s.stage
             FROM teachers t
             JOIN schools s ON s.id = t.school_id
            WHERE lower(t.account) = ?""",
        (normalized,),
    )
    if row is None or row["status"] != "active":
        _record_failure(db, settings, normalized)
        raise Unauthorized("账号或口令不正确")

    if not verify_password(password, str(row["password_hash"])):
        audit.record(
            db,
            school_id=str(row["school_id"]),
            teacher_id=str(row["id"]),
            action="auth.login_failed",
            subject=str(row["id"]),
        )
        _record_failure(db, settings, normalized)
        raise Unauthorized("账号或口令不正确")

    _clear_failures(db, normalized)

    token, token_hash = issue_token()
    session_id = uuid.uuid4().hex
    expires_at = after_hours(settings.session_hours)
    db.execute(
        """INSERT INTO auth_sessions
               (id, token_hash, teacher_id, school_id, client, created_at, expires_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (session_id, token_hash, row["id"], row["school_id"], client, now_iso(), expires_at),
    )
    audit.record(
        db,
        school_id=str(row["school_id"]),
        teacher_id=str(row["id"]),
        action="auth.login",
        subject=session_id,
        detail={"client": client},
    )
    return LoginResult(
        token=token,
        expires_at=expires_at,
        teacher=_teacher_view(row),
        school={
            "id": str(row["school_id"]),
            "code": str(row["school_code"]),
            "name": str(row["school_name"]),
            "stage": str(row["stage"]),
        },
    )


def logout(db: Database, principal: Principal) -> None:
    db.execute(
        "UPDATE auth_sessions SET revoked_at = ? WHERE id = ?",
        (now_iso(), principal.session_id),
    )
    audit.record(
        db,
        school_id=principal.school_id,
        teacher_id=principal.teacher_id,
        action="auth.logout",
        subject=principal.session_id,
    )


def revoke_teacher_sessions(db: Database, teacher_id: str) -> int:
    """停用教师时撤销其全部会话；账号本身的 status 由调用方修改。"""
    return db.execute(
        "UPDATE auth_sessions SET revoked_at = ? WHERE teacher_id = ? AND revoked_at IS NULL",
        (now_iso(), teacher_id),
    )


def snapshot(principal: Principal) -> dict:
    return {
        "teacher": {
            "id": principal.teacher_id,
            "account": principal.teacher["account"],
            "name": principal.teacher["name"],
            "role": principal.teacher["role"],
        },
        "school": principal.school,
    }


def create_teacher(
    db: Database,
    *,
    school_id: str,
    account: str,
    name: str,
    password: str,
    role: str = "teacher",
    allow_weak_password: bool = False,
) -> str:
    clean_account = (account or "").strip().lower()
    clean_name = (name or "").strip()
    if not clean_account or not clean_name:
        raise BadRequest("账号与姓名不能为空", code="missing_field")
    if role not in ROLES:
        raise BadRequest("角色只能是 teacher 或 school_admin", code="bad_role")
    if not allow_weak_password and len(password) < MIN_PASSWORD_LENGTH:
        raise BadRequest(f"口令至少 {MIN_PASSWORD_LENGTH} 位", code="weak_password")
    if db.query_one("SELECT id FROM teachers WHERE school_id = ? AND lower(account) = ?", (school_id, clean_account)):
        raise Conflict("账号已存在", code="account_exists")
    teacher_id = uuid.uuid4().hex
    stamp = now_iso()
    db.execute(
        """INSERT INTO teachers
               (id, school_id, account, name, role, password_hash, status, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, 'active', ?, ?)""",
        (teacher_id, school_id, clean_account, clean_name, role, hash_password(password, allow_weak=allow_weak_password), stamp, stamp),
    )
    audit.record(
        db,
        school_id=school_id,
        teacher_id=teacher_id,
        action="account.created",
        subject=teacher_id,
        detail={"account": clean_account, "role": role},
    )
    return teacher_id


def ensure_demo_password(db: Database, *, school_id: str, account: str, password: str) -> None:
    """开发/演示种子专用：确保演示账号口令为约定演示口令，并清除该账号的登录锁定。

    正式建号与改密仍走 12 位口令策略；这里仅供 EDU_SEED_ON_START=1 的本地演示/验收环境使用。
    """
    clean_account = (account or "").strip().lower()
    row = db.query_one(
        "SELECT id, password_hash FROM teachers WHERE school_id = ? AND lower(account) = ?",
        (school_id, clean_account),
    )
    if row is None:
        return
    if not verify_password(password, str(row["password_hash"])):
        db.execute(
            "UPDATE teachers SET password_hash = ?, updated_at = ? WHERE id = ?",
            (hash_password(password, allow_weak=True), now_iso(), row["id"]),
        )
    db.execute("DELETE FROM login_attempts WHERE account_key = ?", (clean_account,))


def list_teachers(db: Database, school_id: str) -> list[dict]:
    rows = db.query(
        """SELECT id, account, name, role, status, created_at, updated_at
             FROM teachers WHERE school_id = ? ORDER BY role, account""",
        (school_id,),
    )
    return [
        {
            "id": str(row["id"]),
            "account": str(row["account"]),
            "name": str(row["name"]),
            "role": str(row["role"]),
            "status": str(row["status"]),
            "created_at": str(row["created_at"]),
            "updated_at": str(row["updated_at"]),
        }
        for row in rows
    ]


def get_teacher(db: Database, school_id: str, teacher_id: str) -> Row:
    row = db.query_one("SELECT * FROM teachers WHERE id = ? AND school_id = ?", (teacher_id, school_id))
    if row is None:
        raise NotFound("教师")
    return row


def update_teacher(
    db: Database,
    principal: Principal,
    teacher_id: str,
    *,
    name: str | None = None,
    role: str | None = None,
    status: str | None = None,
) -> dict:
    row = get_teacher(db, principal.school_id, teacher_id)
    if teacher_id == principal.teacher_id and status == "disabled":
        raise BadRequest("不能停用自己的账号", code="self_disable")
    if teacher_id == principal.teacher_id and role and role != "school_admin":
        raise BadRequest("不能取消自己的管理员角色", code="self_demote")
    if role is not None and role not in ROLES:
        raise BadRequest("角色只能是 teacher 或 school_admin", code="bad_role")
    if status is not None and status not in ("active", "disabled"):
        raise BadRequest("状态只能是 active 或 disabled", code="bad_status")

    fields: list[str] = []
    params: list[object] = []
    if name is not None and name.strip() and name.strip() != str(row["name"]):
        fields.append("name = ?")
        params.append(name.strip())
    if role is not None and role != str(row["role"]):
        fields.append("role = ?")
        params.append(role)
    if status is not None and status != str(row["status"]):
        fields.append("status = ?")
        params.append(status)
    if fields:
        fields.append("updated_at = ?")
        params.extend([now_iso(), teacher_id])
        db.execute(f"UPDATE teachers SET {', '.join(fields)} WHERE id = ?", params)
        if status == "disabled":
            revoke_teacher_sessions(db, teacher_id)
        audit.record(
            db,
            school_id=principal.school_id,
            teacher_id=principal.teacher_id,
            action="account.updated",
            subject=teacher_id,
            detail={"status": status, "role": role},
        )
    return next(item for item in list_teachers(db, principal.school_id) if item["id"] == teacher_id)


def set_password(db: Database, principal: Principal, teacher_id: str, password: str) -> dict:
    get_teacher(db, principal.school_id, teacher_id)
    if len(password) < MIN_PASSWORD_LENGTH:
        raise BadRequest(f"口令至少 {MIN_PASSWORD_LENGTH} 位", code="weak_password")
    db.execute(
        "UPDATE teachers SET password_hash = ?, updated_at = ? WHERE id = ?",
        (hash_password(password), now_iso(), teacher_id),
    )
    revoke_teacher_sessions(db, teacher_id)
    audit.record(
        db,
        school_id=principal.school_id,
        teacher_id=principal.teacher_id,
        action="account.password_reset",
        subject=teacher_id,
    )
    return {"id": teacher_id, "password_reset": True, "sessions_revoked": True}


def _assert_not_locked(db: Database, settings: Settings, account_key: str) -> None:
    row = db.query_one(
        "SELECT locked_until FROM login_attempts WHERE account_key = ?", (account_key,)
    )
    if row and row["locked_until"] and parse_iso(str(row["locked_until"])) > now():
        raise TooManyAttempts(f"登录失败次数过多，请 {settings.login_lock_minutes} 分钟后再试")


def _record_failure(db: Database, settings: Settings, account_key: str) -> None:
    stamp = now()
    window = timedelta(minutes=settings.login_lock_minutes)
    _prune_stale_attempts(db)
    row = db.query_one("SELECT * FROM login_attempts WHERE account_key = ?", (account_key,))
    if row is None:
        db.execute(
            """INSERT INTO login_attempts (account_key, failures, first_failed_at)
               VALUES (?, 1, ?)""",
            (account_key, now_iso()),
        )
        return
    first = parse_iso(str(row["first_failed_at"]))
    if stamp - first >= window:
        failures = 1
        first_iso = now_iso()
    else:
        failures = int(row["failures"]) + 1
        first_iso = str(row["first_failed_at"])
    locked_until = after_minutes(settings.login_lock_minutes) if failures >= settings.login_max_failures else None
    db.execute(
        """UPDATE login_attempts
              SET failures = ?, first_failed_at = ?, locked_until = ?
            WHERE account_key = ?""",
        (failures, first_iso, locked_until, account_key),
    )


def _clear_failures(db: Database, account_key: str) -> None:
    db.execute("DELETE FROM login_attempts WHERE account_key = ?", (account_key,))


def _prune_stale_attempts(db: Database) -> None:
    """清理过期尝试记录，避免对不存在账号的反复试探造成无界增长。"""
    cutoff = to_iso(now() - timedelta(days=1))
    db.execute("DELETE FROM login_attempts WHERE first_failed_at < ?", (cutoff,))


def _teacher_view(row: Row) -> dict:
    return {
        "id": str(row["id"]),
        "account": str(row["account"]),
        "name": str(row["name"]),
        "role": str(row["role"]),
    }


__all__ = [
    "LoginResult",
    "ROLES",
    "create_teacher",
    "ensure_school",
    "get_teacher",
    "list_teachers",
    "login",
    "logout",
    "revoke_teacher_sessions",
    "set_password",
    "snapshot",
    "update_teacher",
]
