-- 模型网关限流的持久化计数：按教师记录每次调用的时间戳。
-- 之前用进程内滑动窗口，重启后计数归零，失控的 agent 循环可在重启后立刻重放；
-- 落库后窗口内计数跨重启保留，代价是每次调用多一次删旧 + 计数 + 插入。
-- ts 存 epoch 秒（REAL），便于 SQLite 与 PostgreSQL 直接比较。

CREATE TABLE IF NOT EXISTS llm_rate_hits (
    teacher_id TEXT NOT NULL,
    ts         REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_llm_rate_hits_teacher
    ON llm_rate_hits (teacher_id, ts);
