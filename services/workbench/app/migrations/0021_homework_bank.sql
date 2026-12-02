CREATE TABLE IF NOT EXISTS homework_private_questions (
    school TEXT NOT NULL,
    owner TEXT NOT NULL,
    subject TEXT NOT NULL,
    grade TEXT NOT NULL,
    stem TEXT NOT NULL,
    answer TEXT NOT NULL,
    question TEXT NOT NULL,
    PRIMARY KEY (school, owner, subject, grade, stem, answer)
);
CREATE TABLE IF NOT EXISTS homework_templates (
    school TEXT NOT NULL,
    owner TEXT NOT NULL,
    title TEXT NOT NULL,
    version INTEGER NOT NULL,
    subject TEXT NOT NULL,
    questions TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (school, owner, title, version)
);
