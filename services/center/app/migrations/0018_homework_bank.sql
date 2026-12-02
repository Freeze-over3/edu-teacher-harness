CREATE TABLE IF NOT EXISTS homework_shared_questions (
    school_id TEXT NOT NULL, teacher_id TEXT NOT NULL, subject TEXT NOT NULL, grade TEXT NOT NULL,
    stem TEXT NOT NULL, answer TEXT NOT NULL, question TEXT NOT NULL,
    PRIMARY KEY (school_id, teacher_id, subject, grade, stem, answer)
);
