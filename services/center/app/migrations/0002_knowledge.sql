-- 知识库：公共库与校本库。
--
-- 两份语料（corpus）：
--   public  公共资源（教材、课标、公开素材），全校可检索；
--   school  校本资料（教研组共享），全校可检索。
-- 教师私有资料不在这里——它留在教师本机，用关键词检索（ADR-0013 D3）。
--
-- 检索 = 向量余弦 + 关键词 FTS5(trigram) 融合：
--   kb_chunks.embedding 存 float32 小端字节串（512 维 = 2048 字节），
--   规模在几千到几万块时直接全量打分足够快，不需要独立向量库。

CREATE TABLE IF NOT EXISTS kb_documents (
    id          TEXT PRIMARY KEY,
    corpus      TEXT NOT NULL CHECK (corpus IN ('public', 'school')),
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

CREATE INDEX IF NOT EXISTS idx_kb_documents_corpus ON kb_documents (corpus, updated_at);

CREATE TABLE IF NOT EXISTS kb_chunks (
    id           TEXT PRIMARY KEY,
    document_id  TEXT NOT NULL REFERENCES kb_documents (id),
    ordinal      INTEGER NOT NULL,
    heading      TEXT NOT NULL DEFAULT '',
    text         TEXT NOT NULL,
    embedding    BLOB,
    dim          INTEGER NOT NULL DEFAULT 0,
    embedder     TEXT NOT NULL DEFAULT '',
    created_at   TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_kb_chunks_document ON kb_chunks (document_id, ordinal);

CREATE VIRTUAL TABLE IF NOT EXISTS kb_chunks_fts USING fts5(
    chunk_id UNINDEXED,
    document_id UNINDEXED,
    heading,
    text,
    tokenize = 'trigram'
);
