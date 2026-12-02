-- 作业外发记录：先留接口，不绑定具体渠道。
-- 渠道未接入时用 manual（只记录发布意图），接入后再补 external_ref 与回执。

CREATE TABLE IF NOT EXISTS homework_deliveries (
    id           TEXT PRIMARY KEY,
    set_id       TEXT NOT NULL,
    class_id     TEXT NOT NULL DEFAULT '',
    channel      TEXT NOT NULL DEFAULT 'manual',
    status       TEXT NOT NULL DEFAULT 'recorded',
    external_ref TEXT NOT NULL DEFAULT '',
    note         TEXT NOT NULL DEFAULT '',
    created_at   TEXT NOT NULL,
    published_at TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_homework_deliveries_set ON homework_deliveries (set_id, created_at);
