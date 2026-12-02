CREATE TABLE homework_class_tickets (
    token_hash TEXT PRIMARY KEY,
    set_id TEXT NOT NULL UNIQUE REFERENCES homework_sets(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL
);
CREATE TABLE homework_class_upload_tickets (
    token_hash TEXT PRIMARY KEY,
    class_token_hash TEXT NOT NULL REFERENCES homework_class_tickets(token_hash) ON DELETE CASCADE,
    student_id TEXT NOT NULL,
    UNIQUE(class_token_hash, student_id)
);
