"""测试装配：每个用例一个临时数据目录与一个已迁移、已播种的校内中心。"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

ADMIN_ACCOUNT = "admin01"
ADMIN_PASSWORD = "edu-admin-2026"
TEACHER_PASSWORD = "edu-teacher-2026"
DEMO_TEACHER_PASSWORD = "123456"


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        app_name="测试中心",
        data_dir=tmp_path,
        db_path=tmp_path / "center.db",
        secret_key="test-secret-key",
        admin_account=ADMIN_ACCOUNT,
        admin_password=ADMIN_PASSWORD,
        school_name="测试学校",
        school_code="test-school",
        seed_on_start=True,
        log_level="WARNING",
    )


@pytest.fixture
def client(settings):
    app = create_app(settings)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def _reset_login_limiter():
    """登录限流是进程级单例：测试请求的来源 IP 恒为 testclient，
    不清空会在第 30 次登录后把后续用例全部判成 429。"""
    from app.domain.auth.routes import _login_limiter

    _login_limiter.reset()
    yield


@pytest.fixture
def admin(client):
    return _login(client, ADMIN_ACCOUNT, ADMIN_PASSWORD)


@pytest.fixture
def teacher(client):
    return _login(client, "teacher01", DEMO_TEACHER_PASSWORD)


@pytest.fixture
def make_teacher(client, admin):
    """管理员创建一个新教师并返回其登录凭据。"""

    def _make(account: str, name: str, password: str = TEACHER_PASSWORD, role: str = "teacher") -> dict:
        response = client.post(
            "/api/school/teachers",
            json={"account": account, "name": name, "password": password, "role": role},
            headers=admin["headers"],
        )
        assert response.status_code == 200, response.text
        return _login(client, account, password)

    return _make


def _login(client: TestClient, account: str, password: str) -> dict:
    response = client.post(
        "/api/auth/login",
        json={"account": account, "password": password, "client": "test"},
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    return {
        "token": payload["token"],
        "teacher": payload["teacher"],
        "school": payload["school"],
        "headers": {"Authorization": f"Bearer {payload['token']}"},
    }
