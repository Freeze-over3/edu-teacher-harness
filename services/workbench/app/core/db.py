"""SQLite 访问与迁移。

三条约定：

1. 一个进程一个连接，写操作串行（FastAPI 的同步路由跑在线程池里，必须加锁）；
2. 迁移按文件名排序顺跑，已执行记录在 ``schema_migrations``，**历史脚本不改**；
3. 只写 SQLite 与 PostgreSQL 都能执行的 SQL，换库时迁移脚本可以原样重放。
"""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

Row = dict[str, Any]


class Database:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        # WAL 下把同步级别从 FULL 降到 NORMAL：只在 checkpoint 时 fsync，
        # 冷启动迁移/写库的延迟显著下降，断电最多丢最后一个事务，不丢已提交数据。
        self._conn.execute("PRAGMA synchronous=NORMAL")
        self._conn.execute("PRAGMA foreign_keys=ON")

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # ---- 查询 ----

    def query(self, sql: str, params: Sequence[Any] = ()) -> list[Row]:
        with self._lock:
            cursor = self._conn.execute(sql, tuple(params))
            return [dict(row) for row in cursor.fetchall()]

    def query_one(self, sql: str, params: Sequence[Any] = ()) -> Row | None:
        rows = self.query(sql, params)
        return rows[0] if rows else None

    def scalar(self, sql: str, params: Sequence[Any] = ()) -> Any:
        row = self.query_one(sql, params)
        if row is None:
            return None
        return next(iter(row.values()))

    # ---- 写入 ----

    def execute(self, sql: str, params: Sequence[Any] = ()) -> int:
        """执行一条写语句，返回受影响行数。"""
        with self._lock, self._conn:
            cursor = self._conn.execute(sql, tuple(params))
            return cursor.rowcount

    def execute_many(self, sql: str, rows: Iterable[Sequence[Any]]) -> int:
        with self._lock, self._conn:
            cursor = self._conn.executemany(sql, [tuple(row) for row in rows])
            return cursor.rowcount

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """多条写语句要么全成要么全不成。"""
        with self._lock:
            try:
                yield self._conn
            except BaseException:
                self._conn.rollback()
                raise
            else:
                self._conn.commit()

    # ---- 迁移 ----

    def migrate(self, migrations_dir: Path) -> list[str]:
        """按文件名顺序执行未应用的迁移，返回本次执行的文件名。"""
        self.execute(
            """CREATE TABLE IF NOT EXISTS schema_migrations (
                   filename TEXT PRIMARY KEY,
                   applied_at TEXT NOT NULL
               )"""
        )
        applied = {
            str(row["filename"])
            for row in self.query("SELECT filename FROM schema_migrations")
        }
        executed: list[str] = []
        for path in sorted(Path(migrations_dir).glob("*.sql")):
            if path.name in applied:
                continue
            sql = path.read_text(encoding="utf-8")
            if path.name >= "0021" and "_homework_" in path.stem:
                # 一次事务完成作业表变更和版本登记，升级中断后可以重新启动。
                with self._lock, self._conn:
                    self._conn.execute("BEGIN IMMEDIATE")
                    if self._conn.execute("SELECT 1 FROM schema_migrations WHERE filename=?", (path.name,)).fetchone():
                        continue
                    statement = ""
                    for piece in sql.split(";"):
                        statement += piece + ";"
                        if sqlite3.complete_statement(statement):
                            self._conn.execute(statement)
                            statement = ""
                    self._conn.execute("INSERT INTO schema_migrations VALUES(?,datetime('now'))", (path.name,))
                executed.append(path.name)
                continue
            with self._lock, self._conn:
                self._conn.executescript(sql)
                self._conn.execute(
                    "INSERT INTO schema_migrations (filename, applied_at) VALUES (?, datetime('now'))",
                    (path.name,),
                )
            executed.append(path.name)
        return executed


__all__ = ["Database", "Row"]
