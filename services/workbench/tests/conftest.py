"""测试装配：每个用例一个临时数据目录、一个本机服务，中心默认未配置。"""

from __future__ import annotations

import os

import pytest

# 学生门户默认监听 8847；本机演示版可能正占着它，测试改用系统分配的空闲端口。
os.environ.setdefault("EDU_HOMEWORK_LOCAL_PORT", "0")

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        data_dir=tmp_path,
        db_path=tmp_path / "local" / "edu.db",
        files_dir=tmp_path / "local" / "files",
        workspace_root=tmp_path / "ws",
        teacher_id="t-1",
        teacher_account="teacher01",
        teacher_name="张老师",
        school_name="示例学校",
        school_code="demo",
        center_url="",
        token="",
        log_level="WARNING",
    ).resolved()


@pytest.fixture
def client(settings):
    app = create_app(settings)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def workspace(settings):
    path = settings.workspace_root
    path.mkdir(parents=True, exist_ok=True)
    return path
