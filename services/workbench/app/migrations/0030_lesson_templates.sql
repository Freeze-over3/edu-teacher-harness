-- 学校空白教案模板：只保存模板结构与本机文件路径，不保存模板正文内容。
CREATE TABLE IF NOT EXISTS lesson_templates (
    id              TEXT PRIMARY KEY,
    filename        TEXT NOT NULL,
    kind            TEXT NOT NULL DEFAULT 'docx',
    path            TEXT NOT NULL,
    sections        TEXT NOT NULL DEFAULT '[]',
    created_at      TEXT NOT NULL
);
