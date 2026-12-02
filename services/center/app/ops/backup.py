"""备份与恢复。

备份对象是中心的数据库（账号、知识库、审计、事件）。数据库用 ``VACUUM INTO``
生成一致快照，而不是直接复制处于 WAL 状态的库文件。

恢复是显式动作：目标目录非空时拒绝，除非 ``force=True``；解包时拒绝绝对路径与
上跳路径，避免归档里的路径穿越。
"""

from __future__ import annotations

import argparse
import shutil
import sqlite3
import sys
import tempfile
import zipfile
from pathlib import Path

DB_NAME = "center.db"
ARCHIVE_DB = "center.db"
REQUIRED_TABLES = ("schools", "kb_documents", "audit_log")


class BackupError(RuntimeError):
    """备份或恢复失败；消息可直接展示给运维人员。"""


def create_backup(data_dir: Path, out_path: Path) -> dict:
    data_dir = Path(data_dir).resolve()
    db_path = data_dir / DB_NAME
    if not db_path.is_file():
        raise BackupError(f"数据库不存在：{db_path}")
    out_path = Path(out_path).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="edu-center-backup-") as tmp:
        snapshot = Path(tmp) / DB_NAME
        source = sqlite3.connect(str(db_path))
        try:
            source.execute("VACUUM INTO ?", (str(snapshot),))
        except sqlite3.Error as exc:
            raise BackupError(f"数据库快照失败：{exc}") from exc
        finally:
            source.close()

        with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.write(snapshot, ARCHIVE_DB)
    return {"archive": str(out_path), "bytes": out_path.stat().st_size}


def restore_backup(archive_path: Path, data_dir: Path, *, force: bool = False) -> dict:
    archive_path = Path(archive_path).resolve()
    if not archive_path.is_file():
        raise BackupError(f"归档不存在：{archive_path}")
    data_dir = Path(data_dir).resolve()
    if data_dir.exists() and any(data_dir.iterdir()) and not force:
        raise BackupError(f"目标目录非空：{data_dir}；确认覆盖请使用 force")

    with tempfile.TemporaryDirectory(prefix="edu-center-restore-") as tmp:
        staging = Path(tmp)
        with zipfile.ZipFile(archive_path) as archive:
            for member in archive.infolist():
                if member.filename.startswith("/") or ".." in Path(member.filename).parts:
                    raise BackupError(f"归档包含非法路径：{member.filename}")
            archive.extractall(staging)

        restored_db = staging / ARCHIVE_DB
        if not restored_db.is_file():
            raise BackupError("归档中没有数据库文件")
        connection = sqlite3.connect(str(restored_db))
        try:
            result = connection.execute("PRAGMA integrity_check").fetchone()
            if not result or result[0] != "ok":
                raise BackupError(f"数据库完整性检查失败：{result}")
            tables = {
                str(row[0])
                for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
            }
        finally:
            connection.close()
        missing = [table for table in REQUIRED_TABLES if table not in tables]
        if missing:
            raise BackupError(f"归档不是校内中心的数据库（缺少表：{', '.join(missing)}）")

        data_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(restored_db, data_dir / DB_NAME)

    return {"data_dir": str(data_dir), "restored": True}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="校内中心备份/恢复")
    sub = parser.add_subparsers(dest="command", required=True)

    backup = sub.add_parser("create", help="生成备份归档")
    backup.add_argument("--data-dir", required=True)
    backup.add_argument("--out", required=True)

    restore = sub.add_parser("restore", help="从归档恢复")
    restore.add_argument("--archive", required=True)
    restore.add_argument("--data-dir", required=True)
    restore.add_argument("--force", action="store_true")

    args = parser.parse_args(argv)
    try:
        if args.command == "create":
            result = create_backup(Path(args.data_dir), Path(args.out))
        else:
            result = restore_backup(Path(args.archive), Path(args.data_dir), force=args.force)
    except BackupError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    for key, value in result.items():
        print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
