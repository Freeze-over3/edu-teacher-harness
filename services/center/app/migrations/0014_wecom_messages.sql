CREATE TABLE IF NOT EXISTS wecom_messages (
    id TEXT PRIMARY KEY,
    msg_type TEXT NOT NULL DEFAULT '',
    event TEXT NOT NULL DEFAULT '',
    from_user TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL DEFAULT '{}',
    raw TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
