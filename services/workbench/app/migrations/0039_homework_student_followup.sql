CREATE TABLE homework_student_followup (
    set_id TEXT NOT NULL REFERENCES homework_sets(id),
    student_id TEXT NOT NULL,
    due_at TEXT NOT NULL DEFAULT '',
    reminded_at TEXT NOT NULL DEFAULT '',
    returned_at TEXT NOT NULL DEFAULT '',
    return_reason TEXT NOT NULL DEFAULT '',
    PRIMARY KEY(set_id,student_id)
);
CREATE TABLE homework_returned_submissions (
    id TEXT PRIMARY KEY,
    set_id TEXT NOT NULL REFERENCES homework_sets(id),
    student_id TEXT NOT NULL,
    returned_at TEXT NOT NULL,
    reason TEXT NOT NULL,
    submission TEXT NOT NULL,
    grade_events TEXT NOT NULL,
    receipt_ids TEXT NOT NULL
);
