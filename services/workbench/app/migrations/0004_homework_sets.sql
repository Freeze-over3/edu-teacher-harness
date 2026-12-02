-- 班级作业套题：模型生成草稿 → 教师确认 → 导出。
-- 只存题目与答案，不存学生级数据。

CREATE TABLE IF NOT EXISTS homework_sets (
    id           TEXT PRIMARY KEY,
    class_id     TEXT NOT NULL DEFAULT '',
    subject      TEXT NOT NULL DEFAULT '',
    scope        TEXT NOT NULL DEFAULT '',
    difficulty   TEXT NOT NULL DEFAULT 'mixed',
    question_count INTEGER NOT NULL DEFAULT 0,
    questions    TEXT NOT NULL DEFAULT '[]',
    status       TEXT NOT NULL DEFAULT 'draft',
    created_at   TEXT NOT NULL,
    updated_at   TEXT NOT NULL,
    confirmed_at TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_homework_sets_class ON homework_sets (class_id, created_at);
