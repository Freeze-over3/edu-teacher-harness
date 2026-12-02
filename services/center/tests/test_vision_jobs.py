"""图片识别审批：敏感区先申请，教师批准后才处理。"""

from __future__ import annotations

import base64

from app.core.config import Settings
from app.domain import kb_engine

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def _ingest(client, admin, **overrides):
    payload = {
        "filename": "page.png",
        "file_base64": base64.b64encode(PNG).decode(),
        "zone": "class",
        "license": "school",
        "approved": False,
        "save": True,
        "title": "班级学情图片",
    }
    payload.update(overrides)
    return client.post("/api/kb/ingest/vision", json=payload, headers=admin["headers"])


def test_sensitive_image_waits_for_teacher_and_is_processed_after_approval(client, admin, teacher, monkeypatch):
    monkeypatch.setattr("app.domain.vision.analyze", lambda *args, **kwargs: {"text": "识别出的班级学情图示"})
    created = _ingest(client, admin)
    assert created.status_code == 200, created.text
    body = created.json()
    assert body["status"] == "pending_approval"

    jobs = client.get("/api/kb/vision-jobs", headers=teacher["headers"]).json()["items"]
    assert jobs and jobs[0]["id"] == body["job_id"]

    approved = client.post(f"/api/kb/vision-jobs/{body['job_id']}/approve", headers=teacher["headers"])
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "processed"
    assert approved.json()["document_id"]


def test_rejected_image_is_not_processed(client, admin, teacher, monkeypatch):
    monkeypatch.setattr("app.domain.vision.analyze", lambda *args, **kwargs: {"text": "不应出现"})
    body = _ingest(client, admin, zone="controlled").json()
    rejected = client.post(
        f"/api/kb/vision-jobs/{body['job_id']}/reject", json={"note": "不允许出校"}, headers=teacher["headers"]
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"
    assert client.get("/api/kb/vision-jobs", headers=teacher["headers"]).json()["items"] == []


def test_engine_jobs_are_only_queued_when_deeptutor_is_configured():
    assert kb_engine.enabled(Settings(data_dir="/tmp", db_path="/tmp/c.db")) is False
    settings = Settings(data_dir="/tmp", db_path="/tmp/c.db", deeptutor_cmd="/usr/bin/deeptutor", deeptutor_kb_prefix="edu")
    assert kb_engine.enabled(settings) is True
    assert kb_engine.kb_name(settings, "school") == "edu-school"
