"""校内中心装配：配置 → 数据库 → 迁移 → 本校与管理员 → 路由。

启动顺序是显式的，没有插件发现、没有动态导入：领域是产品的一部分，
在下面的 include 列表里一眼能看全。
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import __version__
from app.api import health
from app.api.limits import RateLimitMiddleware, RateLimiter
from app.core.config import Settings, load_settings
from app.core.db import Database
from app.core.errors import AppError, app_error_handler
from app.core.paths import MIGRATIONS_DIR
from app.domain import capabilities_routes, config_routes, events_routes, guard_routes, ingest_routes
from app.domain.accounts_routes import router as accounts_router
from app.domain.homework_bank_routes import router as homework_bank_router
from app.domain.homework_report_routes import router as homework_report_router
from app.domain.auth import routes as auth_routes
from app.domain.auth import service as auth_service
from app.domain.knowledge import routes as knowledge_routes
from app.domain import kb_engine
from app.domain.recording_routes import router as recording_router
from app.domain import channels, dingtalk_routes, wecom_callback
from app.domain.vision_routes import router as vision_router
from app.domain.submission_routes import router as submission_router
from app.domain.knowledge import indexer
from app.domain.knowledge.backend import build_backend
from app.domain.knowledge.embedding import build_embedder
from app.domain.llm_gateway import default_client_factory, router as llm_gateway_routes
from app.ops.retention import DailyPurge, purge_expired, purge_staging
from app.seed import seed_demo
from app.web import admin as admin_console

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = (settings or load_settings()).resolved()
    logging.basicConfig(
        level=getattr(logging, resolved.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)-7s %(name)s %(message)s",
    )
    database = Database(resolved.db_path)
    embedder = build_embedder(url=resolved.embedding_url, dim=resolved.embedding_dim, timeout=resolved.embedding_timeout)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        executed = database.migrate(MIGRATIONS_DIR)
        if executed:
            logger.info("已执行迁移：%s", ", ".join(executed))
        school = auth_service.ensure_school(database, resolved)
        app.state.school = school
        if resolved.seed_on_start:
            seed_demo(database, resolved, embedder)
        retention = DailyPurge(database, resolved.audit_retention_days, school["id"], resolved.staging_ttl_days)
        retention.start()
        engine_worker = None
        if kb_engine.enabled(resolved):
            engine_worker = kb_engine.EngineWorker(database, resolved)
            engine_worker.start()
        index_worker = None
        if indexer.enabled(resolved):
            index_worker = indexer.IndexWorker(database, resolved)
            index_worker.start()
        try:
            purge_expired(database, resolved.audit_retention_days, school_id=school["id"])
            purge_staging(database, resolved.staging_ttl_days, school_id=school["id"])
        except AppError as exc:  # 配置为 0 天时明确报错，不静默跳过
            logger.warning("审计保留期配置无效：%s", exc.message)
        logger.info(
            "校内中心已启动：%s（%s），数据目录 %s，检索模式 %s",
            school["name"],
            school["code"],
            resolved.data_dir,
            embedder.name,
        )
        try:
            yield
        finally:
            retention.stop()
            if engine_worker is not None:
                engine_worker.stop()
            if index_worker is not None:
                index_worker.stop()
            database.close()

    app = FastAPI(
        title=f"{resolved.app_name} · 校内中心",
        version=__version__,
        lifespan=lifespan,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )
    app.state.settings = resolved
    app.state.db = database
    app.state.school = None
    app.state.embedder = embedder
    app.state.knowledge_backend = build_backend(resolved, embedder)
    app.state.llm_client_factory = default_client_factory(resolved)
    app.state.rate_limiter = RateLimiter(resolved.rate_limit_per_minute)
    app.add_middleware(RateLimitMiddleware)

    app.add_exception_handler(AppError, app_error_handler)
    app.include_router(health.router)
    app.include_router(auth_routes.router)
    app.include_router(accounts_router)
    app.include_router(homework_bank_router)
    app.include_router(homework_report_router)
    app.include_router(config_routes.router)
    app.include_router(knowledge_routes.router)
    app.include_router(submission_router)
    app.include_router(recording_router)
    app.include_router(vision_router)
    app.include_router(capabilities_routes.router)
    app.include_router(events_routes.router)
    app.include_router(guard_routes.router)
    app.include_router(ingest_routes.router)
    app.include_router(llm_gateway_routes)
    app.include_router(wecom_callback.router)
    app.include_router(channels.router)
    app.include_router(dingtalk_routes.router)
    app.include_router(admin_console.router)
    return app
