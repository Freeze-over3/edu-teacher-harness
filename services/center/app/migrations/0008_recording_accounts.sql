-- 教师 ↔ 录音卡账号绑定（lvdou-server）。
-- 只存中心代登录拿到的 JWT 与过期时间，不存录音账号口令；换绑覆盖，删除即解绑。

CREATE TABLE IF NOT EXISTS recording_accounts (
    teacher_id TEXT PRIMARY KEY REFERENCES teachers (id),
    account    TEXT NOT NULL,
    token      TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
