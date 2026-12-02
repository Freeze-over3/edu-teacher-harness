-- 知识库四库模型（DeepTutor 式）：通用库 public、校本库 school、受控库 controlled。
-- 教师自有库 private 在教师本机，不在这里。
--
-- 原表有 CHECK (corpus IN ('public','school'))，SQLite 不能改约束，因此重建表；
-- 数据、分块与外键都保留（重命名时 SQLite 会同步 kb_chunks 的引用）。
-- 受控库默认不返回给教师，需管理员按人授权（kb_grants，可带过期时间）。

PRAGMA foreign_keys = OFF;

CREATE TABLE kb_documents_v2 (
    id          TEXT PRIMARY KEY,
    corpus      TEXT NOT NULL CHECK (corpus IN ('public', 'school', 'controlled')),
    title       TEXT NOT NULL,
    source      TEXT NOT NULL DEFAULT '',
    permission  TEXT NOT NULL DEFAULT 'school',
    body        TEXT NOT NULL,
    checksum    TEXT NOT NULL,
    indexed_at  TEXT,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL,
    deleted_at  TEXT
);

INSERT INTO kb_documents_v2
    (id, corpus, title, source, permission, body, checksum, indexed_at, created_at, updated_at, deleted_at)
SELECT id, corpus, title, source, permission, body, checksum, indexed_at, created_at, updated_at, deleted_at
  FROM kb_documents;

DROP TABLE kb_documents;
ALTER TABLE kb_documents_v2 RENAME TO kb_documents;
CREATE INDEX IF NOT EXISTS idx_kb_documents_corpus ON kb_documents (corpus, updated_at);

CREATE TABLE IF NOT EXISTS kb_grants (
    id          TEXT PRIMARY KEY,
    document_id TEXT NOT NULL REFERENCES kb_documents (id),
    teacher_id  TEXT NOT NULL REFERENCES teachers (id),
    granted_by  TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    expires_at  TEXT
);

CREATE INDEX IF NOT EXISTS idx_kb_grants_teacher ON kb_grants (teacher_id, document_id);

PRAGMA foreign_keys = ON;
