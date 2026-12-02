-- 本机教学业务：班级与课表、班级育人、作业与讲评、待办。
--
-- 一台机器只服务一位教师（ADR-0013 D5/D12），因此不设 school_id / teacher_id；
-- 班级不再分"学校可见 / 个人任课"，所有本机班级都归这位教师，任课关系表也不再需要。
-- 历史脚本不改：字段沿用云端旧库，去掉租户列与 blob 关联。

-- 班级。删除用软删除，删掉后允许重建同名班级。
CREATE TABLE IF NOT EXISTS org_classes (
    id            TEXT PRIMARY KEY,
    name          TEXT NOT NULL,
    grade         TEXT NOT NULL DEFAULT '',
    student_count INTEGER NOT NULL DEFAULT 0,
    head_teacher  TEXT NOT NULL DEFAULT '',
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL,
    deleted_at    TEXT
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_org_classes_name
    ON org_classes (name) WHERE deleted_at IS NULL;

-- 课表单格：同一班同一格只能有一节课；冲突回告旧值，教师确认后才覆盖。
CREATE TABLE IF NOT EXISTS org_timetable (
    id         TEXT PRIMARY KEY,
    class_id   TEXT NOT NULL REFERENCES org_classes (id),
    weekday    INTEGER NOT NULL,
    period     INTEGER NOT NULL,
    subject    TEXT NOT NULL DEFAULT '',
    room       TEXT NOT NULL DEFAULT '',
    note       TEXT NOT NULL DEFAULT '',
    adjusted   INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_org_timetable_slot
    ON org_timetable (class_id, weekday, period);

CREATE INDEX IF NOT EXISTS idx_org_timetable_class
    ON org_timetable (class_id, weekday, period);

-- 班级育人：未成年人数据只存身份四字段（班级、姓名、学号、座位号）。
CREATE TABLE IF NOT EXISTS class_edu_students (
    id          TEXT PRIMARY KEY,
    class_id    TEXT NOT NULL REFERENCES org_classes (id),
    name        TEXT NOT NULL,
    student_no  TEXT NOT NULL DEFAULT '',
    seat_no     TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL,
    deleted_at  TEXT
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_class_edu_student_no
    ON class_edu_students (class_id, student_no)
    WHERE deleted_at IS NULL AND student_no != '';

CREATE INDEX IF NOT EXISTS idx_class_edu_students_class
    ON class_edu_students (class_id, seat_no);

-- 观察记录：kind 只允许 observation / communication / evidence。
CREATE TABLE IF NOT EXISTS class_edu_notes (
    id          TEXT PRIMARY KEY,
    student_id  TEXT NOT NULL REFERENCES class_edu_students (id),
    kind        TEXT NOT NULL,
    title       TEXT NOT NULL DEFAULT '',
    detail      TEXT NOT NULL,
    occurred_on TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL,
    deleted_at  TEXT
);

CREATE INDEX IF NOT EXISTS idx_class_edu_notes_student
    ON class_edu_notes (student_id, created_at);

-- 跟进卡：观察 / 证据 / 下一步三段必填，状态只有 watching → acted → closed。
CREATE TABLE IF NOT EXISTS class_edu_cards (
    id         TEXT PRIMARY KEY,
    student_id TEXT NOT NULL REFERENCES class_edu_students (id),
    observe    TEXT NOT NULL,
    evidence   TEXT NOT NULL,
    next_step  TEXT NOT NULL,
    state      TEXT NOT NULL DEFAULT 'watching',
    due_on     TEXT NOT NULL DEFAULT '',
    closed_on  TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_class_edu_cards_student
    ON class_edu_cards (student_id, state);

-- 卡片复查：每次状态推进都要留一句结论。
CREATE TABLE IF NOT EXISTS class_edu_card_reviews (
    id          TEXT PRIMARY KEY,
    card_id     TEXT NOT NULL REFERENCES class_edu_cards (id),
    state       TEXT NOT NULL,
    note        TEXT NOT NULL,
    next_due_on TEXT NOT NULL DEFAULT '',
    reviewed_on TEXT NOT NULL,
    created_at  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_class_edu_reviews_card
    ON class_edu_card_reviews (card_id, created_at);

-- 作业与讲评。
-- 1. 不存个体成绩，只有"第 3 题有 12 份错在概念混淆"这种聚合事实；
-- 2. 样本范围必须落库，界面据此标「非全班统计」；
-- 3. 讲评稿是快照：生成时把当时的错因与顺序写进 steps。
CREATE TABLE IF NOT EXISTS homework_assignments (
    id           TEXT PRIMARY KEY,
    title        TEXT NOT NULL,
    class_id     TEXT NOT NULL DEFAULT '',
    class_name   TEXT NOT NULL DEFAULT '',
    subject      TEXT NOT NULL DEFAULT '',
    item_count   INTEGER NOT NULL DEFAULT 0,
    sample_total INTEGER NOT NULL DEFAULT 0,
    sample_count INTEGER NOT NULL DEFAULT 0,
    source       TEXT NOT NULL DEFAULT 'manual',
    source_ref   TEXT NOT NULL DEFAULT '',
    status       TEXT NOT NULL DEFAULT 'draft',
    created_at   TEXT NOT NULL,
    updated_at   TEXT NOT NULL,
    deleted_at   TEXT
);

CREATE INDEX IF NOT EXISTS idx_homework_assignments_updated
    ON homework_assignments (updated_at);

CREATE TABLE IF NOT EXISTS homework_items (
    id              TEXT PRIMARY KEY,
    assignment_id   TEXT NOT NULL REFERENCES homework_assignments (id),
    no              TEXT NOT NULL DEFAULT '',
    knowledge_point TEXT NOT NULL DEFAULT '',
    error_type      TEXT NOT NULL DEFAULT '',
    count           INTEGER NOT NULL DEFAULT 0,
    note            TEXT NOT NULL DEFAULT '',
    order_no        INTEGER NOT NULL DEFAULT 0,
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_homework_items_assignment
    ON homework_items (assignment_id, order_no);

CREATE TABLE IF NOT EXISTS homework_reviews (
    id            TEXT PRIMARY KEY,
    assignment_id TEXT NOT NULL REFERENCES homework_assignments (id),
    steps         TEXT NOT NULL DEFAULT '[]',
    practice      TEXT NOT NULL DEFAULT '[]',
    sample_scope  TEXT NOT NULL DEFAULT '',
    sample_label  TEXT NOT NULL DEFAULT '',
    origin        TEXT NOT NULL DEFAULT 'rule',
    model         TEXT NOT NULL DEFAULT '',
    status        TEXT NOT NULL DEFAULT 'draft',
    confirmed_at  TEXT,
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_homework_reviews_assignment
    ON homework_reviews (assignment_id);

-- 待办：同一个开着的待办只有一行，靠部分唯一索引去重。
-- 本机不再保存 workflow_events / targets / transitions：页面只用到待办本身，
-- 讲评确认等动作直接改业务表并写本地审计，少一层跨表状态机。
CREATE TABLE IF NOT EXISTS workflow_todos (
    id           TEXT PRIMARY KEY,
    type         TEXT NOT NULL,
    object_type  TEXT NOT NULL DEFAULT '',
    object_id    TEXT NOT NULL DEFAULT '',
    title        TEXT NOT NULL,
    action_label TEXT NOT NULL DEFAULT '',
    due_at       TEXT,
    deliver_at   TEXT NOT NULL,
    snooze_days  INTEGER NOT NULL DEFAULT 0,
    state        TEXT NOT NULL DEFAULT 'open',
    dedupe_key   TEXT NOT NULL,
    source_event TEXT NOT NULL DEFAULT '',
    created_at   TEXT NOT NULL,
    updated_at   TEXT NOT NULL,
    done_at      TEXT
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_workflow_todos_open
    ON workflow_todos (dedupe_key) WHERE state = 'open';

CREATE INDEX IF NOT EXISTS idx_workflow_todos_board
    ON workflow_todos (state, deliver_at);
