"""给演示库补一份可算的情意量表数据（学生自陈 4 构念 × 4 题）。

为什么需要它：D5 情意态度只接受「学生自陈（最近一轮、多题、α ≥ 0.7）」的标准化量表，
演示库原本只有教师观察与手动导入，D5 恒为 None，学情雷达只剩 D1–D4，图形会塌向圆心。
本脚本为每个班级每位学生写入四个构念各 4 题的自陈作答，使 α 与 D5 都能算出来。

用法（幂等，重复执行会先清掉本脚本写过的学生自陈数据再写）：
    python scripts/seed_demo_surveys.py --db "…/app/data/local/edu.db"
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import uuid
from datetime import datetime, timedelta
from pathlib import Path

REVERSE = {
    "efficacy": [False, False, True, False],
    "attribution": [False, False, True, False],
    "mindset": [False, False, True, False],
    "anxiety": [False, False, False, True],
}
SCALES = ["efficacy", "attribution", "mindset", "anxiety"]


def seed(db_path: Path) -> tuple[int, int]:
    db = sqlite3.connect(str(db_path))
    db.row_factory = sqlite3.Row
    stamp = datetime.now().replace(microsecond=0).isoformat()
    now = datetime.now()
    classes = [r["class_id"] for r in db.execute("select distinct class_id from class_edu_students order by class_id")]
    written = 0
    for class_id in classes:
        row = db.execute(
            "select id from analysis_survey_rounds where class_id = ? order by created_at desc, id desc limit 1",
            (class_id,),
        ).fetchone()
        if row:
            round_id = row["id"]
        else:
            round_id = "sr-" + uuid.uuid4().hex[:12]
            db.execute(
                "insert into analysis_survey_rounds (id, class_id, name, term, token, created_at) values (?,?,?,?,?,?)",
                (round_id, class_id, "期末学情问卷", "2026-12", "survey." + uuid.uuid4().hex[:20], stamp),
            )
        db.execute(
            "delete from analysis_surveys where class_id = ? and survey_round = ? and source = 'student'",
            (class_id, round_id),
        )
        students = [r["id"] for r in db.execute("select id from class_edu_students where class_id = ? order by name", (class_id,))]
        for index, student_id in enumerate(students):
            # 2/3/4/5 轮流，跨学生有差异 → Cronbach α 可算、D5 有分布
            base_score = 2 + ((index * 3) % 4)
            for scale_index, scale in enumerate(SCALES):
                items = []
                for item_index in range(4):
                    jitter = [0, 1, -1, 0][(item_index + index + scale_index) % 4]
                    intended = max(1, min(5, base_score + jitter))
                    items.append(6 - intended if REVERSE[scale][item_index] else intended)
                taken = (now - timedelta(days=3)).isoformat(timespec="seconds")
                db.execute(
                    "insert into analysis_surveys (id, class_id, scale, item_scores, alpha, taken_at, created_at, student_id, survey_round, source)"
                    " values (?,?,?,?,?,?,?,?,?,?)",
                    (f"sv-{student_id}-{scale}", class_id, scale, json.dumps(items), None, taken, stamp, student_id, round_id, "student"),
                )
                written += 1
    db.commit()
    db.close()
    return len(classes), written


def main() -> None:
    parser = argparse.ArgumentParser(description="给演示库补学生自陈情意量表数据")
    parser.add_argument("--db", required=True, help="edu.db 路径")
    args = parser.parse_args()
    classes, written = seed(Path(args.db))
    print(f"班级 {classes} 个，写入学生自陈作答 {written} 条")


if __name__ == "__main__":
    main()