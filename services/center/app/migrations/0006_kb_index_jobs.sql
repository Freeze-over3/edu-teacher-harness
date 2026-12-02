-- DeepTutor 索引同步：受控的写时推送（见 docs/deeptutor-integration.md）。
--
-- kb_documents 仍是权威目录；kb_index_jobs 是出站队列：每个文档一行待办，
-- worker 把正文写到 DeepTutor 的 KB 目录并触发重建，成功后回写 indexed_checksum。
-- 只有 indexed_checksum 与当前 checksum 一致、且 external_ref 非空的文档才算"已索引"。

ALTER TABLE kb_documents ADD COLUMN indexed_checksum TEXT NOT NULL DEFAULT '';
ALTER TABLE kb_documents ADD COLUMN external_ref TEXT NOT NULL DEFAULT '';

CREATE TABLE IF NOT EXISTS kb_index_jobs (
    id              TEXT PRIMARY KEY,
    document_id     TEXT NOT NULL REFERENCES kb_documents (id),
    op              TEXT NOT NULL CHECK (op IN ('upsert', 'delete')),
    checksum        TEXT NOT NULL DEFAULT '',
    attempts        INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TEXT NOT NULL,
    last_error      TEXT NOT NULL DEFAULT '',
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_kb_index_jobs_due ON kb_index_jobs (next_attempt_at);
CREATE UNIQUE INDEX IF NOT EXISTS idx_kb_index_jobs_document ON kb_index_jobs (document_id);
