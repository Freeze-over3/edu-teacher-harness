-- 作业回收与批改：提交、批改结果、学生错题历史。
-- 学生级数据只在本机；主观题送模型前先做去标识。

CREATE TABLE IF NOT EXISTS homework_submissions (
    id           TEXT PRIMARY KEY,
    set_id       TEXT NOT NULL,
    student_id   TEXT NOT NULL,
    answers      TEXT NOT NULL DEFAULT '[]',
    grade_status TEXT NOT NULL DEFAULT 'submitted',
    total_score  REAL NOT NULL DEFAULT 0,
    max_score    REAL NOT NULL DEFAULT 0,
    grade        TEXT NOT NULL DEFAULT '[]',
    submitted_at TEXT NOT NULL,
    graded_at    TEXT NOT NULL DEFAULT '',
    confirmed_at TEXT NOT NULL DEFAULT '',
    UNIQUE (set_id, student_id)
);

CREATE TABLE IF NOT EXISTS homework_student_errors (
    id              TEXT PRIMARY KEY,
    student_id      TEXT NOT NULL,
    set_id          TEXT NOT NULL,
    question_no     INTEGER NOT NULL,
    knowledge_point TEXT NOT NULL DEFAULT '',
    error_type      TEXT NOT NULL DEFAULT '',
    detail          TEXT NOT NULL DEFAULT '',
    created_at      TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_homework_student_errors ON homework_student_errors (student_id, created_at);
