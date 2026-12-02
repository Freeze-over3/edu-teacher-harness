ALTER TABLE homework_sets ADD COLUMN due_at TEXT NOT NULL DEFAULT '';
ALTER TABLE homework_sets ADD COLUMN allow_late INTEGER NOT NULL DEFAULT 1;
ALTER TABLE homework_sets ADD COLUMN assigned_at TEXT NOT NULL DEFAULT '';
ALTER TABLE homework_submissions ADD COLUMN is_late INTEGER NOT NULL DEFAULT 0;
ALTER TABLE homework_submissions ADD COLUMN grade_published_at TEXT NOT NULL DEFAULT '';
ALTER TABLE homework_deliveries ADD COLUMN dispatch_key TEXT;
ALTER TABLE homework_deliveries ADD COLUMN receipt TEXT NOT NULL DEFAULT '{}';
CREATE UNIQUE INDEX idx_homework_dispatch_key ON homework_deliveries(dispatch_key);
CREATE TABLE homework_assigned_students (
    set_id TEXT NOT NULL, student_id TEXT NOT NULL, name TEXT NOT NULL,
    PRIMARY KEY(set_id, student_id)
);
CREATE TABLE homework_student_tickets (
    token_hash TEXT PRIMARY KEY, set_id TEXT NOT NULL, student_id TEXT NOT NULL,
    expires_at TEXT NOT NULL, UNIQUE(set_id, student_id)
);

