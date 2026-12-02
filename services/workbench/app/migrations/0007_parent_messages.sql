-- 家校外发接口占位：只记录教师确认后的消息，不接具体平台。

CREATE TABLE IF NOT EXISTS parent_messages (
    id           TEXT PRIMARY KEY,
    student_id   TEXT NOT NULL,
    title        TEXT NOT NULL DEFAULT '',
    body         TEXT NOT NULL,
    channel      TEXT NOT NULL DEFAULT 'manual',
    status       TEXT NOT NULL DEFAULT 'recorded',
    external_ref TEXT NOT NULL DEFAULT '',
    note         TEXT NOT NULL DEFAULT '',
    created_at   TEXT NOT NULL,
    sent_at      TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_parent_messages_student ON parent_messages (student_id, created_at);
