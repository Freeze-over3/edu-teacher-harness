-- 个人库：中心只负责临时解析/索引，原始文件由教师端保存。
CREATE TABLE IF NOT EXISTS personal_documents (
    id          TEXT PRIMARY KEY,
    school_id   TEXT NOT NULL,
    teacher_id  TEXT NOT NULL,
    filename    TEXT NOT NULL,
    mime        TEXT NOT NULL DEFAULT '',
    size        INTEGER NOT NULL DEFAULT 0,
    file_hash   TEXT NOT NULL,
    title       TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'active',
    chunk_count INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL,
    deleted_at  TEXT
);

CREATE INDEX IF NOT EXISTS idx_personal_docs_teacher
    ON personal_documents (school_id, teacher_id, status);

CREATE UNIQUE INDEX IF NOT EXISTS idx_personal_docs_hash
    ON personal_documents (teacher_id, file_hash)
    WHERE deleted_at IS NULL;

CREATE TABLE IF NOT EXISTS personal_chunks (
    id         TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    teacher_id TEXT NOT NULL,
    ordinal    INTEGER NOT NULL,
    heading    TEXT NOT NULL DEFAULT '',
    text       TEXT NOT NULL,
    page       INTEGER NOT NULL DEFAULT 0,
    slide      INTEGER NOT NULL DEFAULT 0,
    sheet      TEXT NOT NULL DEFAULT '',
    bbox       TEXT NOT NULL DEFAULT '',
    embedding  BLOB NOT NULL,
    dim        INTEGER NOT NULL,
    embedder   TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_personal_chunks_doc
    ON personal_chunks (document_id, ordinal);
