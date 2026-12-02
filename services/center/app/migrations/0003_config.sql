-- 能力包：教师端启动时拉取的本校配置（ADR-0011 / ADR-0013 D11）。
-- 包只声明"工具集 + 提示词模板"，代码仍随产品发布，中心只决定开哪些、用哪份提示。

CREATE TABLE IF NOT EXISTS capability_packs (
    key         TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    tools       TEXT NOT NULL DEFAULT '[]',
    prompt      TEXT NOT NULL DEFAULT '',
    enabled     INTEGER NOT NULL DEFAULT 1,
    required    INTEGER NOT NULL DEFAULT 0,
    updated_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS school_capabilities (
    school_id  TEXT NOT NULL REFERENCES schools (id),
    key        TEXT NOT NULL REFERENCES capability_packs (key),
    enabled    INTEGER NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (school_id, key)
);

INSERT OR IGNORE INTO capability_packs (key, name, description, tools, prompt, enabled, required, updated_at) VALUES
('account', '账号', '当前教师身份', '["edu_whoami"]', '', 1, 1, datetime('now')),
('org', '班级与课表', '班级、任课、课表查询与维护',
 '["edu_list_classes","edu_create_class","edu_my_week"]', '', 1, 1, datetime('now')),
('lesson', '备课', '按选项生成课程包、成品文件与确认',
 '["edu_lesson_plan_spec","edu_list_lesson_plans","edu_get_lesson_plan","edu_save_lesson_plan","edu_add_lesson_plan_version","edu_confirm_lesson_plan","edu_attach_lesson_file"]',
 '请为我备一节课，并提交课程包与两份成品文件。
参数：年级={grade}；学科={subject}；课时={duration}分钟；教材版本={textbook}；课型={lessonType}；课题={topic}
步骤：0) 先调用 edu_search_knowledge 检索公共库与校本资料，命中的内容作为依据引用，不要编造来源；1) 调用 edu_lesson_plan_spec 获取结构规范；2) 生成符合规范的课程包并调用 edu_save_lesson_plan 提交；3) 用 office-docx 技能把教案写成 .docx，用 office-pptx 技能把课件写成 .pptx（Python 用环境变量 EDU_PYTHON 指向的解释器），两个文件都放在教师工作区；4) 用 edu_attach_lesson_file 把这两份文件登记到刚提交的课程包（plan_id 用第 2 步返回的 id），教师就能在备课页下载；5) 用 present 交付这两个文件；6) 用一句话告诉我标题与版本号。
要求：不要编造学生个人信息；活动时长合计要接近课时总时长；教案与课件的内容必须与提交的课程包一致。',
 1, 1, datetime('now')),
('homework', '作业与讲评', '作业、共性错因、讲评稿',
 '["edu_list_homework","edu_create_homework","edu_record_error","edu_generate_review","edu_confirm_review"]', '', 1, 1, datetime('now')),
('class_edu', '班级育人', '学生名册、观察记录、跟进卡',
 '["edu_list_students","edu_add_student","edu_add_observation","edu_create_followup_card","edu_review_followup_card"]', '', 1, 0, datetime('now')),
('knowledge', '知识库', '公共库、校本资料与个人资料检索',
 '["edu_search_knowledge"]', '', 1, 1, datetime('now')),
('shared', '共享资源', '学校共享资源列表与读取',
 '["edu_list_shared_resources","edu_read_shared_resource"]', '', 1, 0, datetime('now')),
('todo', '待办', '待办列表与完成',
 '["edu_list_todos","edu_complete_todo"]', '', 1, 0, datetime('now'));
