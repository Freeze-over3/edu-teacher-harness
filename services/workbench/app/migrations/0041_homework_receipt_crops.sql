CREATE TABLE homework_receipt_crop_pages (
    receipt_id TEXT PRIMARY KEY REFERENCES homework_receipts(id) ON DELETE CASCADE,
    answers_snapshot TEXT NOT NULL
);
CREATE TABLE homework_receipt_crops (
    receipt_id TEXT NOT NULL REFERENCES homework_receipt_crop_pages(receipt_id) ON DELETE CASCADE,
    question_no INTEGER NOT NULL,
    image BLOB NOT NULL,
    PRIMARY KEY(receipt_id, question_no)
);
