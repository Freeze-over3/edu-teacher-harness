-- 模型发起、教师一键批准的临时授权申请。
-- 申请只登记意图；批准后才写入 kb_grants（带过期时间），批准前申请者看不到任何内容。

CREATE TABLE IF NOT EXISTS kb_access_requests (
    id           TEXT PRIMARY KEY,
    teacher_id   TEXT NOT NULL,
    school_id    TEXT NOT NULL,
    zone         TEXT NOT NULL DEFAULT '',
    document_ids TEXT NOT NULL,
    reason       TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'pending',
    ttl_hours    INTEGER NOT NULL DEFAULT 8,
    created_at   TEXT NOT NULL,
    decided_at   TEXT,
    decided_by   TEXT,
    decision_note TEXT,
    expires_at   TEXT
);

CREATE INDEX IF NOT EXISTS idx_kb_access_requests_teacher ON kb_access_requests (teacher_id, status, created_at);
