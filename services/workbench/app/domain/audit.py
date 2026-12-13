"""本机审计 + 待上报队列。

两条通道：

- 本地：教师自己的机器上留一份完整记录（生成、确认、写入、删除），断网也照记；
- 中心：只补报关键动作的元数据，中心不可达时进 outbox，下次启动或下次成功调用时补上。

补报不会改变本地记录，也不以"上报成功"为写入前提——否则断网就等于不能工作。
"""

from __future__ import annotations

import json
import logging
import threading
import uuid

from app.core.clock import now_iso
from app.core.db import Database
from app.domain.center import Center

MAX_BATCH = 50
MAX_AUDIT_ROWS = 10_000
MAX_OUTBOX_ROWS = 20_000
PRUNE_EVERY = 50
_records_since_prune = 0
_records_lock = threading.Lock()


def _prune(db: Database) -> None:
    """按行数保留最近记录，避免长期使用后数据库无界增长。"""
    db.execute(
        """DELETE FROM audit_log WHERE id IN (
               SELECT id FROM audit_log ORDER BY created_at DESC LIMIT -1 OFFSET ?
           )""",
        (MAX_AUDIT_ROWS,),
    )
    db.execute(
        """DELETE FROM audit_outbox WHERE id IN (
               SELECT id FROM audit_outbox ORDER BY created_at DESC LIMIT -1 OFFSET ?
           )""",
        (MAX_OUTBOX_ROWS,),
    )


def record(db: Database, *, action: str, subject: str = "", detail: dict | None = None) -> str:
    record_id = uuid.uuid4().hex
    stamp = now_iso()
    payload = json.dumps(
        {"action": action, "subject": subject, "detail": detail or {}, "occurred_at": stamp},
        ensure_ascii=False,
        sort_keys=True,
    )
    # 本地留痕与待上报队列要么都写、要么都不写：两次 INSERT 走同一个事务。
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO audit_log (id, action, subject, detail, created_at) VALUES (?, ?, ?, ?, ?)",
            (record_id, action, subject, json.dumps(detail or {}, ensure_ascii=False, sort_keys=True), stamp),
        )
        conn.execute(
            "INSERT INTO audit_outbox (id, payload, created_at) VALUES (?, ?, ?)",
            (record_id, payload, stamp),
        )
    logging.getLogger(__name__).info("audit %s %s", action, subject)
    # 计数器是进程内状态：先在锁内取快照，再决定要不要裁剪。
    global _records_since_prune
    with _records_lock:
        _records_since_prune += 1
        should_prune = _records_since_prune >= PRUNE_EVERY
        if should_prune:
            _records_since_prune = 0
    if should_prune:
        _prune(db)
    return record_id


def query(db: Database, *, action: str = "", limit: int = 100) -> list[dict]:
    sql = "SELECT id, action, subject, detail, created_at FROM audit_log"
    params: list[object] = []
    if action:
        sql += " WHERE action = ?"
        params.append(action)
    sql += " ORDER BY created_at DESC LIMIT ?"
    params.append(max(1, min(limit, 500)))
    return [dict(row) for row in db.query(sql, params)]


def pending_count(db: Database) -> int:
    return int(db.scalar("SELECT COUNT(*) FROM audit_outbox WHERE sent_at IS NULL") or 0)


def flush(db: Database, center: Center, token: str) -> dict:
    """把待上报条目送到中心；失败的行保持待上报。"""
    if not center.enabled():
        return {"sent": 0, "pending": pending_count(db), "error": "未配置校内中心地址"}
    if not token:
        return {"sent": 0, "pending": pending_count(db), "error": "缺少教师令牌"}
    rows = db.query(
        "SELECT id, payload FROM audit_outbox WHERE sent_at IS NULL ORDER BY created_at LIMIT ?",
        (MAX_BATCH,),
    )
    if not rows:
        return {"sent": 0, "pending": 0, "error": ""}
    items = []
    for row in rows:
        try:
            items.append(json.loads(str(row["payload"])))
        except ValueError:
            # 坏行直接标记已发送，避免一条脏数据卡住整个队列。
            db.execute("UPDATE audit_outbox SET sent_at = ? WHERE id = ?", (now_iso(), str(row["id"])))
    result = center.post("/api/audit/events", token, json={"items": items})
    if not result.ok:
        return {"sent": 0, "pending": pending_count(db), "error": result.error}
    stamps = []
    for row in rows:
        db.execute("UPDATE audit_outbox SET sent_at = ? WHERE id = ? AND sent_at IS NULL", (now_iso(), str(row["id"])))
        stamps.append(str(row["id"]))
    return {"sent": len(stamps), "pending": pending_count(db), "error": ""}


__all__ = ["flush", "pending_count", "query", "record"]
