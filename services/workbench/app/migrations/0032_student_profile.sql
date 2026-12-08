-- 学生档案扩展：只保存教师维护的班级育人档案字段，不引入成绩、排名或标签。
ALTER TABLE class_edu_students ADD COLUMN profile TEXT NOT NULL DEFAULT '{}';
