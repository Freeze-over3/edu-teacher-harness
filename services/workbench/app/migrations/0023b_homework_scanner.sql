CREATE TABLE IF NOT EXISTS homework_scan_boxes (
    set_id TEXT PRIMARY KEY REFERENCES homework_sets(id),
    enabled INTEGER NOT NULL,
    last_error TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS homework_scan_files (
    set_id TEXT NOT NULL,
    filename TEXT NOT NULL,
    signature TEXT NOT NULL,
    first_seen TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'waiting',
    UNIQUE(set_id,filename)
);
