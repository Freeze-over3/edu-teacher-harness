ALTER TABLE homework_receipts ADD COLUMN batch_id TEXT NOT NULL DEFAULT '';
UPDATE homework_receipts SET batch_id=CASE WHEN bound_student!='' THEN 'legacy:'||bound_student ELSE id END;

CREATE TABLE homework_attempt_claims (
    set_id TEXT NOT NULL REFERENCES homework_sets(id),
    student_id TEXT NOT NULL,
    batch_id TEXT NOT NULL,
    PRIMARY KEY(set_id,student_id)
);
INSERT OR IGNORE INTO homework_attempt_claims(set_id,student_id,batch_id)
SELECT set_id,bound_student,batch_id FROM homework_receipts
WHERE bound_student!='' AND status NOT IN ('discarded','split');
