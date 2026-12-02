"""班级作业套题：草稿保存、确认与导出。

生成本身由 DSH 会话完成（模型按提示词产题），这里只做结构校验、持久化与导出。
不记录学生级对错，避免把敏感数据带进题库。
"""

from __future__ import annotations

import json
import math
import os
import re
import uuid
from dataclasses import replace
from datetime import date
from io import BytesIO

from app.core.clock import now_iso
from app.core.config import Settings
from app.core.db import Database
from app.core.errors import AppError, BadRequest, Conflict, NotFound
from app.domain import state
from app.domain.teaching import homework_channel, homework_delivery, parent_mapping

MAX_QUESTIONS = 60
DIFFICULTIES = ("easy", "medium", "hard", "mixed")


def _int_or_none(value) -> int | None:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if 1 <= number <= 6 else None


def _solo_or_none(value) -> int | None:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if 0 <= number <= 4 else None


def score_fields(item: dict) -> dict:
    raw = item.get("score", 1)
    try:
        score = float(1 if raw == "" else raw)
    except (TypeError, ValueError):
        raise BadRequest("单题分值须为正数") from None
    if isinstance(raw, bool) or not math.isfinite(score) or not 0 < score <= 10000 or round(score, 3) != score:
        raise BadRequest("单题分值须在 0 至 10000 之间，最多三位小数")
    tags = item.get("tags") or []
    if isinstance(tags, str):
        tags = re.split(r"[,，、;；]", tags)
    if not isinstance(tags, list) or any(not isinstance(t, str) for t in tags):
        raise BadRequest("标签应为文本或文本列表")
    tags = list(dict.fromkeys(t.strip() for t in tags if t.strip()))
    source = str(item.get("source") or "").strip()
    if len(tags) > 30 or any(len(t) > 80 for t in tags) or len(source) > 300:
        raise BadRequest("标签或来源过长")
    return {"score": score, "tags": tags, "source": source}


def _clean_questions(raw: list, *, manual_entry=False) -> list[dict]:
    if not isinstance(raw, list) or not raw:
        raise BadRequest("题目不能为空", code="missing_questions")
    if len(raw) > MAX_QUESTIONS:
        raise BadRequest(f"单套最多 {MAX_QUESTIONS} 题", code="too_many_questions")
    cleaned: list[dict] = []
    for index, item in enumerate(raw, start=1):
        if not isinstance(item, dict):
            raise BadRequest("题目格式不正确", code="bad_question")
        stem = str(item.get("stem") or "").strip()
        answer = str(item.get("answer") or "").strip()
        if not stem or (not answer and not manual_entry):
            raise BadRequest(f"第 {index} 题缺少题干或答案", code="incomplete_question")
        cleaned.append(
            {
                "no": index,
                **score_fields(item),
                "stem": stem[:2000],
                "answer": answer[:1000],
                "explanation": str(item.get("explanation") or "")[:1000],
                "knowledge_point": str(item.get("knowledge_point") or "")[:120],
                "difficulty": str(item.get("difficulty") or "")[:16],
                "type": str(item.get("type") or "练习")[:16],
                "kind": "subjective" if not answer or str(item.get("kind") or "").lower() == "subjective" else "objective",
                "bloom_level": _int_or_none(item.get("bloom_level")),
                "solo_level": _solo_or_none(item.get("solo_level")),
                "scenario_type": (str(item.get("scenario_type") or "") if str(item.get("scenario_type") or "") in ("常规", "新情境") else ""),
            }
        )
    return cleaned


def save_set(db: Database, payload: dict) -> dict:
    kind = payload.get("document_kind", "homework")
    if kind not in ("exam", "homework"):
        raise BadRequest("请选择试卷或作业")
    questions = _clean_questions(payload.get("questions"), manual_entry=kind == "homework" and payload.get("manual_entry") is True)
    difficulty = str(payload.get("difficulty") or "mixed")
    if difficulty not in DIFFICULTIES:
        raise BadRequest("难度只能是 easy/medium/hard/mixed", code="bad_difficulty")
    due, late = homework_delivery.deadline_values(payload.get("due_at"),payload.get("allow_late"))
    key = str(payload.get("idempotency_key") or "").strip()
    # 带幂等键时用确定性 id：同一份内容重复提交只会落到同一套题，不产生重复草稿。
    set_id = uuid.uuid5(uuid.NAMESPACE_URL, "edu-homework-set:" + key).hex if key else uuid.uuid4().hex
    stamp = now_iso()
    created = db.execute(
        """INSERT INTO homework_sets
               (id, class_id, student_id, subject, scope, extra_scope, layer, difficulty, question_count, questions, status, created_at, updated_at,due_at,allow_late,document_kind)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'draft', ?, ?, ?, ?, ?)
           ON CONFLICT(id) DO NOTHING""",
        (
            set_id,
            str(payload.get("class_id") or "")[:64],
            str(payload.get("student_id") or "")[:64],
            str(payload.get("subject") or "")[:32],
            str(payload.get("scope") or "")[:500],
            str(payload.get("extra_scope") or "")[:500],
            str(payload.get("layer") or "")[:16],
            difficulty,
            len(questions),
            json.dumps(questions, ensure_ascii=False),
            stamp,
            stamp,
            due,
            late,
            kind,
        ),
    )
    if not created:
        # 幂等重放：同一 idempotency_key 已生成过，直接返回已有套题。
        return get_set(db, set_id)
    return get_set(db, set_id)


# A legacy receipt can predate assigned_at. A failed retry does not undo an earlier delivery.
_DELIVERY_STATE = """COALESCE((SELECT d.status FROM homework_deliveries d WHERE d.set_id=s.id
    ORDER BY (d.status IN ('sent','partial','recorded')) DESC, d.created_at DESC, d.id DESC LIMIT 1),'')"""


def get_set(db: Database, set_id: str) -> dict:
    row = db.query_one(f"""SELECT s.*, c.name AS class_name, {_DELIVERY_STATE} AS delivery_state
        FROM homework_sets s LEFT JOIN org_classes c ON c.id=s.class_id WHERE s.id=?""", (set_id,))
    if row is None:
        raise NotFound("作业套题")
    return _view(dict(row))


def homework_from_exam(db: Database, exam_id: str) -> dict:
    exam = get_set(db, exam_id)
    if exam["document_kind"] != "exam" or exam["status"] != "confirmed":
        raise BadRequest("请先确认生成试卷")
    stamp = now_iso()
    db.execute("""INSERT INTO homework_sets
        (id,class_id,student_id,subject,scope,extra_scope,layer,difficulty,question_count,questions,status,created_at,updated_at,source_exam_id)
        SELECT ?,class_id,student_id,subject,scope,extra_scope,layer,difficulty,question_count,questions,'draft',?,?,id
        FROM homework_sets WHERE id=? ON CONFLICT(source_exam_id) WHERE source_exam_id IS NOT NULL DO NOTHING""",
        (uuid.uuid4().hex,stamp,stamp,exam_id))
    return get_set(db,db.scalar("SELECT id FROM homework_sets WHERE source_exam_id=?",(exam_id,)))


def list_sets(db: Database, *, class_id: str = "", limit: int = 20, subject: str = "") -> list[dict]:
    sql = "SELECT * FROM homework_sets"
    params: list[object] = []
    where = ["document_kind='homework'"]
    if class_id:
        where.append("class_id = ?")
        params.append(class_id)
    if subject:
        where.append("subject = ?")
        params.append(subject)
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY created_at DESC LIMIT ?"
    params.append(max(1, min(limit, 100)))
    return [_view(dict(row)) for row in db.query(sql, params)]


def desk_scope(assignments: list[dict]) -> set[tuple[str, str]]:
    today = date.today().isoformat()
    return {
        (row["class_name"], "" if row["role"] == "head_teacher" else row["subject"])
        for row in assignments if row["role"] in {"head_teacher", "subject_teacher"}
        and (not row.get("valid_from") or row["valid_from"] <= today)
        and (not row.get("valid_to") or row["valid_to"] >= today)
    }


def desk(db: Database, assignments: list[dict], kind: str = "homework") -> dict:
    """最近 100 套及更早已发放的任教材料，每份提交只计一次。"""
    scope = desk_scope(assignments)
    if not scope:
        return {"items": []}
    values = ", ".join("(?, ?)" for _ in scope)
    rows = db.query(
        f"""WITH allowed(class_name, subject) AS (VALUES {values}),
                 visible AS (
                    SELECT s.*, c.name AS class_name, {_DELIVERY_STATE} AS delivery_state, CASE WHEN s.assigned_at!='' THEN
                       (SELECT COUNT(*) FROM homework_assigned_students a WHERE a.set_id=s.id)
                       ELSE COALESCE(NULLIF((SELECT COUNT(*) FROM class_edu_students st WHERE st.class_id=c.id AND st.deleted_at IS NULL),0),c.student_count) END AS class_size
                    FROM homework_sets s JOIN org_classes c ON c.id = s.class_id
                    WHERE c.deleted_at IS NULL AND s.document_kind=? AND EXISTS (
                        SELECT 1 FROM allowed a WHERE a.class_name = c.name
                        AND (a.subject = '' OR a.subject = s.subject))),
                 recent AS (SELECT * FROM visible WHERE delivery_state IN ('sent','partial','recorded')
                    OR id IN (SELECT id FROM visible ORDER BY created_at DESC,id DESC LIMIT 100))
            SELECT r.*, (SELECT COUNT(*) FROM (
                 SELECT student_id FROM homework_submissions WHERE set_id=r.id UNION
                 SELECT student_id FROM homework_receipts WHERE set_id=r.id AND identity_verified=1 AND status NOT IN ('discarded','split'))) AS received,
                SUM(CASE WHEN g.grade_status = 'submitted' THEN 1 ELSE 0 END) AS pending,
                SUM(CASE WHEN g.grade_status = 'graded' THEN 1 ELSE 0 END) AS reviewing,
                SUM(CASE WHEN g.grade_status = 'confirmed' THEN 1 ELSE 0 END) AS reviewed,
                SUM(CASE WHEN g.grade_status = 'confirmed' THEN g.total_score ELSE 0 END) AS reviewed_score,
                SUM(CASE WHEN g.grade_status = 'confirmed' THEN g.max_score ELSE 0 END) AS reviewed_max,
                SUM(CASE WHEN g.grade_status IN ('graded', 'confirmed')
                    AND strftime('%Y-%m', g.graded_at, 'localtime') = strftime('%Y-%m','now','localtime')
                    THEN 1 ELSE 0 END) AS month_graded
            FROM recent r LEFT JOIN homework_submissions g ON g.set_id = r.id
            GROUP BY r.id ORDER BY r.created_at DESC, r.id DESC""",
        [part for pair in scope for part in pair] + [kind],
    )
    fields = ("class_name", "class_size", "received", "pending", "reviewing", "reviewed", "reviewed_score", "reviewed_max", "month_graded")
    return {"items": [{**_view(row), **{key: row[key] for key in fields}} for row in rows]}


def confirm_set(db: Database, set_id: str) -> dict:
    stamp = now_iso()
    # 乐观锁：仅当还不是 confirmed 时才推进，避免并发双击重复确认。
    updated = db.execute(
        "UPDATE homework_sets SET status = 'confirmed', confirmed_at = ?, updated_at = ? WHERE id = ? AND status != 'confirmed'",
        (stamp, stamp, set_id),
    )
    if not updated:
        row = db.query_one("SELECT id FROM homework_sets WHERE id = ?", (set_id,))
        if row is None:
            raise NotFound("作业套题")
        raise Conflict("这套题已确认", code="already_confirmed")
    return get_set(db, set_id)


def update_question_metadata(db: Database, set_id: str, question_no: int, payload: dict) -> dict:
    """教师抽审：修改单题的 bloom/SOLO/情境标注；已确认套题不允许改。"""
    data = get_set(db, set_id)
    if data["status"] != "draft":
        raise Conflict("套题已确认，不能再改题目标注", code="already_confirmed")
    questions = data["questions"]
    target = next((item for item in questions if int(item["no"]) == int(question_no)), None)
    if target is None:
        raise NotFound("题目")
    if "bloom_level" in payload:
        value = payload.get("bloom_level")
        target["bloom_level"] = None if value in (None, "") else _int_or_none(value)
    if "solo_level" in payload:
        value = payload.get("solo_level")
        target["solo_level"] = None if value in (None, "") else _solo_or_none(value)
    if "scenario_type" in payload:
        value = str(payload.get("scenario_type") or "")
        target["scenario_type"] = value if value in ("常规", "新情境") else ""
    db.execute(
        "UPDATE homework_sets SET questions = ?, updated_at = ? WHERE id = ?",
        (json.dumps(questions, ensure_ascii=False), now_iso(), set_id),
    )
    return {"set_id": set_id, "question": target}


def publish_request(db, settings, set_id, payload):
    if payload.get("mode") == "class_screen":
        from app.domain.teaching.homework_delivery_portal import portal_url
        base, local = portal_url(settings, db)
        result = homework_delivery.publish_to_students(db, get_set(db, set_id), None, None, screen=True)
        screen_url = base + "#screen." + result.pop("screen_key")
        return {**result, "screen_url": screen_url, "local_only": local}
    options = dict(due_at=payload.get("due_at"), allow_late=payload.get("allow_late"))
    if "notify_parents" not in payload:
        return publish_set(db, settings, set_id, note=str(payload.get("note") or ""), channel_name=str(payload.get("channel") or ""),
                           mode=str(payload.get("mode") or ""), retry_key=payload.get("request_id",""), **options)
    notify = payload["notify_parents"]
    if type(notify) is not bool:
        raise BadRequest("请选择是否同时通知家长")
    paper = get_set(db, set_id)
    published = homework_delivery.publish_to_students(db, paper, options["due_at"], options["allow_late"])
    if not notify:
        return {**published, "parent_status":"off", "note":published["note"]+"未通知家长，可自行转发二维码或 Word。"}
    mode = "school_file" if payload.get("mode") == "school_file" else ("personalized_parent" if paper["student_id"] else "class_parents")
    try:
        try:
            notice = publish_set(db, settings, set_id, channel_name="wecom_parent_app", mode=mode, **options)
        except BadRequest as missing:
            if missing.code != "missing_parent_mapping" or not settings.center_url:
                raise
            session = state.session(db, settings)
            parent_mapping.sync(db, replace(settings, token=session["token"] if session["valid"] else ""))
            notice = publish_set(db, settings, set_id, channel_name="wecom_parent_app", mode=mode, **options)
    except AppError as exc:
        reason = "这个班还没有绑定可接收通知的家长账号。可同步家长名单后重试，或自行转发二维码。" if exc.code=="missing_parent_mapping" else exc.message
        return {**published, "parent_status":exc.code, "note":published["note"]+"家长通知："+reason}
    return {**published, "parent_status":notice["status"], "note":published["note"]+"家长通知："+notice["note"]}


def publish_set(db: Database, settings: Settings, set_id: str, *, note: str = "", channel_name: str = "", mode: str = "", due_at=None, allow_late=None, retry_key="") -> dict:
    """发布作业：统一作业发给全班家长/班级群；个性化作业只发对应学生家长。"""
    data = get_set(db, set_id)
    if data["status"] != "confirmed":
        raise Conflict("套题确认后才能发布", code="not_confirmed")
    session = state.session(db, settings)
    settings = replace(settings, token=session["token"] if session["valid"] else "")
    target = mode or ("personalized_parent" if data.get("student_id") else "class_parents")
    if target == "dingtalk_homework":
        bindings = os.getenv("EDU_DINGTALK_CLASS_MAP", "").strip()
        if bindings:
            try:
                mapping = json.loads(bindings)
            except ValueError:
                mapping = None
            if not isinstance(mapping, dict):
                raise BadRequest("班级对应表格式错误，请检查 EDU_DINGTALK_CLASS_MAP。")
            binding = mapping.get(data["class_id"])
            if not isinstance(binding, str) or not binding.strip():
                raise BadRequest("所选班级尚未绑定钉钉家校本。")
            settings = replace(settings, dingtalk_class_id=binding.strip())
        elif settings.dingtalk_class_id and settings.dingtalk_class_id != data["class_id"] and db.scalar(
            "SELECT COUNT(*) FROM org_classes WHERE deleted_at IS NULL"
        ) > 1:
            raise BadRequest("工作台有多个班级，请先绑定所选班级的钉钉家校本。")
        channel = homework_channel.get_channel(settings, "dingtalk_homework")
    elif target == "school_file":
        channel = homework_channel.get_channel(settings, "wecom_parent_file")
    elif target == "group":
        wecom_webhook = state.get_meta(db, "wecom_group_webhook").strip()
        dingtalk_webhook = state.get_meta(db, "dingtalk_group_webhook").strip()
        if wecom_webhook:
            channel = homework_channel.WeComChannel(wecom_webhook)
        elif dingtalk_webhook:
            channel = homework_channel.DingTalkRelayChannel(
                settings, dingtalk_webhook, state.get_meta(db, "dingtalk_group_secret").strip()
            )
        else:
            channel = homework_channel.get_channel(settings, "wecom")
    else:
        channel = homework_channel.get_channel(settings, channel_name)

    mappings = db.query(
        """SELECT student_id, student_name, parent_userid, is_subscribe FROM student_parent_map
            WHERE class_id = ? AND parent_userid != ''""",
        (data["class_id"],),
    )
    if data.get("student_id"):
        mappings = [row for row in mappings if str(row["student_id"]) == data["student_id"]]
    eligible = {s["id"] for s in homework_delivery.roster(db, data)}
    mappings = [r for r in mappings if r["student_id"] in eligible]
    if not data.get("student_id") and data.get("layer") in {"top","middle","bottom"}:
        raise BadRequest("分层作业缺少明确的发放名单")
    parent_userids = []
    unsubscribed = 0
    for row in mappings:
        parent_userid = str(row["parent_userid"])
        if parent_userid and parent_userid not in parent_userids:
            parent_userids.append(parent_userid)
            if not int(row["is_subscribe"] or 0):
                unsubscribed += 1
    if target in ("group", "dingtalk_homework"):
        pass
    elif channel.name != "manual" and not parent_userids:
        raise BadRequest("没有可用的家长映射，请先在作业页同步家长映射", code="missing_parent_mapping")
    class_row = db.query_one("SELECT name FROM org_classes WHERE id = ?", (data["class_id"],))
    delivery = {
        "id": uuid.uuid4().hex,
        "set_id": set_id,
        "class_id": data["class_id"],
        "class_name": str(class_row["name"]) if class_row else "",
        "subject": data["subject"],
        "scope": data["scope"],
        "question_count": data["question_count"],
        "document_kind": data["document_kind"],
        "title": f"{'试卷' if data['document_kind']=='exam' else '作业'}发放：{data['subject'] or ''} {data['scope'] or ''}".strip(),
        "questions": [{"no": item.get("no"), "stem": item.get("stem"), "score": item.get("score",1)} for item in data.get("questions", [])],
        "extra_scope": data.get("extra_scope") or "",
        "layer": data.get("layer") or "",
        "channel": channel.name,
        "mode": target,
        "student_ids": [str(row["student_id"]) for row in mappings] if target != "group" else [],
        "parent_userids": parent_userids if target != "group" else [],
        "unsubscribed": unsubscribed,
        "note": (note or "")[:200],
    }
    due, _ = homework_delivery.deadline_values(data["due_at"] if due_at is None else due_at, allow_late)
    delivery["due_at"] = due
    delivery["message"] = homework_channel.build_message(delivery)
    if channel.name == "wecom_parent_app" and len(delivery["message"]["markdown"].encode("utf8")) > 2000:
        channel = homework_channel.get_channel(settings, "wecom_parent_file")
        delivery["channel"] = channel.name
    elif channel.name not in {"manual","wecom_parent_file","dingtalk_homework"} and len(delivery["message"]["markdown"].encode("utf8")) > 2000:
        raise BadRequest("题目超过本渠道正文长度，请选择 Word 文件发放")

    return homework_delivery.dispatch(db,data,delivery,channel,due_at,allow_late,retry_key)


def _view(row: dict) -> dict:
    try:
        questions = json.loads(row["questions"])
    except ValueError:
        questions = []
    return {
        "class_screen_supported": True,
        "id": str(row["id"]),
        "class_id": str(row["class_id"]),
        "class_name": row.get("class_name") or "",
        "delivery_state": row.get("delivery_state") or "",
        "document_kind": row["document_kind"],
        "source_exam_id": row.get("source_exam_id") or "",
        "student_id": str(row["student_id"] or ""),
        "subject": str(row["subject"]),
        "extra_scope": str(row["extra_scope"] or ""),
        "layer": str(row["layer"] or ""),
        "scope": str(row["scope"]),
        "difficulty": str(row["difficulty"]),
        "question_count": int(row["question_count"]),
        "questions": questions,
        "status": str(row["status"]),
        "created_at": str(row["created_at"]),
        "updated_at": str(row["updated_at"]),
        "confirmed_at": str(row["confirmed_at"]),
        "due_at": row["due_at"], "allow_late": bool(row["allow_late"]), "assigned_at": row["assigned_at"],
    }


__all__ = ["confirm_set", "get_set", "list_sets", "publish_set", "save_set", "update_question_metadata"]
