-- DeepTutor 入库 outbox + 图片视觉处理审批
--
-- 知识库处理交给 DeepTutor 后，中心的角色是：审核通过后把文本/文档推给它，
-- 并记录 deep_ref 与 engine_status；推送失败可重试。
-- 敏感图片（教材/班级/受控）先落一条 vision job，教师批准后才做视觉识别。

CREATE TABLE IF NOT EXISTS kb_engine_jobs (
    id           TEXT PRIMARY KEY,
    document_id  TEXT NOT NULL,
    op           TEXT NOT NULL DEFAULT 'upsert',
    status       TEXT NOT NULL DEFAULT 'pending',
    attempts     INTEGER NOT NULL DEFAULT 0,
    last_error   TEXT NOT NULL DEFAULT '',
    created_at   TEXT NOT NULL,
    updated_at   TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_kb_engine_jobs_status ON kb_engine_jobs (status, created_at);

ALTER TABLE kb_documents ADD COLUMN deep_ref TEXT NOT NULL DEFAULT '';
ALTER TABLE kb_documents ADD COLUMN engine_status TEXT NOT NULL DEFAULT '';

CREATE TABLE IF NOT EXISTS kb_vision_jobs (
    id           TEXT PRIMARY KEY,
    title        TEXT NOT NULL,
    filename     TEXT NOT NULL,
    stored_path  TEXT NOT NULL,
    zone         TEXT NOT NULL,
    license      TEXT NOT NULL DEFAULT 'open',
    status       TEXT NOT NULL DEFAULT 'pending',
    requested_by TEXT NOT NULL DEFAULT '',
    decided_by   TEXT NOT NULL DEFAULT '',
    decided_at   TEXT NOT NULL DEFAULT '',
    document_id  TEXT NOT NULL DEFAULT '',
    error        TEXT NOT NULL DEFAULT '',
    created_at   TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_kb_vision_jobs_status ON kb_vision_jobs (status, created_at);
