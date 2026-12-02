"""DeepTutor 索引同步：出站队列 + worker。

设计（`docs/deeptutor-integration.md`）：

- 中心是权威目录：`kb_documents` 保存正文、权限、授权与审计；
- 每次新增/更新/删除都写一行 ``kb_index_jobs``（同一事务完成，断网不丢）；
- worker 把正文导出到 DeepTutor 的 KB 目录（每个语料一个目录），再执行一次
  "该库重建"命令；成功回写 ``indexed_checksum``，失败退避重试并记录原因；
- 只有 ``indexed_checksum == checksum`` 的文档算"已索引"，检索时据此过滤，
  避免把改过或已撤权的旧正文搜出来。

DeepTutor 的检索接口不在本模块：检索由 :class:`app.domain.knowledge.backend` 的
外部后端负责，本模块只保证"索引里有正确的文档"。
"""

from __future__ import annotations

import json
import logging
import shlex
import subprocess
import threading
import uuid
from pathlib import Path

from app.core.clock import after_minutes, now_iso
from app.core.config import Settings
from app.core.db import Database
from app.domain import audit

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 8
BATCH = 20


def enabled(settings: Settings) -> bool:
    """未配置目录时不同步（`Path()` 的字符串是 "."，不能用真值判断）。"""
    return str(settings.deeptutor_dir) not in ("", ".")


def enqueue(db: Database, settings: Settings, *, document_id: str, op: str = "upsert", checksum: str = "") -> None:
    """写一条待办；同一文档只保留一行（后写覆盖前写）。"""
    if not enabled(settings):
        return
    if op == "upsert" and not checksum:
        row = db.query_one("SELECT checksum FROM kb_documents WHERE id = ?", (document_id,))
        checksum = str(row["checksum"]) if row else ""
    stamp = now_iso()
    db.execute(
        """INSERT INTO kb_index_jobs (id, document_id, op, checksum, attempts, next_attempt_at, created_at, updated_at)
           VALUES (?, ?, ?, ?, 0, ?, ?, ?)
           ON CONFLICT (document_id) DO UPDATE SET
               op = excluded.op,
               checksum = excluded.checksum,
               attempts = 0,
               next_attempt_at = excluded.next_attempt_at,
               last_error = '',
               updated_at = excluded.updated_at""",
        (uuid.uuid4().hex, document_id, op, checksum, stamp, stamp, stamp),
    )


def enqueue_all(db: Database, settings: Settings) -> int:
    """全量重建：把全部未删除文档重新入队。"""
    rows = db.query("SELECT id, checksum FROM kb_documents WHERE deleted_at IS NULL")
    for row in rows:
        enqueue(db, settings, document_id=str(row["id"]), op="upsert", checksum=str(row["checksum"]))
    return len(rows)


def status(db: Database) -> dict:
    rows = db.query(
        """SELECT op, COUNT(*) AS n, SUM(CASE WHEN attempts > 0 THEN 1 ELSE 0 END) AS retrying
             FROM kb_index_jobs GROUP BY op"""
    )
    pending = sum(int(row["n"]) for row in rows)
    retrying = sum(int(row["retrying"] or 0) for row in rows)
    indexed = int(
        db.scalar(
            """SELECT COUNT(*) FROM kb_documents
                WHERE deleted_at IS NULL AND external_ref != '' AND indexed_checksum = checksum"""
        )
        or 0
    )
    documents = int(db.scalar("SELECT COUNT(*) FROM kb_documents WHERE deleted_at IS NULL") or 0)
    return {
        "pending": pending,
        "retrying": retrying,
        "indexed": indexed,
        "documents": documents,
        "jobs": [dict(row) for row in db.query(
            "SELECT document_id, op, attempts, last_error, next_attempt_at FROM kb_index_jobs ORDER BY next_attempt_at LIMIT 50"
        )],
    }


def kb_name(settings: Settings, corpus: str) -> str:
    return f"{settings.deeptutor_kb_prefix}-{corpus}"


def kb_dir(settings: Settings, corpus: str) -> Path:
    return Path(settings.deeptutor_dir) / corpus


def export_document(db: Database, settings: Settings, document_id: str) -> Path:
    row = db.query_one("SELECT corpus, title, source, body FROM kb_documents WHERE id = ?", (document_id,))
    if row is None:
        raise KeyError(document_id)
    target_dir = kb_dir(settings, str(row["corpus"]))
    target_dir.mkdir(parents=True, exist_ok=True)
    path = target_dir / f"{document_id}.md"
    header = f"# {row['title']}\n\n来源：{row['source'] or '未标注'}\n\n"
    path.write_text(header + str(row["body"]), encoding="utf-8")
    meta = target_dir / f"{document_id}.json"
    meta.write_text(
        json.dumps({"document_id": document_id, "corpus": row["corpus"], "title": row["title"]}, ensure_ascii=False),
        encoding="utf-8",
    )
    return path


def remove_document(settings: Settings, document_id: str, corpus: str) -> None:
    for suffix in (".md", ".json"):
        path = kb_dir(settings, corpus) / f"{document_id}{suffix}"
        try:
            path.unlink()
        except FileNotFoundError:
            pass


def run_reindex(settings: Settings, corpus: str) -> None:
    """执行一次该库重建命令；未配置则只落文件（由部署方自行触发）。"""
    command = (settings.deeptutor_reindex_cmd or "").strip()
    if not command:
        return
    args = [part.replace("{kb}", kb_name(settings, corpus)) for part in shlex.split(command)]
    completed = subprocess.run(args, capture_output=True, text=True, timeout=settings.deeptutor_timeout)
    if completed.returncode != 0:
        raise RuntimeError(f"重建失败（{completed.returncode}）：{completed.stderr[-300:]}")


def process_once(db: Database, settings: Settings, *, now: str | None = None) -> int:
    """处理一批到期的 job；返回处理条数。测试可以直接调用。"""
    stamp = now or now_iso()
    rows = db.query(
        "SELECT id, document_id, op, checksum, attempts FROM kb_index_jobs WHERE next_attempt_at <= ? ORDER BY next_attempt_at LIMIT ?",
        (stamp, BATCH),
    )
    done = 0
    for row in rows:
        job_id = str(row["id"])
        document_id = str(row["document_id"])
        op = str(row["op"])
        attempts = int(row["attempts"])
        try:
            if op == "delete":
                document = db.query_one("SELECT corpus FROM kb_documents WHERE id = ?", (document_id,))
                remove_document(settings, document_id, str(document["corpus"]) if document else "")
                db.execute("UPDATE kb_documents SET external_ref = '', indexed_checksum = '' WHERE id = ?", (document_id,))
            else:
                export_document(db, settings, document_id)
                run_reindex(settings, str(db.scalar("SELECT corpus FROM kb_documents WHERE id = ?", (document_id,))))
                db.execute(
                    "UPDATE kb_documents SET external_ref = ?, indexed_checksum = ? WHERE id = ?",
                    (document_id, str(row["checksum"]), document_id),
                )
            db.execute("DELETE FROM kb_index_jobs WHERE id = ?", (job_id,))
            done += 1
        except Exception as exc:  # 失败不阻塞其他 job：记录原因、退避重试
            attempts += 1
            message = f"{type(exc).__name__}: {exc}"[:500]
            if attempts >= MAX_ATTEMPTS:
                logger.warning("索引任务放弃：%s（%s）", document_id, message)
                db.execute("UPDATE kb_index_jobs SET attempts = ?, last_error = ?, updated_at = ? WHERE id = ?",
                           (attempts, message, stamp, job_id))
            else:
                delay = min(60, 2 ** attempts)
                db.execute(
                    "UPDATE kb_index_jobs SET attempts = ?, last_error = ?, next_attempt_at = ?, updated_at = ? WHERE id = ?",
                    (attempts, message, after_minutes(delay / 60), stamp, job_id),
                )
    return done


class IndexWorker:
    """后台线程：按间隔处理到期 job；进程退出时停止。"""

    def __init__(self, db: Database, settings: Settings, interval: float = 5.0) -> None:
        self.db = db
        self.settings = settings
        self.interval = interval
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True, name="edu-kb-index")

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        while not self._stop.wait(self.interval):
            try:
                process_once(self.db, self.settings)
            except Exception as exc:  # 单轮失败不影响下一轮
                logger.warning("索引 worker 出错：%s", type(exc).__name__)


def record_audit(db: Database, settings: Settings, *, school_id: str, action: str, subject: str, detail: dict | None = None) -> None:
    audit.record(db, school_id=school_id, teacher_id=None, action=action, subject=subject, detail=detail)


__all__ = [
    "IndexWorker",
    "enabled",
    "enqueue",
    "enqueue_all",
    "export_document",
    "kb_dir",
    "kb_name",
    "process_once",
    "record_audit",
    "remove_document",
    "run_reindex",
    "status",
]
