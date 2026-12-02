CREATE TABLE IF NOT EXISTS homework_receipts (
    id TEXT PRIMARY KEY,
    set_id TEXT NOT NULL REFERENCES homework_sets(id),
    channel TEXT NOT NULL,
    filename TEXT NOT NULL,
    page_no INTEGER NOT NULL,
    digest TEXT NOT NULL,
    identity_hint TEXT NOT NULL,
    image BLOB NOT NULL,
    received_at TEXT NOT NULL,
    student_id TEXT NOT NULL DEFAULT '',
    bound_student TEXT NOT NULL DEFAULT '',
    identity_verified INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'queued',
    text TEXT NOT NULL DEFAULT '',
    answers TEXT NOT NULL DEFAULT '[]',
    note TEXT NOT NULL DEFAULT '',
    read_key TEXT NOT NULL DEFAULT '',
    read_at TEXT NOT NULL DEFAULT '',
    submission_id TEXT NOT NULL DEFAULT '',
    UNIQUE(set_id,digest,identity_hint)
);
CREATE INDEX IF NOT EXISTS homework_receipt_queue ON homework_receipts(set_id,status,received_at);
