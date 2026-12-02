"""教师画像：账号决定地区、教材版本、任教班级、角色与外发渠道。"""

from __future__ import annotations

import json
import uuid
from datetime import datetime

from app.core.db import Database
from app.core.errors import NotFound
from app.domain import teacher_assignments

DEFAULT_PROFILE = {
    "roles": ["subject_teacher"],
    "region": "national",
    "stage": "六三学制",
    "subjects": ["语文", "数学", "英语"],
    "classes": [],
    "textbooks": {"语文": "统编版", "数学": "人教版", "英语": "人教版"},
    "channels": {"homework": "manual"},
    "permissions": ["lesson", "homework", "analysis", "class_edu"],
}


def _row_to_profile(row) -> dict:
    return {
        "teacher_id": str(row["teacher_id"]),
        "roles": json.loads(row["roles"] or "[]"),
        "region": str(row["region"] or "national"),
        "stage": str(row["stage"] or "六三学制"),
        "grade": str(row["grade"] or ""),
        "subjects": json.loads(row["subjects"] or "[]"),
        "classes": json.loads(row["classes"] or "[]"),
        "textbooks": json.loads(row["textbooks"] or "{}"),
        "channels": json.loads(row["channels"] or "{}"),
        "permissions": json.loads(row["permissions"] or "[]"),
        "updated_at": str(row["updated_at"]),
    }


def get_profile(db: Database, teacher_id: str) -> dict:
    row = db.query_one("SELECT * FROM teacher_profiles WHERE teacher_id = ?", (teacher_id,))
    if row is None:
        return {"teacher_id": teacher_id, **DEFAULT_PROFILE, "assignments": [], "updated_at": ""}
    profile = _row_to_profile(row)
    teacher = db.query_one("SELECT account, school_id FROM teachers WHERE id = ?", (teacher_id,))
    profile["assignments"] = (
        teacher_assignments.list_for_account(db, str(teacher["school_id"]), str(teacher["account"]))
        if teacher else []
    )
    return profile


def save_profile(db: Database, teacher_id: str, profile: dict) -> dict:
    stamp = datetime.now().isoformat(timespec="seconds")
    db.execute(
        """INSERT INTO teacher_profiles
               (teacher_id, roles, region, stage, grade, subjects, classes, textbooks, channels, permissions, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(teacher_id) DO UPDATE SET
               roles = excluded.roles, region = excluded.region, stage = excluded.stage, grade = excluded.grade,
               subjects = excluded.subjects, classes = excluded.classes, textbooks = excluded.textbooks,
               channels = excluded.channels, permissions = excluded.permissions, updated_at = excluded.updated_at""",
        (
            teacher_id,
            json.dumps(profile.get("roles") or DEFAULT_PROFILE["roles"], ensure_ascii=False),
            str(profile.get("region") or "national"),
            str(profile.get("stage") or "六三学制"),
            str(profile.get("grade") or ""),
            json.dumps(profile.get("subjects") or [], ensure_ascii=False),
            json.dumps(profile.get("classes") or [], ensure_ascii=False),
            json.dumps(profile.get("textbooks") or {}, ensure_ascii=False),
            json.dumps(profile.get("channels") or {}, ensure_ascii=False),
            json.dumps(profile.get("permissions") or [], ensure_ascii=False),
            stamp,
        ),
    )
    return get_profile(db, teacher_id)


def seed_profiles(db: Database, school_id: str) -> None:
    teachers = {str(row["account"]): str(row["id"]) for row in db.query("SELECT id, account FROM teachers WHERE school_id = ?", (school_id,))}
    shanghai_all = {
        "roles": ["subject_teacher", "class_teacher", "grade_leader"],
        "region": "shanghai",
        "stage": "五四学制（上海）",
        "grade": "五年级",
        "subjects": ["语文", "数学", "英语", "道德与法治", "科学", "音乐", "美术", "体育", "信息科技"],
        "classes": ["七年级（2）班", "五年级（1）班"],
        "textbooks": {"语文": "统编版", "数学": "沪教版", "英语": "牛津上海版", "道德与法治": "统编版", "科学": "沪科版"},
        "channels": {"homework": "wecom_parent_app", "notice": "wecom_parent_app"},
        "permissions": ["lesson", "homework", "analysis", "class_edu", "meeting", "library"],
    }
    subject_math = {
        "roles": ["subject_teacher"],
        "region": "shanghai",
        "stage": "五四学制（上海）",
        "grade": "五年级",
        "subjects": ["数学"],
        "classes": ["五年级（1）班"],
        "textbooks": {"数学": "沪教版"},
        "channels": {"homework": "manual"},
        "permissions": ["lesson", "homework", "analysis"],
    }
    if "teacher01" in teachers:
        save_profile(db, teachers["teacher01"], shanghai_all)
    if "teacher02" in teachers:
        save_profile(db, teachers["teacher02"], subject_math)
