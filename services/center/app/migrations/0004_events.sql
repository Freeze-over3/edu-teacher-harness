-- 事件入口（ADR-0013 D10）：作业提交、成绩导入、家长留言由中心接收并排队，
-- 教师打开工作台时拉取；v1 不做常驻守护进程，也不承诺实时推送。

CREATE TABLE IF NOT EXISTS events (
    id          TEXT PRIMARY KEY,
    kind        TEXT NOT NULL,
    title       TEXT NOT NULL,
    body        TEXT NOT NULL DEFAULT '',
    payload     TEXT NOT NULL DEFAULT '{}',
    created_at  TEXT NOT NULL,
    expires_at  TEXT
);

CREATE INDEX IF NOT EXISTS idx_events_created ON events (created_at);

-- 回执按教师记账：同一条事件对每位教师各算一次"已读"。
CREATE TABLE IF NOT EXISTS event_receipts (
    event_id    TEXT NOT NULL REFERENCES events (id),
    teacher_id  TEXT NOT NULL REFERENCES teachers (id),
    acked_at    TEXT NOT NULL,
    PRIMARY KEY (event_id, teacher_id)
);
