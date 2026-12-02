CREATE TABLE IF NOT EXISTS homework_grade_jobs (
    set_id TEXT PRIMARY KEY REFERENCES homework_sets(id),
    id TEXT NOT NULL, status TEXT NOT NULL, total INTEGER NOT NULL,
    done INTEGER NOT NULL DEFAULT 0, written INTEGER NOT NULL DEFAULT 0,
    error TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS homework_uploads (
    id TEXT PRIMARY KEY, owner TEXT NOT NULL, name TEXT NOT NULL,
    size INTEGER NOT NULL, digest TEXT NOT NULL, expires INTEGER NOT NULL,
    UNIQUE(owner, name, digest, size)
);
CREATE TABLE IF NOT EXISTS homework_upload_chunks (
    upload_id TEXT NOT NULL REFERENCES homework_uploads(id) ON DELETE CASCADE,
    part INTEGER NOT NULL, content BLOB NOT NULL, PRIMARY KEY(upload_id, part)
);
CREATE TABLE IF NOT EXISTS homework_grade_events (
    id INTEGER PRIMARY KEY, submission_id TEXT NOT NULL REFERENCES homework_submissions(id),
    recorded_at TEXT NOT NULL, status TEXT NOT NULL, grade TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_homework_grade_events_submission ON homework_grade_events(submission_id,id);
CREATE TRIGGER IF NOT EXISTS homework_grade_events_update
AFTER UPDATE OF grade, grade_status ON homework_submissions
WHEN NEW.grade_status IN ('graded','confirmed') AND (OLD.grade != NEW.grade OR OLD.grade_status != NEW.grade_status)
BEGIN
    INSERT INTO homework_grade_events(submission_id,recorded_at,status,grade)
    VALUES(NEW.id,strftime('%Y-%m-%dT%H:%M:%fZ','now'),NEW.grade_status,NEW.grade);
END;
