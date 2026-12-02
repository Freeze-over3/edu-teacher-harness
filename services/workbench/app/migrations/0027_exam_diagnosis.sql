-- 成绩诊断模块：大考/段考（试卷形式）的逐题得分与排名数据。
-- 学生级数据只存本机；作业模块复用 homework_sets / homework_submissions / homework_student_errors。
-- 与学情分析的 analysis_exams（仅总分、供 D3 趋势）相互独立，不混用。

-- 试卷头：一次考试/段考 = 一张试卷。
CREATE TABLE IF NOT EXISTS exam_papers (
    id          TEXT PRIMARY KEY,
    class_id    TEXT NOT NULL,
    name        TEXT NOT NULL DEFAULT '',      -- 考试名称，如「初三上期中」
    subject     TEXT NOT NULL DEFAULT '',
    exam_on     TEXT NOT NULL,                 -- 考试日期 YYYY-MM-DD
    full_score  REAL NOT NULL DEFAULT 100,
    grade_count INTEGER NOT NULL DEFAULT 0,    -- 年级人数；0 表示无年级常模，报告须标注
    created_at  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_exam_papers_class ON exam_papers (class_id, exam_on);

-- 试卷题目：逐题满分 + 知识点标签（支撑「知识点得分率排行」与「逐题失分归因」）。
CREATE TABLE IF NOT EXISTS exam_paper_questions (
    id          TEXT PRIMARY KEY,
    paper_id    TEXT NOT NULL,
    question_no TEXT NOT NULL,                 -- 题号，如 T1/T2
    full_score  REAL NOT NULL DEFAULT 0,
    kp_ids      TEXT NOT NULL DEFAULT '[]',    -- 知识点标签 JSON 数组
    created_at  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_exam_paper_questions_paper ON exam_paper_questions (paper_id, question_no);

-- 学生成绩：总分 + 班级/年级排名。
-- 排名仅供教师端成绩诊断显示与内部定位，不下发家长/学生，不用于评优；分层措辞用「临界生/待提升」等中性表达。
CREATE TABLE IF NOT EXISTS exam_scores (
    id          TEXT PRIMARY KEY,
    paper_id    TEXT NOT NULL,
    student_id  TEXT NOT NULL,
    total_score REAL NOT NULL DEFAULT 0,
    class_rank  INTEGER,
    grade_rank  INTEGER,
    created_at  TEXT NOT NULL,
    UNIQUE (paper_id, student_id)
);

CREATE INDEX IF NOT EXISTS idx_exam_scores_paper ON exam_scores (paper_id, total_score);

-- 学生逐题得分。
CREATE TABLE IF NOT EXISTS exam_question_scores (
    id          TEXT PRIMARY KEY,
    paper_id    TEXT NOT NULL,
    student_id  TEXT NOT NULL,
    question_no TEXT NOT NULL,
    score       REAL NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL,
    UNIQUE (paper_id, student_id, question_no)
);

CREATE INDEX IF NOT EXISTS idx_exam_qscores_student ON exam_question_scores (paper_id, student_id);
