-- 班级学情目标分：D3 的“目标达成率”需要教师设定目标。

CREATE TABLE IF NOT EXISTS analysis_targets (
    class_id     TEXT PRIMARY KEY,
    target_score REAL NOT NULL DEFAULT 85,
    updated_at   TEXT NOT NULL
);
