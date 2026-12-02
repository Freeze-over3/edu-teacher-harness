"""审计：只记录可归属到学校与账号的关键动作。

审计不是日志的替代品，它服务于"学校能回答谁在什么时候做了什么"。
因此只收：账号事件、检索、模型调用（不含正文）、配置变更、确认与写入。
检索查询串、模型提示词、文件内容都不进审计——审计里出现正文就意味着它会跟着备份扩散。
"""

from __future__ import annotations

import json
import uuid

from app.core.clock import now_iso
from app.core.db import Database


def new_id() -> str:
    return uuid.uuid4().hex


def dumps(detail: dict | None) -> str:
    return json.dumps(detail or {}, ensure_ascii=False, sort_keys=True)


def record(
    db: Database,
    *,
    school_id: str,
    teacher_id: str | None,
    action: str,
    subject: str = "",
    detail: dict | None = None,
    occurred_at: str | None = None,
) -> str:
    record_id = new_id()
    db.execute(
        """INSERT INTO audit_log (id, school_id, teacher_id, action, subject, detail, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (record_id, school_id, teacher_id, action, subject, dumps(detail), occurred_at or now_iso()),
    )
    return record_id


def query(db: Database, school_id: str, *, action: str = "", limit: int = 100) -> list[dict]:
    sql = "SELECT id, action, subject, detail, teacher_id, created_at FROM audit_log WHERE school_id = ?"
    params: list[object] = [school_id]
    if action:
        sql += " AND action = ?"
        params.append(action)
    sql += " ORDER BY created_at DESC LIMIT ?"
    params.append(max(1, min(limit, 500)))
    return [dict(row) for row in db.query(sql, params)]


def purge_before(db: Database, cutoff_iso: str) -> int:
    """按保留期清理；返回删除行数。管理员可手工触发。"""
    return db.execute("DELETE FROM audit_log WHERE created_at < ?", (cutoff_iso,))


__all__ = ["dumps", "new_id", "purge_before", "query", "record"]
