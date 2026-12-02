CREATE TABLE IF NOT EXISTS teacher_profiles (
    teacher_id  TEXT PRIMARY KEY,
    roles       TEXT NOT NULL DEFAULT '[]',
    region      TEXT NOT NULL DEFAULT 'national',
    stage       TEXT NOT NULL DEFAULT '六三学制',
    subjects    TEXT NOT NULL DEFAULT '[]',
    classes     TEXT NOT NULL DEFAULT '[]',
    textbooks   TEXT NOT NULL DEFAULT '{}',
    channels    TEXT NOT NULL DEFAULT '{}',
    permissions TEXT NOT NULL DEFAULT '[]',
    updated_at  TEXT NOT NULL
);
