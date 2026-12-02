CREATE TABLE homework_report_snapshots (
    school_id TEXT NOT NULL, set_id TEXT NOT NULL, teacher_id TEXT NOT NULL,
    class_name TEXT NOT NULL, subject TEXT NOT NULL, papers INTEGER NOT NULL,
    score REAL NOT NULL, maximum REAL NOT NULL, updated_at TEXT NOT NULL,
    PRIMARY KEY(school_id,set_id)
);
CREATE TABLE homework_report_leads (
    school_id TEXT NOT NULL, teacher_id TEXT NOT NULL, PRIMARY KEY(school_id,teacher_id)
);
