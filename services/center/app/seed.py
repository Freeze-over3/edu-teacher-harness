"""开发期种子数据：只在 ``EDU_SEED_ON_START=1`` 时写入。

生产部署不打开这个开关；它存在的目的是让本地开发与验收脚本不用手工建号。
"""

from __future__ import annotations

import logging

from app.api.deps import Principal
from app.core.config import Settings
from app.core.db import Database
from app.domain.auth import service as auth_service
from app.domain import teacher_assignments, teacher_profiles
from app.domain.knowledge import service as knowledge_service
from app.domain.knowledge.embedding import Embedder

logger = logging.getLogger(__name__)

DEMO_PASSWORD = "123456"
DEMO_TEACHERS = (("teacher01", "张老师"), ("teacher02", "李老师"))
DEMO_DOCS = (
    (
        "public",
        "义务教育数学课程标准（2022 年版）· 数与代数",
        "数与代数是义务教育阶段数学课程内容的主干之一。第一学段侧重数的认识与运算，"
        "第二学段加入小数与分数，第三学段强调代数式、方程与函数。\n\n"
        "教学建议：从真实情境出发，让学生经历从数量关系到符号表达的抽象过程；"
        "运算教学要处理好算理与算法、估算与精算的关系。",
    ),
    (
        "public",
        "勾股定理教学设计要点",
        "勾股定理：直角三角形两条直角边的平方和等于斜边的平方。\n\n"
        "导入建议：从拼图与面积验证入手，先让学生动手拼出以三边为边长的正方形，"
        "再引导发现面积关系，最后给出符号表达与证明。\n\n"
        "常见错误：把斜边与直角边混淆；在非直角三角形中直接套用。",
    ),
    (
        "school",
        "本校数学组备课规范（2026 春）",
        "一、课程包结构\n"
        "每节课的课程包包含：学习目标、重难点、教学准备、教学环节、板书设计、作业设计、课后反思。\n\n"
        "二、时长要求\n"
        "教学环节的时长合计应与课时时长相差不超过 5 分钟；导入不超过 8 分钟。\n\n"
        "三、资料引用\n"
        "引用的课标条目要写明出处；校本资料以教研组共享库为准，不引用个人未公开的草稿。",
    ),
)


def seed_demo(db: Database, settings: Settings, embedder: Embedder) -> None:
    school_id = str(db.scalar("SELECT id FROM schools LIMIT 1") or "")
    if not school_id:
        return
    existing = {str(row["account"]) for row in db.query("SELECT account FROM teachers WHERE school_id = ?", (school_id,))}
    for account, name in DEMO_TEACHERS:
        if account in existing:
            # 开发/演示种子：每次启动保证测试账号口令为 DEMO_PASSWORD 并解除登录锁定。
            auth_service.ensure_demo_password(db, school_id=school_id, account=account, password=DEMO_PASSWORD)
            continue
        auth_service.create_teacher(
            db,
            school_id=school_id,
            account=account,
            name=name,
            password=DEMO_PASSWORD,
            role="teacher",
            allow_weak_password=True,
        )
    teacher_profiles.seed_profiles(db, school_id)
    teacher_assignments.seed(db, school_id)
    if db.scalar("SELECT COUNT(*) FROM kb_documents") == 0:
        admin = db.query_one(
            "SELECT t.* FROM teachers t WHERE t.school_id = ? AND t.role = 'school_admin' LIMIT 1", (school_id,)
        )
        school = db.query_one("SELECT * FROM schools WHERE id = ?", (school_id,))
        if admin is None or school is None:
            return
        principal = Principal(session_id="seed", teacher=dict(admin), school=dict(school))
        for corpus, title, body in DEMO_DOCS:
            knowledge_service.create_document(
                db,
                embedder,
                principal,
                corpus=corpus,
                title=title,
                body=body,
                source="种子数据",
            )
        logger.info("已写入演示知识库：%d 份资料", len(DEMO_DOCS))
