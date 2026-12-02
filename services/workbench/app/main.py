"""本机服务装配：配置 → 数据库 → 迁移 → 路由 → 后台同步。

"后台同步"只在启动时做一次、失败就算了：它的作用是让教师打开工作台时
配置与事件已经就绪，而不是拦住启动。真正的同步入口是 ``POST /api/center/sync``。
"""

from __future__ import annotations

import base64
import csv
import io
import logging
import threading
from contextlib import asynccontextmanager
from logging.handlers import RotatingFileHandler
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from app import __version__
from app.core.config import Settings, load_settings
from app.core.db import Database
from app.core.errors import AppError, app_error_handler
from app.core.paths import MIGRATIONS_DIR
from app.domain import audit, documents, events, knowledge, state
from app.domain.center import Center
from app.domain.teaching.homework_jobs import GradeJobs
from app.domain.teaching.homework_scanner import start_scanner
from app.registry import ROUTERS

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = (settings or load_settings()).resolved()
    logging.basicConfig(
        level=getattr(logging, resolved.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)-7s %(name)s %(message)s",
    )
    logs_dir = resolved.data_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    app_logger = logging.getLogger("app")
    if not any(isinstance(handler, RotatingFileHandler) for handler in app_logger.handlers):
        file_handler = RotatingFileHandler(
            logs_dir / "workbench.log",
            maxBytes=2 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )
        file_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(name)s %(message)s"))
        app_logger.addHandler(file_handler)
    database = Database(resolved.db_path)
    center = Center(resolved)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        executed = database.migrate(MIGRATIONS_DIR)
        app.state.homework_jobs = GradeJobs(database, center, resolved)
        app.state.homework_jobs.recover()
        if executed:
            logger.info("已执行迁移：%s", ", ".join(executed))
        resolved.files_dir.mkdir(parents=True, exist_ok=True)
        resolved.workspace_root.mkdir(parents=True, exist_ok=True)
        moved_dirs = documents.migrate_layout(resolved.documents_dir)
        documents.ensure_tree(resolved.documents_dir)
        for old_dir, new_dir in moved_dirs:
            database.execute(
                "UPDATE personal_index_map SET local_path = replace(local_path, ?, ?) WHERE local_path LIKE ?",
                (str(old_dir), str(new_dir), str(old_dir) + "%"),
            )
        migrated = knowledge.migrate_personal_library(database, resolved.workspace_root, resolved.documents_dir)
        if migrated:
            logger.info("已迁移个人库文件到资料目录：%d 个", migrated)
        stop_scanner = start_scanner(database, resolved)
        if center.enabled():
            threading.Thread(target=_initial_sync, args=(app,), daemon=True, name="edu-center-sync").start()
        logger.info(
            "本机服务已启动：数据目录 %s，工作区 %s，中心 %s",
            resolved.data_dir,
            resolved.workspace_root,
            resolved.center_url or "未配置",
        )
        try:
            yield
        finally:
            stop_scanner()
            app.state.homework_jobs.close()
            database.close()

    app = FastAPI(
        title=f"{resolved.app_name}",
        version=__version__,
        lifespan=lifespan,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )
    app.state.settings = resolved
    app.state.db = database
    app.state.center = center
    app.state.center_reachable = False
    app.state.center_checked_at = ""

    app.add_exception_handler(AppError, app_error_handler)
    for router in ROUTERS:
        app.include_router(router)

    @app.post("/api/classroom/grades/import", include_in_schema=False)
    def classroom_grades_import(payload: dict) -> dict:
        """解析教师上传的 CSV/XLSX 成绩单，返回表头与行数据。"""
        filename = str(payload.get("filename") or "成绩单")
        encoded = str(payload.get("data") or "")
        try:
            raw = base64.b64decode(encoded, validate=True)
        except Exception as exc:
            raise AppError(400, "invalid_file", "成绩单文件无法读取") from exc
        rows: list[list[object]] = []
        sheet = ""
        suffix = Path(filename).suffix.lower()
        if suffix == ".xlsx":
            from openpyxl import load_workbook
            workbook = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
            sheet = workbook.sheetnames[0] if workbook.sheetnames else ""
            active = workbook[sheet]
            for row in active.iter_rows(values_only=True):
                rows.append(["" if cell is None else cell for cell in row])
        else:
            try:
                text = raw.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = raw.decode("gbk", "replace")
            rows = [[cell for cell in row] for row in csv.reader(io.StringIO(text))]
        rows = [row for row in rows if any(str(cell).strip() for cell in row)]
        if len(rows) < 2:
            raise AppError(400, "empty_file", "成绩单没有可读取的数据")
        headers = [str(cell).strip() for cell in rows[0]]
        body = [[str(cell).strip() for cell in row] for row in rows[1:]]
        return {"sheet": sheet, "headers": headers, "rows": body}

    @app.get("/edu/classroom", include_in_schema=False)
    @app.get("/api/classroom", include_in_schema=False)
    def classroom() -> FileResponse:
        """嵌入教师工作台的教室页；只保留舞台与模式栏。"""
        asset = Path(__file__).resolve().parent / "domain" / "classroom.html"
        return FileResponse(asset, media_type="text/html; charset=utf-8", headers={"Cache-Control": "no-store"})

    return app


def _initial_sync(app: FastAPI) -> None:
    """启动时的尽力同步：连不上就把状态标成离线，不抛异常。"""
    database: Database = app.state.db
    settings: Settings = app.state.settings
    center: Center = app.state.center
    try:
        session = state.session(database, settings)
        token = session["token"]
        config = center.get("/api/config", token)
        if config.ok and config.data is not None:
            state.store_center_config(database, config.data)
        if config.ok or token:
            events.sync(database, center, token)
            audit.flush(database, center, token)
        app.state.center_reachable = config.ok
    except Exception as exc:  # 启动阶段不因同步失败挡住服务
        logger.warning("启动同步失败：%s", type(exc).__name__)
        app.state.center_reachable = False


__all__ = ["create_app"]
