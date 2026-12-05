-- 备课共创：一份教案的完整看板状态以 JSON 保存，revision 由服务端单调递增。
CREATE TABLE IF NOT EXISTS lesson_cocreate (
    id          TEXT PRIMARY KEY,
    topic       TEXT NOT NULL DEFAULT '',
    subject     TEXT NOT NULL DEFAULT '',
    grade       TEXT NOT NULL DEFAULT '',
    status      TEXT NOT NULL DEFAULT 'collecting',
    revision    INTEGER NOT NULL DEFAULT 1,
    payload     TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_lesson_cocreate_updated ON lesson_cocreate (updated_at);
