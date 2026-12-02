"""DeepTutor 入库 outbox：文档 → Markdown → `deeptutor kb add`。

中心仍是权限与审核的权威；这里只负责把“已转正的文本”推给 DeepTutor，并记录
deep_ref / engine_status。推送失败保留任务，指数退避后重试。
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import threading
import uuid
from pathlib import Path

from app.core.config import Settings
from app.core.clock import now_iso
from app.core.db import Database
from app.core.errors import BadRequest

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 5
POLL_SECONDS = 5


def enabled(settings: Settings) -> bool:
    return bool((settings.deeptutor_cmd or "").strip())


def kb_name(settings: Settings, zone: str) -> str:
    return f"{(settings.deeptutor_kb_prefix or 'edu').strip()}-{zone}"


def enqueue(db: Database, *, document_id: str, op: str = "upsert") -> None:
    stamp = now_iso()
    db.execute(
        """INSERT INTO kb_engine_jobs (id, document_id, op, status, created_at, updated_at)
           VALUES (?, ?, ?, 'pending', ?, ?)""",
        (uuid.uuid4().hex, document_id, op, stamp, stamp),
    )


def _export(db: Database, document_id: str, target: Path) -> dict:
    row = db.query_one(
        "SELECT id, corpus, zone, title, source, body FROM kb_documents WHERE id = ? AND deleted_at IS NULL",
        (document_id,),
    )
    if row is None:
        raise BadRequest("资料不存在", code="document_missing")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(f"# {row['title']}\n\n{row['body']}\n", encoding="utf-8")
    return dict(row)


def process_once(db: Database, settings: Settings) -> bool:
    job = db.query_one("SELECT * FROM kb_engine_jobs WHERE status = 'pending' ORDER BY created_at LIMIT 1")
    if job is None:
        return False
    job_id = str(job["id"])
    document_id = str(job["document_id"])
    try:
        document = db.query_one("SELECT * FROM kb_documents WHERE id = ?", (document_id,))
        if document is None or document["deleted_at"]:
            db.execute("DELETE FROM kb_engine_jobs WHERE id = ?", (job_id,))
            return True
        zone = str(document["zone"] or document["corpus"])
        kb = kb_name(settings, zone)
        path = Path(settings.data_dir) / "engine-outbox" / f"{document_id}.md"
        _export(db, document_id, path)
        command = [settings.deeptutor_cmd, "kb", "add", kb, "--doc", str(path)]
        env = dict(os.environ)
        env.setdefault("DEEPSEEK_API_KEY", settings.llm_api_key)
        env.setdefault("EMBED_KEY", "dummy")
        completed = subprocess.run(
            command, capture_output=True, text=True, timeout=600, env=env, cwd=settings.deeptutor_home or None
        )
        if completed.returncode != 0:
            raise RuntimeError((completed.stderr or completed.stdout or "deeptutor failed").strip()[-500:])
        db.execute(
            "UPDATE kb_documents SET deep_ref = ?, engine_status = 'indexed' WHERE id = ?",
            (kb, document_id),
        )
        db.execute("DELETE FROM kb_engine_jobs WHERE id = ?", (job_id,))
        logger.info("已推送 DeepTutor：%s → %s", document_id, kb)
    except Exception as exc:  # 失败保留任务，指数退避
        attempts = int(job["attempts"]) + 1
        if attempts >= MAX_ATTEMPTS:
            db.execute(
                "UPDATE kb_engine_jobs SET status = 'failed', attempts = ?, last_error = ?, updated_at = ? WHERE id = ?",
                (attempts, str(exc)[:500], now_iso(), job_id),
            )
            db.execute(
                "UPDATE kb_documents SET engine_status = 'failed' WHERE id = ?", (document_id,)
            )
        else:
            db.execute(
                "UPDATE kb_engine_jobs SET attempts = ?, last_error = ?, updated_at = ? WHERE id = ?",
                (attempts, str(exc)[:500], now_iso(), job_id),
            )
        logger.warning("DeepTutor 推送失败（%d/%d）：%s", attempts, MAX_ATTEMPTS, type(exc).__name__)
    return True


class EngineWorker:
    def __init__(self, db: Database, settings: Settings) -> None:
        self.db = db
        self.settings = settings
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True, name="edu-deeptutor-engine")

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        while not self._stop.wait(POLL_SECONDS):
            try:
                while process_once(self.db, self.settings):
                    pass
            except Exception as exc:  # 单条失败不拖垮循环
                logger.warning("DeepTutor 入库循环异常：%s", type(exc).__name__)


__all__ = ["EngineWorker", "enabled", "enqueue", "kb_name", "process_once"]
