-- 学情分析按学生个人：成绩 / 行为 / 量表 / 快照增加 student_id；个人目标单独表。
ALTER TABLE analysis_exams ADD COLUMN student_id TEXT NOT NULL DEFAULT '';
ALTER TABLE analysis_behaviors ADD COLUMN student_id TEXT NOT NULL DEFAULT '';
ALTER TABLE analysis_surveys ADD COLUMN student_id TEXT NOT NULL DEFAULT '';
ALTER TABLE analysis_snapshots ADD COLUMN student_id TEXT NOT NULL DEFAULT '';

CREATE INDEX IF NOT EXISTS idx_analysis_exam_student ON analysis_exams (student_id, exam_on);
CREATE INDEX IF NOT EXISTS idx_analysis_behavior_student ON analysis_behaviors (student_id, day);
CREATE INDEX IF NOT EXISTS idx_analysis_survey_student ON analysis_surveys (student_id, taken_at);
CREATE INDEX IF NOT EXISTS idx_analysis_snapshot_student ON analysis_snapshots (student_id, computed_at);

CREATE TABLE IF NOT EXISTS analysis_student_targets (
    student_id  TEXT PRIMARY KEY,
    target_score REAL NOT NULL DEFAULT 85,
    updated_at  TEXT NOT NULL
);
