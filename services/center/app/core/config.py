"""校内中心配置：环境变量 + 安全默认值。

只有一个配置来源（进程环境变量），没有 TOML、没有 `.env` 多层合并：
部署在 NAS 时，环境变量就是唯一事实来源，出问题只查一个地方。

首次启动会在数据目录生成两类秘密：

- ``secret_key``：会话签名与令牌哈希的盐，缺失即生成；
- ``admin_password.txt``：未显式设置 ``EDU_ADMIN_PASSWORD`` 时生成的管理员口令，
  只写文件不打印，避免"安装完没有口令"和"口令进日志"两种情况。
"""

from __future__ import annotations

import os
import secrets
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
    app_name: str = "教师工作台中心"
    host: str = "127.0.0.1"
    port: int = 8800
    data_dir: Path = Path("data")
    db_path: Path = Path("data/center.db")
    session_hours: int = 12
    cookie_name: str = "edu_center_session"
    cookie_secure: bool = False
    secret_key: str = ""
    school_code: str = "demo"
    school_name: str = "示例学校"
    school_stage: str = "primary"
    admin_account: str = "admin"
    admin_password: str = ""
    seed_on_start: bool = False
    log_level: str = "INFO"
    timezone: str = "Asia/Shanghai"
    login_max_failures: int = 5
    login_lock_minutes: int = 15
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = ""
    llm_timeout: float = 300.0
    llm_max_tokens: int = 8192
    llm_max_request_bytes: int = 2_000_000
    llm_rate_per_minute: int = 60
    embedding_url: str = ""
    embedding_dim: int = 512
    embedding_timeout: float = 30.0
    retrieve_top_k: int = 8
    retrieve_min_score: float = 0.05
    audit_retention_days: int = 365
    staging_ttl_days: int = 14
    rate_limit_per_minute: int = 240
    ingest_token: str = ""
    recording_base: str = "https://47.103.32.230"
    recording_accounts: str = ""
    vision_url: str = ""
    vision_model: str = "deepseek-flash"
    deeptutor_cmd: str = ""
    deeptutor_api_url: str = ""
    wecom_token: str = ""
    wecom_aes_key: str = ""
    wecom_corp_id: str = ""
    wecom_agent_id: str = ""
    wecom_secret: str = ""
    wecom_default_touser: str = ""
    dingtalk_app_key: str = ""
    dingtalk_app_secret: str = ""
    dingtalk_corp_id: str = ""
    dingtalk_agent_id: str = ""
    dingtalk_teacher_userid: str = ""
    kb_engine: str = ""
    deeptutor_home: str = ""
    knowledge_url: str = ""
    knowledge_token: str = ""
    knowledge_timeout: float = 20.0
    deeptutor_dir: Path = Path() 
    deeptutor_reindex_cmd: str = ""
    deeptutor_kb_prefix: str = "edu"
    deeptutor_timeout: float = 120.0

    def resolved(self) -> "Settings":
        """把相对路径固定到数据目录下，并补齐秘密与管理员口令。"""
        data_dir = Path(self.data_dir).expanduser().resolve()
        deeptutor_dir = (
            Path(self.deeptutor_dir).expanduser().resolve()
            if str(self.deeptutor_dir) not in ("", ".")
            else Path()
        )
        db_path = Path(self.db_path)
        if not db_path.is_absolute():
            db_path = data_dir / db_path.name
        secret = self.secret_key or _load_or_create_secret(data_dir, "secret_key")
        password = self.admin_password or _load_or_create_secret(data_dir, "admin_password.txt")
        return Settings(
            app_name=self.app_name,
            host=self.host,
            port=self.port,
            data_dir=data_dir,
            db_path=db_path,
            session_hours=self.session_hours,
            cookie_name=self.cookie_name,
            cookie_secure=self.cookie_secure,
            secret_key=secret,
            school_code=self.school_code,
            school_name=self.school_name,
            school_stage=self.school_stage,
            admin_account=self.admin_account,
            admin_password=password,
            seed_on_start=self.seed_on_start,
            log_level=self.log_level,
            timezone=self.timezone,
            login_max_failures=self.login_max_failures,
            login_lock_minutes=self.login_lock_minutes,
            llm_base_url=self.llm_base_url,
            llm_api_key=self.llm_api_key,
            llm_model=self.llm_model,
            llm_timeout=self.llm_timeout,
            llm_max_tokens=self.llm_max_tokens,
            llm_max_request_bytes=self.llm_max_request_bytes,
            llm_rate_per_minute=self.llm_rate_per_minute,
            embedding_url=self.embedding_url,
            embedding_dim=self.embedding_dim,
            embedding_timeout=self.embedding_timeout,
            retrieve_top_k=self.retrieve_top_k,
            retrieve_min_score=self.retrieve_min_score,
            audit_retention_days=self.audit_retention_days,
            staging_ttl_days=self.staging_ttl_days,
            rate_limit_per_minute=self.rate_limit_per_minute,
            ingest_token=self.ingest_token,
            recording_base=self.recording_base,
            recording_accounts=self.recording_accounts,
            vision_url=self.vision_url,
            vision_model=self.vision_model,
            deeptutor_cmd=self.deeptutor_cmd,
            deeptutor_api_url=self.deeptutor_api_url,
            wecom_token=self.wecom_token,
            wecom_aes_key=self.wecom_aes_key,
            wecom_corp_id=self.wecom_corp_id,
            wecom_agent_id=self.wecom_agent_id,
            wecom_secret=self.wecom_secret,
            wecom_default_touser=self.wecom_default_touser,
            dingtalk_app_key=self.dingtalk_app_key,
            dingtalk_app_secret=self.dingtalk_app_secret,
            dingtalk_corp_id=self.dingtalk_corp_id,
            dingtalk_agent_id=self.dingtalk_agent_id,
            dingtalk_teacher_userid=self.dingtalk_teacher_userid,
            kb_engine=self.kb_engine,
            deeptutor_home=self.deeptutor_home,
            knowledge_url=self.knowledge_url,
            knowledge_token=self.knowledge_token,
            knowledge_timeout=self.knowledge_timeout,
            deeptutor_dir=deeptutor_dir,
            deeptutor_reindex_cmd=self.deeptutor_reindex_cmd,
            deeptutor_kb_prefix=self.deeptutor_kb_prefix,
            deeptutor_timeout=self.deeptutor_timeout,
        )


def _load_or_create_secret(data_dir: Path, filename: str) -> str:
    data_dir.mkdir(parents=True, exist_ok=True)
    path = data_dir / filename
    if path.is_file():
        value = path.read_text(encoding="utf-8").strip()
        if value:
            return value
    value = secrets.token_urlsafe(32)
    path.write_text(value, encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:  # Windows 只读位无效；权限由数据目录自身约束
        pass
    return value


def load_settings(environ: dict[str, str] | None = None) -> Settings:
    env = os.environ if environ is None else environ
    data_dir = Path(env.get("EDU_DATA_DIR", "data"))
    return Settings(
        app_name=env.get("EDU_APP_NAME", "教师工作台中心"),
        host=env.get("EDU_HOST", "127.0.0.1"),
        port=int(env.get("EDU_PORT", "8800")),
        data_dir=data_dir,
        db_path=Path(env.get("EDU_DB_PATH", str(data_dir / "center.db"))),
        session_hours=int(env.get("EDU_SESSION_HOURS", "12")),
        cookie_name=env.get("EDU_COOKIE_NAME", "edu_center_session"),
        cookie_secure=_as_bool(env.get("EDU_COOKIE_SECURE")),
        secret_key=env.get("EDU_SECRET_KEY", ""),
        school_code=env.get("EDU_SCHOOL_CODE", "demo"),
        school_name=env.get("EDU_SCHOOL_NAME", "示例学校"),
        school_stage=env.get("EDU_SCHOOL_STAGE", "primary"),
        admin_account=env.get("EDU_ADMIN_ACCOUNT", "admin"),
        admin_password=env.get("EDU_ADMIN_PASSWORD", ""),
        seed_on_start=_as_bool(env.get("EDU_SEED_ON_START")),
        log_level=env.get("EDU_LOG_LEVEL", "INFO"),
        timezone=env.get("EDU_TIMEZONE", "Asia/Shanghai"),
        login_max_failures=int(env.get("EDU_LOGIN_MAX_FAILURES", "5")),
        login_lock_minutes=int(env.get("EDU_LOGIN_LOCK_MINUTES", "15")),
        llm_base_url=env.get("EDU_LLM_BASE_URL", ""),
        llm_api_key=env.get("EDU_LLM_API_KEY", ""),
        llm_model=env.get("EDU_LLM_MODEL", ""),
        llm_timeout=float(env.get("EDU_LLM_TIMEOUT", "300")),
        llm_max_tokens=int(env.get("EDU_LLM_MAX_TOKENS", "8192")),
        llm_max_request_bytes=int(env.get("EDU_LLM_MAX_REQUEST_BYTES", "2000000")),
        llm_rate_per_minute=int(env.get("EDU_LLM_RATE_PER_MINUTE", "60")),
        embedding_url=env.get("EDU_EMBEDDING_URL", ""),
        embedding_dim=int(env.get("EDU_EMBEDDING_DIM", "512")),
        embedding_timeout=float(env.get("EDU_EMBEDDING_TIMEOUT", "30")),
        retrieve_top_k=int(env.get("EDU_RETRIEVE_TOP_K", "8")),
        retrieve_min_score=float(env.get("EDU_RETRIEVE_MIN_SCORE", "0.05")),
        audit_retention_days=int(env.get("EDU_AUDIT_RETENTION_DAYS", "365")),
        staging_ttl_days=int(env.get("EDU_STAGING_TTL_DAYS", "14")),
        rate_limit_per_minute=int(env.get("EDU_RATE_LIMIT_PER_MINUTE", "240")),
        ingest_token=env.get("EDU_INGEST_TOKEN", ""),
        recording_base=env.get("EDU_RECORDING_BASE", "https://47.103.32.230"),
        recording_accounts=env.get("EDU_RECORDING_ACCOUNTS", ""),
        vision_url=env.get("EDU_VISION_URL", ""),
        vision_model=env.get("EDU_VISION_MODEL", "deepseek-flash"),
        deeptutor_cmd=env.get("EDU_DEEPTUTOR_CMD", ""),
        deeptutor_api_url=env.get("EDU_DEEPTUTOR_API_URL", ""),
        wecom_token=env.get("EDU_WECOM_TOKEN", ""),
        wecom_aes_key=env.get("EDU_WECOM_AES_KEY", ""),
        wecom_corp_id=env.get("EDU_WECOM_CORP_ID", ""),
        wecom_agent_id=env.get("EDU_WECOM_AGENT_ID", ""),
        wecom_secret=env.get("EDU_WECOM_SECRET", ""),
        wecom_default_touser=env.get("EDU_WECOM_TOUSER", ""),
        dingtalk_app_key=env.get("EDU_DINGTALK_APP_KEY", ""),
        dingtalk_app_secret=env.get("EDU_DINGTALK_APP_SECRET", ""),
        dingtalk_corp_id=env.get("EDU_DINGTALK_CORP_ID", ""),
        dingtalk_agent_id=env.get("EDU_DINGTALK_AGENT_ID", ""),
        dingtalk_teacher_userid=env.get("EDU_DINGTALK_TEACHER_USERID", ""),
        kb_engine=env.get("EDU_KB_ENGINE", ""),
        deeptutor_home=env.get("EDU_DEEPTUTOR_HOME", ""),
        knowledge_url=env.get("EDU_KNOWLEDGE_URL", ""),
        knowledge_token=env.get("EDU_KNOWLEDGE_TOKEN", ""),
        knowledge_timeout=float(env.get("EDU_KNOWLEDGE_TIMEOUT", "20")),
        deeptutor_dir=Path(env.get("EDU_DEEPTUTOR_DIR", "")),
        deeptutor_reindex_cmd=env.get("EDU_DEEPTUTOR_REINDEX_CMD", ""),
        deeptutor_kb_prefix=env.get("EDU_DEEPTUTOR_KB_PREFIX", "edu"),
        deeptutor_timeout=float(env.get("EDU_DEEPTUTOR_TIMEOUT", "120")),
    ).resolved()


__all__ = ["Settings", "load_settings"]
