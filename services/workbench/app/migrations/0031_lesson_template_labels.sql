-- 模板结构标签：保存识别到的标签，供教师确认映射。
ALTER TABLE lesson_templates ADD COLUMN labels TEXT NOT NULL DEFAULT '[]';
