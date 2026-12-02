"""DeepTutor 入库 outbox：命令、状态与失败重试。"""

from __future__ import annotations

from dataclasses import replace
from subprocess import CompletedProcess

from app.domain import kb_engine


def test_engine_pushes_document_and_marks_indexed(client, admin, settings, monkeypatch):
    response = client.post(
        "/api/kb/documents",
        json={"corpus": "school", "title": "推送验证", "body": "勾股定理课堂导入。"},
        headers=admin["headers"],
    )
    document_id = response.json()["id"]
    db = client.app.state.db
    kb_engine.enqueue(db, document_id=document_id)

    calls = []

    def fake_run(command, **kwargs):
        calls.append((command, kwargs.get("env")))
        return CompletedProcess(command, 0, "ok", "")

    monkeypatch.setattr(kb_engine.subprocess, "run", fake_run)
    engine_settings = replace(settings, deeptutor_cmd="/opt/deeptutor/bin/deeptutor", deeptutor_home=str(settings.data_dir))

    assert kb_engine.process_once(db, engine_settings) is True
    assert calls and calls[0][0][:4] == ["/opt/deeptutor/bin/deeptutor", "kb", "add", "edu-school"]
    row = db.query_one("SELECT deep_ref, engine_status FROM kb_documents WHERE id = ?", (document_id,))
    assert row["deep_ref"] == "edu-school"
    assert row["engine_status"] == "indexed"


def test_engine_failure_keeps_job_for_retry(client, admin, settings, monkeypatch):
    response = client.post(
        "/api/kb/documents",
        json={"corpus": "public", "title": "失败验证", "body": "内容"},
        headers=admin["headers"],
    )
    document_id = response.json()["id"]
    db = client.app.state.db
    kb_engine.enqueue(db, document_id=document_id)
    monkeypatch.setattr(
        kb_engine.subprocess, "run", lambda command, **kwargs: CompletedProcess(command, 1, "", "boom")
    )
    engine_settings = replace(settings, deeptutor_cmd="/opt/deeptutor/bin/deeptutor")
    assert kb_engine.process_once(db, engine_settings) is True
    job = db.query_one("SELECT attempts, status FROM kb_engine_jobs WHERE document_id = ?", (document_id,))
    assert job["attempts"] == 1
    assert job["status"] == "pending"
