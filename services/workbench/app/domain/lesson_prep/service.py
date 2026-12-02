"""课程包（本机）：版本固化、校验与确认。

与云端时代的分工差别只有一处：课程包存在教师自己的机器上（ADR-0013 D5），
云端不再保存资产，也不再有"上传成品"这一步。

仍然保留的三条判断：

1. 生成本身属于 DSH 会话，这里只接收结果并校验结构；
2. 块类型是闭集、字段是白名单（见 :mod:`app.domain.lesson_prep.spec`）；
3. 确认只确认"当前版本"，修订必须产生新版本。
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path

from app.core.clock import now_iso
from app.core.db import Database
from app.core.errors import BadRequest, Conflict, NotFound
from app.domain import audit
from app.domain.lesson_prep import spec

REQUIRED_CHECKS = ("objective_match", "answer_correct", "activity_feasible")


def save(db: Database, *, payload: dict, title: str | None = None, idempotency_key: str = "") -> dict:
    document = _prepare(payload)
    key = (idempotency_key or "").strip()
    # 带幂等键时用确定性 id：同一份内容重复提交只会落到同一个课程包，不产生重复资产。
    plan_id = uuid.uuid5(uuid.NAMESPACE_URL, "edu-lesson-plan:" + key).hex if key else uuid.uuid4().hex
    stamp = now_iso()
    label = (title or _default_title(document)).strip()[:200]
    created = False
    with db.transaction() as conn:
        created = (
            conn.execute(
                """INSERT INTO lesson_plans (id, title, status, current_version, created_at, updated_at)
                   VALUES (?, ?, 'draft', 1, ?, ?) ON CONFLICT(id) DO NOTHING""",
                (plan_id, label, stamp, stamp),
            ).rowcount
            == 1
        )
        if created:
            conn.execute(
                """INSERT INTO lesson_plan_versions (id, plan_id, version, document, note, created_at)
                   VALUES (?, ?, 1, ?, '初稿', ?)""",
                (uuid.uuid4().hex, plan_id, _encode(document), stamp),
            )
    if created:
        audit.record(db, action="lesson.saved", subject=plan_id, detail={"title": label})
    return get_plan(db, plan_id)


def add_version(db: Database, *, plan_id: str, payload: dict, note: str = "", idempotency_key: str = "") -> dict:
    plan = _require_plan(db, plan_id)
    document = _prepare(payload)
    key = (idempotency_key or "").strip()
    version = int(plan["current_version"]) + 1
    # 幂等键去重：同一份修订内容重复提交只产生一个版本，不重复推进版本号。
    version_id = uuid.uuid5(uuid.NAMESPACE_URL, "edu-lesson-version:" + key).hex if key else uuid.uuid4().hex
    stamp = now_iso()
    created = False
    with db.transaction() as conn:
        created = (
            conn.execute(
                "INSERT INTO lesson_plan_versions (id, plan_id, version, document, note, created_at) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(id) DO NOTHING",
                (version_id, plan_id, version, _encode(document), (note or "").strip()[:500], stamp),
            ).rowcount
            == 1
        )
        if created:
            conn.execute(
                "UPDATE lesson_plans SET current_version = ?, status = 'draft', updated_at = ? WHERE id = ?",
                (version, stamp, plan_id),
            )
    if created:
        audit.record(db, action="lesson.version_added", subject=plan_id, detail={"version": version})
    return get_plan(db, plan_id)


def list_plans(db: Database, *, limit: int = 50) -> list[dict]:
    rows = db.query(
        """SELECT p.id, p.title, p.status, p.current_version, p.created_at, p.updated_at, p.confirmed_at,
                  (SELECT COUNT(*) FROM lesson_files f WHERE f.plan_id = p.id) AS files
             FROM lesson_plans p ORDER BY p.updated_at DESC LIMIT ?""",
        (max(1, min(limit, 200)),),
    )
    return [
        {
            "id": str(row["id"]),
            "title": str(row["title"]),
            "status": str(row["status"]),
            "version": int(row["current_version"]),
            "files": int(row["files"]),
            "created_at": str(row["created_at"]),
            "updated_at": str(row["updated_at"]),
            "confirmed_at": row["confirmed_at"],
        }
        for row in rows
    ]


def get_plan(db: Database, plan_id: str, *, version: int | None = None) -> dict:
    plan = _require_plan(db, plan_id)
    target = int(version or plan["current_version"])
    row = db.query_one(
        "SELECT document, version FROM lesson_plan_versions WHERE plan_id = ? AND version = ?",
        (plan_id, target),
    )
    if row is None:
        raise NotFound("课程包版本")
    try:
        document = json.loads(str(row["document"]))
    except ValueError as exc:
        raise NotFound("课程包内容") from exc
    if not isinstance(document, dict):
        raise NotFound("课程包内容")
    return {
        "asset": {
            "id": str(plan["id"]),
            "title": str(plan["title"]),
            "version": int(row["version"]),
            "current_version": int(plan["current_version"]),
            "status": str(plan["status"]),
            "created_at": str(plan["created_at"]),
            "updated_at": str(plan["updated_at"]),
            "confirmed_at": plan["confirmed_at"],
        },
        "document": document,
        "issues": [item for item in spec.validate(document) if item.get("level") != "error"],
        "completeness": spec.completeness(document),
        "files": _files(db, plan_id),
    }


def confirm(db: Database, plan_id: str, *, checks: dict, note: str = "") -> dict:
    plan = _require_plan(db, plan_id)
    manual = checks.get("manual")
    if not isinstance(manual, list):
        raise BadRequest("缺少人工核对项", code="missing_checks")
    normalized = {str(item) for item in manual}
    missing = [key for key in REQUIRED_CHECKS if key not in normalized]
    if missing:
        raise BadRequest("三项人工核对都要打勾：" + "、".join(missing), code="checks_incomplete")
    if plan["status"] == "confirmed":
        raise Conflict("这个版本已经确认过了", code="already_confirmed")

    # 回检（ADR-0013 D6）：成品不全时先拦住，让问题停在教师眼前而不是流到分发环节。
    signals = readiness(db, plan_id)
    if signals["decision"] == "needs_revision":
        raise Conflict("课程包还不能确认：" + "；".join(signals["reasons"]), code="readiness_blocked")

    stamp = now_iso()
    db.execute(
        "UPDATE lesson_plans SET status = 'confirmed', confirmed_at = ?, updated_at = ?, checks = ? WHERE id = ?",
        (stamp, stamp, json.dumps({"manual": sorted(normalized), "note": (note or "")[:500]}, ensure_ascii=False), plan_id),
    )
    audit.record(
        db,
        action="lesson.confirmed",
        subject=plan_id,
        detail={"version": int(plan["current_version"]), "note": (note or "")[:200]},
    )
    return get_plan(db, plan_id)


def readiness(db: Database, plan_id: str) -> dict:
    """可观测的"能不能确认"：成品齐不齐、结构缺什么、警示项有几条。

    不用模型自评置信度（ADR-0013 D6）：这里只有能数出来的事实。
    """
    detail = get_plan(db, plan_id)
    filenames = [str(row["filename"]) for row in db.query("SELECT filename FROM lesson_files WHERE plan_id = ?", (plan_id,))]
    suffixes = {Path(name).suffix.lower() for name in filenames}
    has_docx = ".docx" in suffixes
    has_pptx = ".pptx" in suffixes
    warnings = [str(item.get("message", "")) for item in detail["issues"]]

    reasons: list[str] = []
    if not has_docx:
        reasons.append("缺 .docx 教案")
    if not has_pptx:
        reasons.append("缺 .pptx 课件")
    if not reasons and warnings:
        decision = "manual_review"
    elif reasons:
        decision = "needs_revision"
    else:
        decision = "ready"
    return {
        "plan_id": plan_id,
        "version": detail["asset"]["version"],
        "files": len(filenames),
        "has_docx": has_docx,
        "has_pptx": has_pptx,
        "completeness": detail["completeness"],
        "warnings": warnings,
        "decision": decision,
        "reasons": reasons,
    }


def _files(db: Database, plan_id: str) -> int:
    return int(db.scalar("SELECT COUNT(*) FROM lesson_files WHERE plan_id = ?", (plan_id,)) or 0)


def _require_plan(db: Database, plan_id: str):
    row = db.query_one("SELECT * FROM lesson_plans WHERE id = ?", (plan_id,))
    if row is None:
        raise NotFound("课程包")
    return row


def _prepare(payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise BadRequest("课程包必须是 JSON 对象", code="lesson_plan_invalid")
    document = spec.normalize_package(payload)
    blocking = [item for item in spec.validate(document) if item.get("level") == "error"]
    if blocking:
        raise BadRequest(
            "课程包未通过校验：" + "；".join(str(item["message"]) for item in blocking),
            code="lesson_plan_invalid",
        )
    return document


def _default_title(document: dict) -> str:
    meta = document.get("meta") or {}
    parts = [meta.get("grade"), meta.get("subject"), meta.get("lesson_title")]
    title = " · ".join(str(part) for part in parts if part)
    return title or "未命名课程包"


def _encode(document: dict) -> str:
    return json.dumps(document, ensure_ascii=False, sort_keys=True)


__all__ = [
    "REQUIRED_CHECKS",
    "add_version",
    "confirm",
    "get_plan",
    "list_plans",
    "readiness",
    "save",
]
