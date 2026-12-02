"""审计保留期：到期清理。

保留期是学校书面约定的值（`EDU_AUDIT_RETENTION_DAYS`），这里只负责按它删除。
清理动作本身也写一条审计（`audit.purged`），保留"谁在什么时候删了多少行"。
"""

from __future__ import annotations

import logging
import threading
from datetime import timedelta

from app.core.clock import now
from app.core.db import Database
from app.core.errors import BadRequest
from app.domain import audit

logger = logging.getLogger(__name__)


def purge_expired(db: Database, days: int, *, school_id: str) -> dict:
    """删除早于保留期的审计行；返回删除条数。"""
    if days <= 0:
        raise BadRequest("保留期必须大于 0 天", code="bad_retention")
    cutoff = (now() - timedelta(days=days)).isoformat(timespec="seconds")
    deleted = audit.purge_before(db, cutoff)
    if deleted:
        audit.record(
            db,
            school_id=school_id,
            teacher_id=None,
            action="audit.purged",
            subject=cutoff,
            detail={"deleted": deleted, "retention_days": days},
        )
        logger.info("审计清理：%d 行早于 %s", deleted, cutoff)
    return {"deleted": deleted, "cutoff": cutoff, "retention_days": days}


def purge_staging(db: Database, days: int, *, school_id: str) -> dict:
    """清理过期的过程暂存（staging）：软删除文档并移除分块索引。"""
    if days <= 0:
        raise BadRequest("暂存保留期必须大于 0 天", code="bad_retention")
    today = now().date().isoformat()
    cutoff = (now() - timedelta(days=days)).date().isoformat()
    rows = db.query(
        """SELECT id FROM kb_documents
            WHERE deleted_at IS NULL AND status = 'staging'
              AND ((expires_at <> '' AND expires_at < ?) OR (expires_at = '' AND substr(created_at, 1, 10) < ?))""",
        (today, cutoff),
    )
    purged = 0
    for row in rows:
        doc_id = str(row["id"])
        db.execute("DELETE FROM kb_chunks_fts WHERE document_id = ?", (doc_id,))
        db.execute("DELETE FROM kb_chunks WHERE document_id = ?", (doc_id,))
        db.execute(
            "UPDATE kb_documents SET deleted_at = ?, status = 'archived' WHERE id = ?",
            (now().isoformat(timespec="seconds"), doc_id),
        )
        purged += 1
    if purged:
        audit.record(
            db,
            school_id=school_id,
            teacher_id=None,
            action="kb.staging_purged",
            subject=cutoff,
            detail={"deleted": purged, "ttl_days": days},
        )
        logger.info("暂存清理：%d 篇早于 %s", purged, cutoff)
    return {"deleted": purged, "cutoff": cutoff, "ttl_days": days}


class DailyPurge:
    """后台每天清理一次；进程退出时停止。"""

    def __init__(self, db: Database, days: int, school_id: str, staging_days: int = 14) -> None:
        self.db = db
        self.days = days
        self.school_id = school_id
        self.staging_days = staging_days
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True, name="edu-audit-retention")

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        while not self._stop.wait(24 * 3600):
            try:
                purge_expired(self.db, self.days, school_id=self.school_id)
                purge_staging(self.db, self.staging_days, school_id=self.school_id)
            except Exception as exc:  # 清理失败不影响服务，下一次继续
                logger.warning("保留期清理失败：%s", type(exc).__name__)


__all__ = ["DailyPurge", "purge_expired", "purge_staging"]
