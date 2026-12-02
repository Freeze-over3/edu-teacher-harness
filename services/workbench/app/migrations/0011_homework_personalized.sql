-- 个性化作业：一套题只针对某个学生；空字符串表示全班统一作业。
ALTER TABLE homework_sets ADD COLUMN student_id TEXT NOT NULL DEFAULT '';
CREATE INDEX IF NOT EXISTS idx_homework_sets_student ON homework_sets (class_id, student_id);
