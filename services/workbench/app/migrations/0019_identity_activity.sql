-- 教师任职缓存、班级动态事件、按学科归属字段。
CREATE TABLE IF NOT EXISTS teacher_assignment_cache (
    account      TEXT NOT NULL,
    class_name   TEXT NOT NULL,
    subject      TEXT NOT NULL DEFAULT '',
    role         TEXT NOT NULL,
    valid_from   TEXT NOT NULL DEFAULT '',
    valid_to     TEXT NOT NULL DEFAULT '',
    synced_at    TEXT NOT NULL,
    PRIMARY KEY (account, class_name, subject, role)
);

CREATE TABLE IF NOT EXISTS class_activity_events (
    id             TEXT PRIMARY KEY,
    class_id       TEXT NOT NULL,
    student_id     TEXT NOT NULL DEFAULT '',
    actor_account  TEXT NOT NULL,
    actor_role     TEXT NOT NULL,
    source_subject TEXT NOT NULL DEFAULT '',
    event_type     TEXT NOT NULL,
    source_type    TEXT NOT NULL,
    source_id      TEXT NOT NULL,
    title          TEXT NOT NULL,
    summary        TEXT NOT NULL DEFAULT '',
    priority       TEXT NOT NULL DEFAULT 'normal',
    occurred_at    TEXT NOT NULL,
    head_read_at   TEXT,
    created_at     TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_activity_class
    ON class_activity_events (class_id, occurred_at DESC);

ALTER TABLE class_edu_notes ADD COLUMN author_account TEXT NOT NULL DEFAULT '';
ALTER TABLE class_edu_notes ADD COLUMN author_subject TEXT NOT NULL DEFAULT '';
ALTER TABLE parent_messages ADD COLUMN sender_account TEXT NOT NULL DEFAULT '';
ALTER TABLE parent_messages ADD COLUMN sender_subject TEXT NOT NULL DEFAULT '';
ALTER TABLE analysis_attempts ADD COLUMN subject TEXT NOT NULL DEFAULT '';
ALTER TABLE analysis_attempts ADD COLUMN author_account TEXT NOT NULL DEFAULT '';
ALTER TABLE analysis_behaviors ADD COLUMN subject TEXT NOT NULL DEFAULT '';
ALTER TABLE analysis_behaviors ADD COLUMN author_account TEXT NOT NULL DEFAULT '';
