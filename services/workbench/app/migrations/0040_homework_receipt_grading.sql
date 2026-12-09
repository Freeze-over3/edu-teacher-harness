CREATE TABLE IF NOT EXISTS homework_receipt_grades (
    receipt_id TEXT PRIMARY KEY REFERENCES homework_receipts(id) ON DELETE CASCADE,
    snapshot TEXT NOT NULL,
    claim TEXT NOT NULL,
    claimed_at INTEGER NOT NULL,
    grade TEXT
);
