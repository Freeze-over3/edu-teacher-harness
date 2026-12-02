"""本机服务配置：数据目录、工作区、中心地址与身份。

所有可变部署项都来自环境变量，由启动器（``packages/composition/launch.mjs``）注入；
这里不读注册表、不读用户主目录里的隐藏配置，避免"为什么这台机器行为不一样"。

断网与未配置中心都不是错误：服务照常启动，只是检索退化为"仅个人资料"，
并在响应里明确标注 ``center.reachable=false``。
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

_TRUTHY = {"1", "true", "yes", "on", "y", "t"}
_FALSY = {"0", "false", "no", "off", "n", "f", ""}


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    text = value.strip().lower()
    if text in _TRUTHY:
        return True
    if text in _FALSY:
        return False
    return default


@dataclass(frozen=True)
class Settings:
    app_name: str = "教师工作台本机服务"
    host: str = "127.0.0.1"
    port: int = 8811
    data_dir: Path = Path("data")
    db_path: Path = Path("data/local/edu.db")
    files_dir: Path = Path("data/local/files")
    documents_dir: Path = Path("data/documents")
    workspace_root: Path = Path("data/workspaces/teacher")
    center_url: str = ""
    homework_channel: str = "manual"
    parent_channel: str = "manual"
    wecom_recipient: str = ""
    wecom_parent_userid: str = ""
    dingtalk_webhook: str = ""
    dingtalk_secret: str = ""
    dingtalk_class_id: str = ""
    dingtalk_teacher_userid: str = ""
    wecom_webhook: str = ""
    token: str = ""
    center_timeout: float = 20.0
    teacher_id: str = ""
    teacher_account: str = ""
    teacher_name: str = ""
    school_name: str = ""
    school_code: str = ""
    session_hours: int = 12
    log_level: str = "INFO"
    timezone: str = "Asia/Shanghai"
    undo_window_seconds: int = 30
    seed_on_start: bool = False

    def resolved(self) -> "Settings":
        data_dir = Path(self.data_dir).expanduser().resolve()
        local_dir = data_dir / "local"
        db_path = Path(self.db_path)
        if not db_path.is_absolute():
            db_path = local_dir / db_path.name
        files_dir = Path(self.files_dir)
        if not files_dir.is_absolute():
            files_dir = local_dir / files_dir.name
        documents = Path(self.documents_dir).expanduser()
        if not documents.is_absolute():
            documents = data_dir / "documents"
        workspace = Path(self.workspace_root).expanduser()
        if not workspace.is_absolute():
            workspace = data_dir / workspace
        return Settings(
            app_name=self.app_name,
            host=self.host,
            port=self.port,
            data_dir=data_dir,
            db_path=db_path,
            files_dir=files_dir,
            documents_dir=documents.resolve(),
            workspace_root=workspace.resolve(),
            center_url=self.center_url.rstrip("/"),
            homework_channel=self.homework_channel,
            parent_channel=self.parent_channel,
            wecom_recipient=self.wecom_recipient,
            wecom_parent_userid=self.wecom_parent_userid,
            dingtalk_webhook=self.dingtalk_webhook,
            dingtalk_secret=self.dingtalk_secret,
            dingtalk_class_id=self.dingtalk_class_id,
            dingtalk_teacher_userid=self.dingtalk_teacher_userid,
            wecom_webhook=self.wecom_webhook,
            token=self.token,
            center_timeout=self.center_timeout,
            teacher_id=self.teacher_id,
            teacher_account=self.teacher_account,
            teacher_name=self.teacher_name,
            school_name=self.school_name,
            school_code=self.school_code,
            session_hours=self.session_hours,
            log_level=self.log_level,
            timezone=self.timezone,
            undo_window_seconds=self.undo_window_seconds,
            seed_on_start=self.seed_on_start,
        )


def load_settings(environ: dict[str, str] | None = None) -> Settings:
    env = os.environ if environ is None else environ
    data_dir = Path(env.get("EDU_DATA_DIR", "data"))
    return Settings(
        app_name=env.get("EDU_LOCAL_APP_NAME", "教师工作台本机服务"),
        host=env.get("EDU_LOCAL_HOST", "127.0.0.1"),
        port=int(env.get("EDU_LOCAL_PORT", "8811")),
        data_dir=data_dir,
        db_path=Path(env.get("EDU_LOCAL_DB_PATH", str(data_dir / "local" / "edu.db"))),
        files_dir=Path(env.get("EDU_LOCAL_FILES_DIR", str(data_dir / "local" / "files"))),
        documents_dir=Path(env.get("EDU_DOCUMENTS_DIR", str(data_dir / "documents"))),
        workspace_root=Path(env.get("EDU_WORKSPACE_ROOT", str(data_dir / "workspaces" / "teacher"))),
        center_url=env.get("EDU_CENTER_URL", ""),
        homework_channel=env.get("EDU_HOMEWORK_CHANNEL", "manual"),
        parent_channel=env.get("EDU_PARENT_CHANNEL", "manual"),
        wecom_recipient=env.get("EDU_WECOM_TOUSER", ""),
        wecom_parent_userid=env.get("EDU_WECOM_PARENT_USERID", ""),
        dingtalk_webhook=env.get("EDU_DINGTALK_WEBHOOK", ""),
        dingtalk_secret=env.get("EDU_DINGTALK_SECRET", ""),
        dingtalk_class_id=env.get("EDU_DINGTALK_CLASS_ID", ""),
        dingtalk_teacher_userid=env.get("EDU_DINGTALK_TEACHER_USERID", ""),
        wecom_webhook=env.get("EDU_WECOM_WEBHOOK", ""),
        token=env.get("EDU_TOKEN", ""),
        center_timeout=float(env.get("EDU_CENTER_TIMEOUT", "20")),
        teacher_id=env.get("EDU_TEACHER_ID", ""),
        teacher_account=env.get("EDU_TEACHER_ACCOUNT", ""),
        teacher_name=env.get("EDU_TEACHER_NAME", ""),
        school_name=env.get("EDU_SCHOOL_NAME", ""),
        school_code=env.get("EDU_SCHOOL_CODE", ""),
        session_hours=int(env.get("EDU_SESSION_HOURS", "12")),
        log_level=env.get("EDU_LOG_LEVEL", "INFO"),
        timezone=env.get("EDU_TIMEZONE", "Asia/Shanghai"),
        undo_window_seconds=int(env.get("EDU_UNDO_WINDOW_SECONDS", "30")),
        seed_on_start=_as_bool(env.get("EDU_LOCAL_SEED_ON_START")),
    ).resolved()


__all__ = ["Settings", "load_settings"]
