CREATE TABLE IF NOT EXISTS personal_index_map (
    document_id TEXT PRIMARY KEY,
    file_hash   TEXT NOT NULL,
    local_path  TEXT NOT NULL,
    indexed_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_personal_index_hash ON personal_index_map (file_hash);
