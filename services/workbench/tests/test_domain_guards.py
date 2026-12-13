"""跨模块的小修：审计事务、node 查找、知识库清理、事件排序与转义、题库公共函数。"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.api.deps import CenterResult
from app.core.errors import AppError, BadRequest


def test_audit_log_and_outbox_are_written_in_one_transaction(client):
    from app.domain import audit
    db = client.app.state.db
    audit.record(db, action="unit.check", subject="s1")
    assert db.scalar("SELECT COUNT(*) FROM audit_log WHERE action = 'unit.check'") == 1
    assert db.scalar(
        "SELECT COUNT(*) FROM audit_outbox WHERE id IN (SELECT id FROM audit_log WHERE action = 'unit.check')"
    ) == 1

    # 第二次写失败时，第一次写也要回滚：不留"记了但报不出去"的半条记录
    db.execute("DROP TABLE audit_outbox")
    with pytest.raises(Exception):
        audit.record(db, action="unit.rollback", subject="s2")
    assert db.scalar("SELECT COUNT(*) FROM audit_log WHERE action = 'unit.rollback'") == 0


def test_node_lookup_reports_missing_node(monkeypatch):
    from app.domain.lesson_prep import preview_pdf

    monkeypatch.setattr(preview_pdf.shutil, "which", lambda name: None)
    with pytest.raises(AppError) as excinfo:
        preview_pdf.find_node()
    assert excinfo.value.code == "node_missing"


def test_deleting_knowledge_removes_personal_copy(client, settings):
    created = client.post("/api/knowledge", json={"title": "教案草稿", "body": "第一段"}).json()
    personal = settings.documents_dir / "knowledge" / "personal"
    assert list(personal.glob("*.md"))

    response = client.delete(f"/api/knowledge/{created['id']}")
    assert response.status_code == 200, response.text
    assert list(personal.glob("*.md")) == []


def test_listing_personal_files_skips_files_that_vanished(client, settings, monkeypatch):
    from app.domain import knowledge
    personal = settings.documents_dir / "knowledge" / "personal"
    personal.mkdir(parents=True, exist_ok=True)
    (personal / "a.txt").write_text("x", encoding="utf-8")
    (personal / "b.txt").write_text("y", encoding="utf-8")

    original = Path.stat

    def flaky(self, *args, **kwargs):
        if self.name == "b.txt":
            raise OSError("文件刚被删掉")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, "stat", flaky)
    items = knowledge.list_personal_files(settings.workspace_root, documents_dir=settings.documents_dir)
    assert [item["filename"] for item in items] == ["a.txt"]


def test_events_sort_by_timestamp_and_escape_ack_id(client):
    from app.domain import events
    db = client.app.state.db
    db.execute(
        "INSERT INTO events (id, kind, title, body, payload, created_at, source) VALUES (?,?,?,?,?,?,?)",
        ("e/1", "notice", "甲", "", "{}", "2026-12-11T10:00:00+08:00", "center"),
    )
    db.execute(
        "INSERT INTO events (id, kind, title, body, payload, created_at, source) VALUES (?,?,?,?,?,?,?)",
        ("e2", "notice", "乙", "", "{}", "2026-12-11T03:00:00Z", "center"),
    )
    # 字符串排序会把 10:00+08:00 排在 03:00Z 前面；按时间戳才对
    listed = client.get("/api/events?limit=10").json()["items"]
    assert [item["id"] for item in listed] == ["e2", "e/1"]

    calls = []

    class _Center:
        def post(self, path, token, *, json=None, timeout=None):
            calls.append(path)
            return CenterResult(True, {"ok": True}, "")

    events.ack(db, _Center(), "token", "e/1")
    assert calls == ["/api/events/e%2F1/ack"]


def test_generate_questions_requires_subject():
    from app.domain.teaching import homework_generation

    with pytest.raises(BadRequest):
        homework_generation.generate_questions(
            None,
            "token",
            "九年级",
            {"scope": "分数", "count": 1, "difficulty": "easy"},
        )


def test_question_cleaning_is_a_public_function():
    from app.domain.teaching import homework_set

    assert callable(homework_set.clean_questions)
    assert not hasattr(homework_set, "_clean_questions")


def test_preview_pdf_dropped_dead_cache_helpers():
    from app.domain.lesson_prep import preview_pdf

    assert not hasattr(preview_pdf, "cached_page")
    assert not hasattr(preview_pdf, "cached_page_count")
