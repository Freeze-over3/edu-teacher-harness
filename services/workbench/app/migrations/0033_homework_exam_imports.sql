CREATE TABLE IF NOT EXISTS homework_exam_imports (
    id TEXT PRIMARY KEY,
    school TEXT NOT NULL,
    owner TEXT NOT NULL,
    name TEXT NOT NULL,
    subject TEXT NOT NULL,
    grade TEXT NOT NULL,
    digest TEXT NOT NULL,
    created_at TEXT NOT NULL,
    source BLOB NOT NULL,
    page_count INTEGER NOT NULL,
    processed_pages INTEGER NOT NULL DEFAULT 0,
    question_count INTEGER NOT NULL DEFAULT 0,
    revision INTEGER NOT NULL DEFAULT 1,
    questions TEXT NOT NULL DEFAULT '[]',
    saved_pools TEXT NOT NULL DEFAULT '[]',
    UNIQUE(school,owner,name,subject,grade,digest)
);
CREATE INDEX IF NOT EXISTS idx_homework_exam_import_recent ON homework_exam_imports(school,owner,created_at DESC);
