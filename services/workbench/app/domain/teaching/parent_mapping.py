"""从企业微信家校通讯录自动同步学生↔家长映射，避免学校手工导表。"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
import uuid

from fastapi import Depends

from app.api.deps import get_db, get_settings
from app.core.config import Settings
from app.core.db import Database
from app.core.errors import AppError
from app.core.clock import now_iso


def _compact(value: str) -> str:
    return re.sub(r"[（）()\s·]+", "", value or "")


def _remote_class(value: str) -> str:
    parts = [part for part in (value or "").split() if part]
    grade = next((part for part in parts if part.endswith("年级")), "")
    class_part = next((part for part in reversed(parts) if part.endswith("班")), "")
    if not grade or not class_part:
        return _compact(value)
    return _compact(grade + class_part)


def sync(db: Database, settings: Settings) -> dict:
    request = urllib.request.Request(
        (settings.center_url or "").rstrip("/") + "/api/channels/wecom/students",
        headers={"Authorization": "Bearer " + (settings.token or "")},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.loads(response.read() or b"{}")
    except (urllib.error.URLError, TimeoutError) as exc:
        raise AppError(502, "wecom_unreachable", f"读取家校通讯录失败：{type(exc).__name__}") from exc

    local_classes = {str(row["id"]): str(row["name"]) for row in db.query("SELECT id, name FROM org_classes WHERE deleted_at IS NULL")}
    local_students: dict[tuple[str, str], list[dict]] = {}
    for row in db.query(
        """SELECT s.id, s.name, s.class_id, c.name AS class_name
             FROM class_edu_students s JOIN org_classes c ON c.id = s.class_id
            WHERE s.deleted_at IS NULL"""
    ):
        key = (_compact(str(row["name"])), _compact(str(row["class_name"])))
        local_students.setdefault(key, []).append({"id": str(row["id"]), "class_id": str(row["class_id"]), "class_name": str(row["class_name"])})

    matched = 0
    unsubscribed = 0
    ambiguous: list[dict] = []
    unmatched: list[str] = []
    for student in payload.get("items", []):
        name = str(student.get("name") or "").strip()
        remote_class = _remote_class(str(student.get("class_name") or ""))
        candidates = local_students.get((_compact(name), remote_class), [])
        parents = student.get("parents") or []
        if len(candidates) != 1 or not parents:
            if len(candidates) > 1:
                ambiguous.append({"name": name, "class_name": remote_class, "candidates": len(candidates)})
            else:
                unmatched.append(f"{name}（{remote_class or '未匹配班级'}）")
            continue
        candidate = candidates[0]
        for parent in parents:
            if not parent.get("is_subscribe"):
                unsubscribed += 1
            parent_userid = str(parent.get("parent_userid") or "")
            if not parent_userid:
                continue
            db.execute(
                """INSERT INTO student_parent_map
                       (id, student_id, class_id, class_name, student_name, student_userid,
                        parent_userid, relation, source, status, is_subscribe, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'wecom', 'auto', ?, ?)
                   ON CONFLICT(student_id, parent_userid) DO UPDATE SET
                       relation = excluded.relation, class_name = excluded.class_name, created_at = excluded.created_at""",
                (
                    uuid.uuid4().hex,
                    candidate["id"],
                    candidate["class_id"],
                    candidate["class_name"],
                    name,
                    str(student.get("student_userid") or ""),
                    parent_userid,
                    str(parent.get("relation") or ""),
                    1 if parent.get("is_subscribe") else 0,
                    now_iso(),
                ),
            )
        matched += 1
    return {"matched": matched, "unsubscribed": unsubscribed, "ambiguous": ambiguous, "unmatched": unmatched, "total": len(payload.get("items", []))}
