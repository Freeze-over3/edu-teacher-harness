ALTER TABLE homework_sets ADD COLUMN document_kind TEXT NOT NULL DEFAULT 'homework'
    CHECK (document_kind IN ('homework','exam'));
ALTER TABLE homework_sets ADD COLUMN source_exam_id TEXT;
CREATE UNIQUE INDEX uq_homework_source_exam ON homework_sets(source_exam_id) WHERE source_exam_id IS NOT NULL;
