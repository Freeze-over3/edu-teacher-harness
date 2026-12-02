-- 学生自陈情意量表：量表轮次（教师发起）+ 数据来源标记，支撑「多题量表可算 Cronbach α」。
-- 决策背景：D5 情意态度的四个构念（自我效能/归因/成长型思维/情绪）是学生内心状态，
-- 学生自陈才是测量金标准；教师观察仅作异常兜底，不再冒充标准化量表。

-- 量表记录补充「轮次」与「来源」：source = student(学生自陈) / teacher(教师观察) / manual(手动导入)。
ALTER TABLE analysis_surveys ADD COLUMN survey_round TEXT NOT NULL DEFAULT '';
ALTER TABLE analysis_surveys ADD COLUMN source TEXT NOT NULL DEFAULT 'manual';

-- 量表轮次：教师发起一次（学期初/期末），生成学生端访问票据 token（survey. 前缀）。
CREATE TABLE IF NOT EXISTS analysis_survey_rounds (
    id          TEXT PRIMARY KEY,
    class_id    TEXT NOT NULL,
    name        TEXT NOT NULL DEFAULT '',
    term        TEXT NOT NULL DEFAULT '',
    token       TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_survey_rounds_class ON analysis_survey_rounds (class_id);
