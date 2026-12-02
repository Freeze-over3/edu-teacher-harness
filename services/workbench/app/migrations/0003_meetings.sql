-- 会议记录：标题、时间、参会人、摘要、纪要全文与行动项。
--
-- 行动项是 [{text, owner, due}] 的 JSON 数组，直接存在这一行里，不建第二张表：
-- 它只随会议整体读写，没有跨会议的查询需求，多一张表只会多一次连接与一次事务。
-- 会议记录属于本机数据：不写中心、不分租户、不做软删除（教师删掉就是删掉）。
-- 历史脚本不改：新表只能追加在这个文件里。

CREATE TABLE IF NOT EXISTS meetings (
    id           TEXT PRIMARY KEY,
    title        TEXT NOT NULL,
    held_at      TEXT NOT NULL,
    participants TEXT NOT NULL DEFAULT '',
    summary      TEXT NOT NULL DEFAULT '',
    minutes      TEXT NOT NULL,
    actions      TEXT NOT NULL DEFAULT '[]',
    created_at   TEXT NOT NULL,
    updated_at   TEXT NOT NULL
);

-- 列表按会议时间倒序、同一时间按录入时间倒序，因此建两列联合索引。
CREATE INDEX IF NOT EXISTS idx_meetings_held
    ON meetings (held_at, created_at);
