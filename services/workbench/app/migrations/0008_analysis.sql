-- 六维学情分析（按《学情分析六维量化规格》）
-- 只存本机；作答明细、成绩、行为、量表、维度快照分开存。

CREATE TABLE IF NOT EXISTS analysis_attempts (
    id            TEXT PRIMARY KEY,
    student_id    TEXT NOT NULL,
    class_id      TEXT NOT NULL,
    set_id        TEXT NOT NULL DEFAULT '',
    question_no   INTEGER NOT NULL DEFAULT 0,
    question_id   TEXT NOT NULL DEFAULT '',
    kp_ids        TEXT NOT NULL DEFAULT '[]',
    bloom_level   INTEGER,
    solo_level    INTEGER,
    scenario_type TEXT NOT NULL DEFAULT '',
    correct       INTEGER NOT NULL DEFAULT 0,
    score         REAL,
    difficulty    INTEGER NOT NULL DEFAULT 1,
    time_spent_sec INTEGER,
    is_valid      INTEGER NOT NULL DEFAULT 1,
    source        TEXT NOT NULL DEFAULT 'homework',
    answered_at   TEXT NOT NULL,
    created_at    TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_analysis_attempt_unique
    ON analysis_attempts (student_id, set_id, question_no);
CREATE INDEX IF NOT EXISTS idx_analysis_attempt_class ON analysis_attempts (class_id, answered_at);

CREATE TABLE IF NOT EXISTS analysis_exams (
    id          TEXT PRIMARY KEY,
    class_id    TEXT NOT NULL,
    exam_on     TEXT NOT NULL,
    score       REAL NOT NULL,
    full_score  REAL NOT NULL DEFAULT 100,
    subject     TEXT NOT NULL DEFAULT '',
    note        TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS analysis_behaviors (
    id                  TEXT PRIMARY KEY,
    class_id            TEXT NOT NULL,
    day                 TEXT NOT NULL,
    effective_minutes   REAL NOT NULL DEFAULT 0,
    planned_minutes     REAL NOT NULL DEFAULT 0,
    corrections_done    INTEGER NOT NULL DEFAULT 0,
    corrections_total   INTEGER NOT NULL DEFAULT 0,
    second_correct_rate REAL,
    tasks_done          INTEGER NOT NULL DEFAULT 0,
    tasks_planned       INTEGER NOT NULL DEFAULT 0,
    reviews             INTEGER NOT NULL DEFAULT 0,
    created_at          TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS analysis_surveys (
    id          TEXT PRIMARY KEY,
    class_id    TEXT NOT NULL,
    scale       TEXT NOT NULL,
    item_scores TEXT NOT NULL DEFAULT '[]',
    alpha       REAL,
    taken_at    TEXT NOT NULL,
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS analysis_kp_graph (
    kp_id        TEXT NOT NULL,
    prereq_kp_id TEXT NOT NULL,
    PRIMARY KEY (kp_id, prereq_kp_id)
);

CREATE TABLE IF NOT EXISTS analysis_snapshots (
    id          TEXT PRIMARY KEY,
    class_id    TEXT NOT NULL,
    period      TEXT NOT NULL,
    d1 REAL, d2 REAL, d3 REAL, d4 REAL, d5 REAL, d6 REAL,
    conf        REAL,
    detail      TEXT NOT NULL DEFAULT '{}',
    computed_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_analysis_snapshot_class ON analysis_snapshots (class_id, computed_at);
