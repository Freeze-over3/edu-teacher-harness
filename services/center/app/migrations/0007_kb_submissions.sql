-- 教师投稿：教师不能直接改公共内容，但可以提交资料；管理员审核通过后进入知识库。
--
-- 投稿只存"待审文本"，不参与检索；通过时由审核人按管理员身份调用入库流程，
-- 生成正式 kb_documents 记录并进入 DeepTutor 索引队列。驳回保留原因供教师查看。

CREATE TABLE IF NOT EXISTS kb_submissions (
    id           TEXT PRIMARY KEY,
    teacher_id   TEXT NOT NULL REFERENCES teachers (id),
    corpus       TEXT NOT NULL CHECK (corpus IN ('public', 'school')),
    title        TEXT NOT NULL,
    body         TEXT NOT NULL,
    source       TEXT NOT NULL DEFAULT '',
    status       TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
    reviewer_id  TEXT REFERENCES teachers (id),
    review_note  TEXT NOT NULL DEFAULT '',
    document_id  TEXT,
    created_at   TEXT NOT NULL,
    reviewed_at  TEXT
);

CREATE INDEX IF NOT EXISTS idx_kb_submissions_status ON kb_submissions (status, created_at);
CREATE INDEX IF NOT EXISTS idx_kb_submissions_teacher ON kb_submissions (teacher_id, created_at);
