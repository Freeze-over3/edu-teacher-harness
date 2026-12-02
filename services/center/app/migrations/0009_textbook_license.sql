-- 教材坐标系与许可范围（v5 增补）。
--
-- 产品只预置「教材坐标系」：自编知识点编码、单元/课题、页码指引、课标对应；
-- 不预置教材正文。学校导入自己已合法取得的教材，只落校本库，license='textbook'，
-- 检索结果标记 cloud_allowed=false，禁止进入云端 prompt。

ALTER TABLE kb_documents ADD COLUMN license TEXT NOT NULL DEFAULT 'open';
ALTER TABLE kb_documents ADD COLUMN source_url TEXT NOT NULL DEFAULT '';

CREATE TABLE IF NOT EXISTS textbook_points (
    id             TEXT PRIMARY KEY,
    code           TEXT NOT NULL UNIQUE,
    subject        TEXT NOT NULL,
    grade          TEXT NOT NULL,
    unit           TEXT NOT NULL DEFAULT '',
    lesson         TEXT NOT NULL DEFAULT '',
    knowledge_point TEXT NOT NULL,
    page_ref       TEXT NOT NULL DEFAULT '',
    standard_ref   TEXT NOT NULL DEFAULT '',
    note           TEXT NOT NULL DEFAULT '',
    created_at     TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_textbook_points_lookup ON textbook_points (subject, grade);

-- 预置示例（八年级数学，编码为本产品自编，不含任何教材正文）
INSERT OR IGNORE INTO textbook_points (id, code, subject, grade, unit, lesson, knowledge_point, page_ref, standard_ref, note, created_at) VALUES
('tp-001', 'M8-U1-L1-KP1', '数学', '八年级', '第一单元 勾股定理', '第 1 课时 勾股定理的发现', '勾股定理的发现与拼图验证', 'P2-P6', '课标 2022 · 图形与几何 · 勾股定理', '自编编码，页码随教材版本变化', datetime('now')),
('tp-002', 'M8-U1-L2-KP1', '数学', '八年级', '第一单元 勾股定理', '第 2 课时 勾股定理的证明', '面积法证明与符号表达', 'P7-P11', '课标 2022 · 图形与几何 · 推理能力', '证明方法可替换，坐标不变', datetime('now')),
('tp-003', 'M8-U1-L3-KP1', '数学', '八年级', '第一单元 勾股定理', '第 3 课时 勾股定理的应用', '直角三角形边长的实际计算', 'P12-P16', '课标 2022 · 图形与几何 · 应用意识', '', datetime('now'));
