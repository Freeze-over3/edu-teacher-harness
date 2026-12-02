"""备份与恢复：一致性、拒绝覆盖、拒绝路径穿越、拒绝外来库。"""

from __future__ import annotations

import sqlite3
import zipfile

import pytest

from app.ops.backup import BackupError, create_backup, restore_backup


def _seed_document(client, admin) -> dict:
    response = client.post(
        "/api/kb/documents",
        json={"corpus": "school", "title": "备份资料", "body": "备份前写入的内容。"},
        headers=admin["headers"],
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_backup_then_restore_roundtrip(client, admin, tmp_path):
    document = _seed_document(client, admin)
    data_dir = client.app.state.settings.data_dir
    archive = tmp_path / "backup.zip"

    created = create_backup(data_dir, archive)
    assert archive.is_file()
    assert created["bytes"] > 0

    target = tmp_path / "restored"
    restore_backup(archive, target)

    connection = sqlite3.connect(str(target / "center.db"))
    try:
        row = connection.execute("SELECT title FROM kb_documents WHERE id = ?", (document["id"],)).fetchone()
    finally:
        connection.close()
    assert row == ("备份资料",)


def test_restore_refuses_non_empty_target(client, admin, tmp_path):
    _seed_document(client, admin)
    archive = tmp_path / "backup.zip"
    create_backup(client.app.state.settings.data_dir, archive)

    target = tmp_path / "occupied"
    target.mkdir()
    (target / "keep.txt").write_text("keep", encoding="utf-8")
    with pytest.raises(BackupError):
        restore_backup(archive, target)

    restore_backup(archive, target, force=True)
    assert (target / "center.db").is_file()


def test_restore_rejects_path_traversal(tmp_path):
    archive = tmp_path / "evil.zip"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr("../evil.txt", "x")
        handle.writestr("center.db", b"not a database")
    with pytest.raises(BackupError):
        restore_backup(archive, tmp_path / "target")


def test_restore_rejects_foreign_archive(tmp_path):
    archive = tmp_path / "foreign.zip"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr("center.db", b"")
    with pytest.raises(BackupError):
        restore_backup(archive, tmp_path / "target2")


def test_backup_requires_existing_database(tmp_path):
    with pytest.raises(BackupError):
        create_backup(tmp_path, tmp_path / "out.zip")
