-- 知识库两维模型：内容归属区（corpus）× 访问级别（access_level），外加过程暂存状态。
--
-- 归属区：public 通用 / school 校本 / class 班级与学生 / controlled 受控（兼容旧数据）。
-- 访问级别：public 公开 / school 校内 / private 私有 / controlled 受控。
-- status：staging 暂存（不参与检索）/ active 正式 / archived 归档。
-- 过程暂存区不是第五个库，而是 status=staging + expires_at 的生命周期。

ALTER TABLE kb_documents ADD COLUMN zone TEXT NOT NULL DEFAULT '';
ALTER TABLE kb_documents ADD COLUMN access_level TEXT NOT NULL DEFAULT 'public';
ALTER TABLE kb_documents ADD COLUMN status TEXT NOT NULL DEFAULT 'active';
ALTER TABLE kb_documents ADD COLUMN content_type TEXT NOT NULL DEFAULT 'material';
ALTER TABLE kb_documents ADD COLUMN scene TEXT NOT NULL DEFAULT '';
ALTER TABLE kb_documents ADD COLUMN owner_teacher_id TEXT NOT NULL DEFAULT '';
ALTER TABLE kb_documents ADD COLUMN review_status TEXT NOT NULL DEFAULT 'approved';
ALTER TABLE kb_documents ADD COLUMN reviewed_by TEXT NOT NULL DEFAULT '';
ALTER TABLE kb_documents ADD COLUMN effective_from TEXT NOT NULL DEFAULT '';
ALTER TABLE kb_documents ADD COLUMN effective_to TEXT NOT NULL DEFAULT '';
ALTER TABLE kb_documents ADD COLUMN expires_at TEXT NOT NULL DEFAULT '';
ALTER TABLE kb_documents ADD COLUMN version INTEGER NOT NULL DEFAULT 1;

UPDATE kb_documents SET zone = corpus WHERE zone = '';
UPDATE kb_documents SET access_level = CASE corpus
    WHEN 'public' THEN 'public'
    WHEN 'school' THEN 'school'
    ELSE 'controlled' END;

CREATE INDEX IF NOT EXISTS idx_kb_documents_zone ON kb_documents (corpus, access_level, status);
CREATE INDEX IF NOT EXISTS idx_kb_documents_expiry ON kb_documents (status, expires_at);
