-- 学生 ↔ 企业微信家长映射：由家校通讯录自动同步，不要求学校手工导表。
CREATE TABLE IF NOT EXISTS student_parent_map (
    id             TEXT PRIMARY KEY,
    student_id     TEXT NOT NULL DEFAULT '',
    class_id       TEXT NOT NULL DEFAULT '',
    class_name     TEXT NOT NULL DEFAULT '',
    student_name   TEXT NOT NULL DEFAULT '',
    student_userid TEXT NOT NULL DEFAULT '',
    parent_userid  TEXT NOT NULL DEFAULT '',
    relation       TEXT NOT NULL DEFAULT '',
    source         TEXT NOT NULL DEFAULT 'wecom',
    status         TEXT NOT NULL DEFAULT 'auto',
    created_at     TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_student_parent_map_unique
    ON student_parent_map (student_id, parent_userid);
CREATE INDEX IF NOT EXISTS idx_student_parent_map_parent ON student_parent_map (parent_userid);
