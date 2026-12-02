"""身份：学校账号登录、令牌、停用即拒绝、单校部署不需要学校编码。"""

from __future__ import annotations

from app.domain.auth import service as auth_service


def test_login_returns_teacher_and_school(client):
    response = client.post(
        "/api/auth/login", json={"account": "teacher01", "password": "edu-teacher-2026"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["teacher"]["name"] == "张老师"
    assert body["school"]["code"] == "test-school"
    assert body["expires_at"]


def test_login_is_case_insensitive_on_account(client):
    response = client.post(
        "/api/auth/login", json={"account": "  Teacher01 ", "password": "edu-teacher-2026"}
    )
    assert response.status_code == 200


def test_wrong_password_and_unknown_account_are_indistinguishable(client):
    wrong = client.post("/api/auth/login", json={"account": "teacher01", "password": "nope"})
    unknown = client.post("/api/auth/login", json={"account": "ghost", "password": "nope"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_me_requires_token(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_me_returns_identity(client, teacher):
    body = client.get("/api/auth/me", headers=teacher["headers"]).json()
    assert body["teacher"]["account"] == "teacher01"
    assert body["school"]["name"] == "测试学校"


def test_logout_revokes_session(client, teacher):
    assert client.post("/api/auth/logout", headers=teacher["headers"]).status_code == 200
    assert client.get("/api/auth/me", headers=teacher["headers"]).status_code == 401


def test_disabled_teacher_is_rejected_immediately(client, teacher, admin):
    teacher_id = teacher["teacher"]["id"]
    response = client.patch(
        f"/api/school/teachers/{teacher_id}", json={"status": "disabled"}, headers=admin["headers"]
    )
    assert response.status_code == 200
    assert client.get("/api/auth/me", headers=teacher["headers"]).status_code == 401
    relogin = client.post(
        "/api/auth/login", json={"account": "teacher01", "password": "edu-teacher-2026"}
    )
    assert relogin.status_code == 401


def test_expired_session_is_rejected(client, teacher):
    db = client.app.state.db
    db.execute(
        "UPDATE auth_sessions SET expires_at = '2020-01-01T00:00:00+00:00' WHERE revoked_at IS NULL"
    )
    response = client.get("/api/auth/me", headers=teacher["headers"])
    assert response.status_code == 401
    assert response.json()["error"]["message"] == "会话已过期，请重新登录"


def test_school_row_is_created_once(client):
    db = client.app.state.db
    assert db.scalar("SELECT COUNT(*) FROM schools") == 1
    assert db.scalar("SELECT COUNT(*) FROM teachers WHERE role = 'school_admin'") == 1


def test_ensure_school_is_idempotent(client, settings):
    db = client.app.state.db
    first = auth_service.ensure_school(db, settings)
    second = auth_service.ensure_school(db, settings)
    assert first == second
    assert db.scalar("SELECT COUNT(*) FROM teachers WHERE role = 'school_admin'") == 1


def test_ensure_school_renames_school_from_config(client, settings):
    db = client.app.state.db
    updated = settings.__class__(**{**settings.__dict__, "school_name": "改名后的学校"})
    school = auth_service.ensure_school(db, updated)
    assert school["name"] == "改名后的学校"
