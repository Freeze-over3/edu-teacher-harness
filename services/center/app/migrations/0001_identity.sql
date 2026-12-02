-- 身份：本校、教师账号、登录会话、失败节流、审计。
-- 校内中心按"一所学校一套部署"运行：schools 只有一行，由启动配置写入。
-- 所有时间由应用写入 ISO-8601 UTC 字符串；SQLite 与 PostgreSQL 共用同一列类型。

CREATE TABLE IF NOT EXISTS schools (
    id          TEXT PRIMARY KEY,
    code        TEXT NOT NULL UNIQUE,
    name        TEXT NOT NULL,
    stage       TEXT NOT NULL DEFAULT 'primary',
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS teachers (
    id            TEXT PRIMARY KEY,
    school_id     TEXT NOT NULL REFERENCES schools (id),
    account       TEXT NOT NULL,
    name          TEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'teacher',
    password_hash TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'active',
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL,
    UNIQUE (school_id, account)
);

CREATE TABLE IF NOT EXISTS auth_sessions (
    id          TEXT PRIMARY KEY,
    token_hash  TEXT NOT NULL UNIQUE,
    teacher_id  TEXT NOT NULL REFERENCES teachers (id),
    school_id   TEXT NOT NULL REFERENCES schools (id),
    client      TEXT NOT NULL DEFAULT 'unknown',
    created_at  TEXT NOT NULL,
    expires_at  TEXT NOT NULL,
    revoked_at  TEXT
);

CREATE INDEX IF NOT EXISTS idx_auth_sessions_teacher ON auth_sessions (teacher_id);

CREATE TABLE IF NOT EXISTS login_attempts (
    account_key     TEXT PRIMARY KEY,
    failures        INTEGER NOT NULL DEFAULT 0,
    first_failed_at TEXT NOT NULL,
    locked_until    TEXT
);

-- 审计只收可归属到账号的关键动作：登录、检索、模型调用（不含正文）、配置变更、账号事件。
CREATE TABLE IF NOT EXISTS audit_log (
    id          TEXT PRIMARY KEY,
    school_id   TEXT NOT NULL,
    teacher_id  TEXT,
    action      TEXT NOT NULL,
    subject     TEXT NOT NULL DEFAULT '',
    detail      TEXT NOT NULL DEFAULT '{}',
    created_at  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_audit_school_created ON audit_log (school_id, created_at);
CREATE INDEX IF NOT EXISTS idx_audit_action ON audit_log (action, created_at);
