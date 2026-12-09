CREATE TABLE IF NOT EXISTS homework_question_figures (
    school TEXT NOT NULL, owner TEXT NOT NULL, id TEXT NOT NULL, png BLOB NOT NULL,
    PRIMARY KEY (school,owner,id)
);
CREATE INDEX IF NOT EXISTS idx_homework_question_figures_id ON homework_question_figures(id);
