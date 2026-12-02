"""为五年级（1）班陈子涵写入一套模拟学情数据，用于验证六维分析链路。

只写本机测试库；写入前备份。数据分两类：
- 自动类：作业批改会产生的 attempts（这里直接模拟系统落库）
- 手工类：教师录入的成绩、行为、量表、目标、前置关系、历史快照
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import uuid
from datetime import datetime, timedelta
from pathlib import Path

DB = Path(r"E:\MSfuture\edu-harness\dist\teacher\data\local\edu.db")
BACKUP = DB.with_name("edu.db.before-sixdim-simulation")
CLASS_NAME = "五年级（1）班"
STUDENT_NO = "2025001"

if not BACKUP.exists():
    shutil.copy2(DB, BACKUP)

db = sqlite3.connect(DB)
db.row_factory = sqlite3.Row
klass = db.execute("SELECT id, name FROM org_classes WHERE name = ? AND deleted_at IS NULL", (CLASS_NAME,)).fetchone()
student = db.execute(
    "SELECT id, name FROM class_edu_students WHERE class_id = ? AND student_no = ? AND deleted_at IS NULL",
    (klass["id"], STUDENT_NO),
).fetchone()
if klass is None or student is None:
    raise SystemExit("找不到五年级（1）班或陈子涵")

# 清理本班旧的模拟分析数据，保留其他业务数据
for table in ("analysis_attempts", "analysis_exams", "analysis_behaviors", "analysis_surveys", "analysis_snapshots", "analysis_kp_graph"):
    db.execute(f"DELETE FROM {table}")
db.execute("DELETE FROM analysis_targets WHERE class_id = ?", (klass["id"],))

now = datetime.now()
stamp = now.isoformat(timespec="seconds")

# 1) 知识图谱：前置关系
for kp, prereq in (("小数除法", "整数除法"), ("小数除法", "分数加减"), ("长方体体积", "小数除法"), ("用字母表示数", "运算律")):
    db.execute("INSERT OR IGNORE INTO analysis_kp_graph (kp_id, prereq_kp_id) VALUES (?, ?)", (kp, prereq))

# 2) 自动类：作答明细（模拟作业批改确认后写入）
kps = ["小数除法", "整数除法", "分数加减", "长方体体积", "用字母表示数", "运算律"]
attempts = []
for index in range(30):
    days_ago = 2 if index < 6 else (8 + (index % 45))
    answered = now - timedelta(days=days_ago, hours=index % 5)
    kp = kps[index % len(kps)]
    correct = 1 if (index * 7) % 10 < (7 if index < 6 else 6) else 0
    attempts.append(
        (
            uuid.uuid4().hex,
            student["id"],
            klass["id"],
            "sim-homework",
            index + 1,
            "",
            json.dumps([kp], ensure_ascii=False),
            (index % 6) + 1,
            index % 5,
            "新情境" if index % 4 == 0 else "常规",
            correct,
            float(correct),
            (index % 3) + 1,
            120 + index * 3,
            1,
            "homework",
            answered.isoformat(timespec="seconds"),
            stamp,
        )
    )
db.executemany(
    """INSERT INTO analysis_attempts
       (id, student_id, class_id, set_id, question_no, question_id, kp_ids, bloom_level, solo_level,
        scenario_type, correct, score, difficulty, time_spent_sec, is_valid, source, answered_at, created_at)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
    attempts,
)

# 3) 手工类：6 次成绩
exam_rows = []
for index, (days, score) in enumerate([(120, 62), (100, 64), (80, 63), (60, 68), (30, 71), (10, 74)], start=1):
    exam_rows.append(
        (uuid.uuid4().hex, klass["id"], (now - timedelta(days=days)).date().isoformat(), score, 100, "数学", "模拟单元测验", stamp)
    )
db.executemany(
    "INSERT INTO analysis_exams (id, class_id, exam_on, score, full_score, subject, note, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
    exam_rows,
)

# 4) 手工类：学习行为
for day in range(1, 13):
    db.execute(
        """INSERT INTO analysis_behaviors
           (id, class_id, day, effective_minutes, planned_minutes, corrections_done, corrections_total,
            second_correct_rate, tasks_done, tasks_planned, reviews, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            uuid.uuid4().hex,
            klass["id"],
            (now - timedelta(days=day)).date().isoformat(),
            70 + day % 4 * 5,
            90,
            7,
            8,
            0.75,
            4,
            5,
            6,
            stamp,
        ),
    )

# 5) 手工类：四类量表，α>=0.7
for scale, scores in (
    ("efficacy", [4, 4, 3, 5, 4]),
    ("attribution", [3, 4, 4, 3, 4]),
    ("mindset", [4, 3, 4, 4, 5]),
    ("anxiety", [2, 3, 2, 3, 2]),
):
    db.execute(
        "INSERT INTO analysis_surveys (id, class_id, scale, item_scores, alpha, taken_at, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (uuid.uuid4().hex, klass["id"], scale, json.dumps(scores), 0.82, stamp, stamp),
    )

# 6) 手工类：目标分
db.execute(
    "INSERT INTO analysis_targets (class_id, target_score, updated_at) VALUES (?, ?, ?)",
    (klass["id"], 85, stamp),
)

# 7) 手工类：历史六维快照（模拟前 4 期报告已生成）
for offset, values in enumerate(
    [
        (66, 62, 60, 68, 70, 58),
        (68, 64, 62, 69, 71, 60),
        (70, 66, 64, 70, 72, 62),
        (72, 68, 66, 71, 73, 64),
    ],
    start=1,
):
    db.execute(
        """INSERT INTO analysis_snapshots
           (id, class_id, period, d1, d2, d3, d4, d5, d6, conf, detail, computed_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            uuid.uuid4().hex,
            klass["id"],
            f"2026-{6 + offset:02d}",
            *values,
            0.8,
            "{}",
            (now - timedelta(days=100 - offset * 20)).isoformat(timespec="seconds"),
        ),
    )

db.commit()
print("class", klass["name"], klass["id"])
print("student", student["name"], student["id"])
print("attempts", len(attempts), "exams", len(exam_rows), "behaviors", 12, "surveys", 4, "snapshots", 4)
db.close()
