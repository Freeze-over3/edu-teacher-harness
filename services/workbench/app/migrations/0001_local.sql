-- 本机数据：身份缓存、审计、确认中心、事件、个人知识库、课程包与成品文件。
-- 只用本机 SQLite；一份库对应一位教师的一台电脑（ADR-0013 D12）。

CREATE TABLE IF NOT EXISTS local_meta (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- 本机审计：登录、生成、确认、写入、删除。待上报的条目另存 outbox，
-- 中心不可达时先落本地，下次连上再补报（不丢、不阻塞）。
CREATE TABLE IF NOT EXISTS audit_log (
    id         TEXT PRIMARY KEY,
    action     TEXT NOT NULL,
    subject    TEXT NOT NULL DEFAULT '',
    detail     TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_local_audit_created ON audit_log (created_at);

CREATE TABLE IF NOT EXISTS audit_outbox (
    id         TEXT PRIMARY KEY,
    payload    TEXT NOT NULL,
    created_at TEXT NOT NULL,
    sent_at    TEXT
);

CREATE INDEX IF NOT EXISTS idx_audit_outbox_pending ON audit_outbox (sent_at, created_at);

-- 确认中心：风险分档。high 必须逐条 + 二次确认，low 可批量并在窗口内撤销。
CREATE TABLE IF NOT EXISTS confirmations (
    id         TEXT PRIMARY KEY,
    kind       TEXT NOT NULL,
    title      TEXT NOT NULL,
    summary    TEXT NOT NULL DEFAULT '',
    risk       TEXT NOT NULL DEFAULT 'medium',
    payload    TEXT NOT NULL DEFAULT '{}',
    status     TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL,
    decided_at TEXT,
    decided_by TEXT NOT NULL DEFAULT '',
    undo_until TEXT,
    note       TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_confirmations_status ON confirmations (status, created_at);

-- 事件缓存：中心队列 + 本机通知，读后回执。
CREATE TABLE IF NOT EXISTS events (
    id         TEXT PRIMARY KEY,
    kind       TEXT NOT NULL,
    title      TEXT NOT NULL,
    body       TEXT NOT NULL DEFAULT '',
    payload    TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    source     TEXT NOT NULL DEFAULT 'center',
    read_at    TEXT,
    synced     INTEGER NOT NULL DEFAULT 0
);

-- 个人知识库：留在本机，关键词检索（FTS5 trigram），不出本机。
CREATE TABLE IF NOT EXISTS knowledge_docs (
    id         TEXT PRIMARY KEY,
    title      TEXT NOT NULL,
    body       TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    deleted_at TEXT
);

CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts USING fts5(
    doc_id UNINDEXED,
    title,
    body,
    tokenize = 'trigram'
);

-- 课程包：版本固化 + 确认留痕。状态只有 draft / confirmed（DSH 会话才是过程真相）。
CREATE TABLE IF NOT EXISTS lesson_plans (
    id              TEXT PRIMARY KEY,
    title           TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'draft',
    current_version INTEGER NOT NULL DEFAULT 1,
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL,
    confirmed_at    TEXT,
    checks          TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS lesson_plan_versions (
    id         TEXT PRIMARY KEY,
    plan_id    TEXT NOT NULL REFERENCES lesson_plans (id),
    version    INTEGER NOT NULL,
    document   TEXT NOT NULL,
    note       TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    UNIQUE (plan_id, version)
);

-- 成品文件：登记教师工作区里的 .docx/.pptx，复制一份到本机文件目录，
-- 行里同时留原始路径，便于教师找到源文件。
CREATE TABLE IF NOT EXISTS lesson_files (
    id          TEXT PRIMARY KEY,
    plan_id     TEXT NOT NULL REFERENCES lesson_plans (id),
    filename    TEXT NOT NULL,
    media_type  TEXT NOT NULL,
    sha256      TEXT NOT NULL,
    size        INTEGER NOT NULL,
    source_path TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_lesson_files_plan ON lesson_files (plan_id, created_at);
