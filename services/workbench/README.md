# 教师工作台本机服务（services/workbench）

一台教师电脑上的本机数据服务：FastAPI + SQLite，单教师、无登录。页面在 DSH 的
Web 工作区里运行，通过 `packages/composition/bridge` 把 `/edu/api/...` 转给本服务的
`/api/...`；浏览器不接触端口、令牌或数据库文件。

## 职责

本机只保存"跟着这位教师走"的数据与执行结果：

| 模块 | 表 | 说明 |
|---|---|---|
| 身份 / 会话缓存 | `local_meta` | 启动环境注入的身份；断网 12 小时内用本地缓存 |
| 本机审计 | `audit_log` / `audit_outbox` | 所有写操作先落本地，再按需补报中心 |
| 确认中心 | `confirmations` | 风险分档：high 逐条、low 可批量并撤销 |
| 事件缓存 | `events` | 中心队列与本机通知，读后回执 |
| 个人知识库 | `knowledge_docs` + FTS5 | 只在本机做关键词检索 |
| 课程包 | `lesson_plans` / `lesson_plan_versions` / `lesson_files` | 版本固化 + 成品文件 |
| 教学业务（本模块） | `org_*` / `class_edu_*` / `homework_*` / `workflow_todos` | 班级与课表、学生观察与跟进卡、作业讲评、待办 |

不负责：账号签发、模型调用、公共/校本知识库、跨设备同步。
这些属于校内中心。

## 启动

正常由产品启动器拉起（`packages/composition/launch.mjs`），它会：

1. 启动本服务：`python -m uvicorn app.asgi:app --host 127.0.0.1 --port 8811`，
   工作目录就是本目录；
2. 通过 `EDU_*` 环境变量传入数据目录、工作区、中心地址与教师令牌；
3. 等 `/api/health` 就绪后再启动 DSH。

手工启动（调试用）：

```powershell
cd services/workbench
& ..\center\.venv\Scripts\python.exe -m uvicorn app.asgi:app --host 127.0.0.1 --port 8811
```

接口文档：<http://127.0.0.1:8811/api/docs>。

## 数据位置

由环境变量决定（见 `app/core/config.py`）：

| 变量 | 默认 | 内容 |
|---|---|---|
| `EDU_DATA_DIR` | `data` | 产品数据根目录 |
| `EDU_LOCAL_DB_PATH` | `<data>/local/edu.db` | SQLite 主库（WAL 模式） |
| `EDU_LOCAL_FILES_DIR` | `<data>/local/files` | 课程包成品文件副本 |
| `EDU_WORKSPACE_ROOT` | `<data>/workspaces/teacher` | 教师工作区（会话与生成的 .docx/.pptx） |

迁移脚本在 `app/migrations/`，按文件名顺序执行，已执行记录在 `schema_migrations`；
**历史脚本不改**，新增表只追加新文件（本模块是 `0002_teaching.sql`）。

## 与中心的分工

- 中心：学校账号与令牌、能力开关、公共/校本知识库与向量检索、模型网关、中心审计与事件队列；
- 本机：教师私有资料、课程包与成品文件、班级/学生记录、作业与讲评、待办、本地审计；
- 网络不可达不是错误：本机服务照常启动，检索退化为个人资料，课程包与教学业务照常可用；
  待补报的审计留在 `audit_outbox`，下次连上中心再补。

## 教学业务接口（本模块）

全部路径相对本服务的 `/api`（页面上是 `/edu/api`），与
`packages/client-education/lib/client.js` 的实际调用一一对应。下面标为
"直连调试"的 `PATCH/DELETE` 只用于本机排查与测试，不在
`packages/composition/bridge` 的 `/edu` 白名单里，页面不会调用。

### 班级与课表

- `GET  /org/classes`、`POST /org/classes`（创建；另有 `PATCH/DELETE /org/classes/{id}` 供直连调试）
- `GET  /org/classes/{id}/timetable`、`POST /org/classes/{id}/timetable`
  （同格冲突先回告旧值；`force=true` 才覆盖；空学科表示清空该格）
- `GET  /org/my-week?days=5`（跳过周末，按周几展开）

### 班级育人

- `GET/POST /class-edu/classes`（与 `/org/classes` 同一份数据）
- `GET/POST /class-edu/classes/{id}/students`
- `GET/POST /class-edu/students`（跨班名册；`POST` 的 body 带 `class_id`）
- `GET/PATCH/DELETE /class-edu/students/{id}`
- `GET/POST /class-edu/students/{id}/notes`、`DELETE /class-edu/notes/{id}`
- `GET/POST /class-edu/students/{id}/cards`
- `GET /class-edu/cards?student_id=&state=`、`GET /class-edu/cards/{id}`
- `POST /class-edu/cards/{id}/review`（`{state, note}`；结论必填，状态只能 watching → acted → closed）
- `GET /class-edu/overview`

### 作业与讲评

- `GET/POST /homework/assignments`、`GET/PATCH/DELETE /homework/assignments/{id}`
- `POST /homework/assignments/{id}/items`（前端路径；`/errors` 为同义旧路径）
- `DELETE /homework/assignments/{id}/items/{item_id}`
- `POST /homework/assignments/{id}/review`（生成讲评草稿；规则生成，不调模型）
- `POST /homework/assignments/{id}/review/confirm`（`{manual, note}`；两项必审通过才确认）

### 待办

- `GET /workflow/todos`（`limit`、`include_backlog`、`include_done`、`include_deferred`）
- `POST /workflow/todos`（教师手工加的提醒）
- `POST /workflow/todos/{id}/complete`、`/archive`、`/snooze`

响应字段沿用云端旧实现（`sample_label`、`scope_limited`、`step.title/detail`、
`card.state`、`todo.bucket` 等），前端无需改动。

### 备课共创

- `GET  /lesson-cocreate`：每个条目带 `file_types: string[]`，可选值为 `"教案"`
  与 `"课件"`（生成 .docx 后为 `["教案"]`，有课件成品时为 `"课件"`，都没有则为 `[]`），
  供「最近备课」按文件类型筛选。
- `GET  /lesson-cocreate/options?subject=语文`：返回 `{"lesson_types":[...],"course_types":[...]}`，
  供前端下拉使用；`lesson_types` 按学科自适应。
- `POST /lesson-cocreate`：`lesson_type` 是教师课型，必须属于该学科集合（否则 400
  `bad_lesson_type`，缺省取该学科第一项）；`course_type` 是文章类型/文体，可不传，
  由模型按 学科 + 年级 + 课题 自动判定，`meta.course_type_auto` 标记是否为自动判定；
  `file_type` 是本次要产出的文件类型，可选 `"教案"` / `"幻灯片"`（缺省 `"教案"`，其他值 400
  `bad_file_type`），写入 `meta.file_type`。
- 教师可见流程只有 3–9 共 7 节：`meta.flow_ids=[3,4,5,6,7,8,9]`、`meta.flow_total=7`，
  `meta.current_section` 永远从 3 开始且推进不落在 1/2；1/2 是内部自动环节
  （`status=auto`），对 1/2 调用 answer/draft/skip 返回 400 `section_auto`。
- 学科 → 课型映射（前端照抄，必须一致）：语文/英语 = 新授、复习、习题、写作、阅读；
  数学/物理/化学/生物/科学/信息科技/信息技术 = 新授、复习、习题、实验；
  道德与法治/政治 = 新授、复习、习题；历史/地理 = 新授、复习、习题、阅读；
  音乐/美术/体育/体育与健康 = 新授、复习、习题；其他学科 = 全部六项。
- 每节问题由模型按「本课课题 + 当前环节 + 教师已答 + 教材版本 + 知识库检索到的原文」
  动态生成，硬约束只允许围绕本课；模型不可用或调用失败时**不回退固定题**，返回 400
  `model_unavailable`（「连接不到模型，请检查网络或校内中心后重试」），由页面提示教师。
  自定义环节的问题生成同样不回退。

## 移植取舍（从 services/cloud 旧代码）

1. **去掉多租户**：不再有 `school_id` / `teacher_id` / `Principal`。一台机器一位教师，
   查询不做租户过滤；班级与课表的"学校可见、任课关系属于教师"两层作用域也随之收敛为
   "本机班级都归我"，因此**没有移植 `org_assignments`**（`my_assignment_count` 恒为 1）。
2. **作业与教学业务不调模型**：备课共创是例外，课型识别、逐节问题与可选初稿会调用
   中心模型网关；逐节问题不再静默兜底，模型不可用时直接报错提示教师。作业讲评的 `create_review` / `generate_review` 在旧实现里
   本来就是规则生成（按错因份数排序、按知识点归并补练建议）；本机版原样保留，
   `origin` 固定 `rule`、`model` 留空，只创建一条讲评草稿记录并返回。前端"让助手润色话术"
   仍然走 DSH 会话，不经过本服务。
3. **确认状态机收敛**：旧云端有 `workflow_targets / transitions / confirmations` 一套通用
   状态机；本机页面只消费待办，因此没有搬这三张表。讲评确认直接改
   `homework_reviews.status` 与 `homework_assignments.status`，再关闭对应待办；确认/流转
   仍写本地审计。旧「备课中心」的课程包接口已下线，教案改由备课共创生成。
4. **保留的待办规则**：开着的待办按"类型 + 对象"去重（部分唯一索引 +
   `ON CONFLICT DO UPDATE`）、按 `snooze_days` 分今天/顺延/逾期/积压、周末与 18:00–7:00
   顺延到下一个工作日 7:30。`GET /workflow/todos` 默认遵守免打扰时段；
   `include_deferred=true` 只用于核对与测试，不改变前端默认行为。教师手工新建的待办
   视为"现在就要提醒"，立即可见。
5. **保留的校验文案与红线**：班级名归一化判重、课表同格冲突回告、学生只存身份四字段、
   观察记录三类、跟进卡证据不能等于观察、标签/排名用语拒绝、样本范围必填、
   错因份数不得超过翻看份数、讲评稿是快照。错误码与旧实现保持一致
   （`class_exists`、`count_exceeds_total`、`checks_incomplete`、`review_confirmed` 等）。
6. **不搬的东西**：`blob` 关联与资产上传（成品文件在本机 `lesson_files`）、
   `school/ext/raw` 同步列、云端事件表、管理员才可删除班级的权限判断。
   本机没有管理员角色，删除只做软删除并写审计。

## 测试

```powershell
cd services/workbench
& ..\center\.venv\Scripts\python.exe -m pytest tests -q
```

- `tests/test_local.py`：已有能力（课程包、文件、检索、确认分档、审计队列）；
- `tests/test_teaching.py`：本模块 CRUD、课表冲突、学生/观察/跟进卡、作业讲评、
  待办完成，以及"写操作在 `GET /api/audit` 里能查到"。
- `tests/test_lesson_cocreate.py`：备课共创看板状态、先问后稿、定稿、体检与文件生成。
- `tests/test_lesson_cocreate_text_isolation.py`：逐节问题只围绕本课（不串课）、
  模型不可用时的通用兜底、7 节流程、学科课型校验与生成文案去噪。

测试使用临时数据目录，不会写产品数据目录。
