-- 教师任职关系：中心从教务/名单同步，登录时随 profile 下发。
CREATE TABLE IF NOT EXISTS teacher_assignments (
    id          TEXT PRIMARY KEY,
    school_id   TEXT NOT NULL,
    account     TEXT NOT NULL,
    class_name  TEXT NOT NULL,
    subject     TEXT NOT NULL DEFAULT '',
    role        TEXT NOT NULL,              -- subject_teacher / head_teacher / grade_leader
    valid_from  TEXT NOT NULL DEFAULT '',
    valid_to    TEXT NOT NULL DEFAULT '',
    status      TEXT NOT NULL DEFAULT 'active',
    source      TEXT NOT NULL DEFAULT 'academic',
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_assign_school_account
    ON teacher_assignments (school_id, account, status);

CREATE INDEX IF NOT EXISTS idx_assign_class
    ON teacher_assignments (school_id, class_name, role, status);
