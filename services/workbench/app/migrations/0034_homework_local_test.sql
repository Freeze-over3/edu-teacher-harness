ALTER TABLE homework_sets ADD COLUMN test_owner TEXT NOT NULL DEFAULT '';
CREATE INDEX idx_homework_local_tests ON homework_sets(test_owner, created_at) WHERE test_owner<>'';
