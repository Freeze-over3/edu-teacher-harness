# 架构（当前实现）

本文件只描述已经存在的结构。决策理由在 `docs/adr/`（现行目标形态见 [ADR-0013](adr/0013-fused-architecture.md)，
落地记录见 [ADR-0014](adr/0014-workbench-and-center-implementation.md)）。

## 四个平面

```
教师本机                                        校内中心（NAS / 机房小服务器）
┌──────────────────────────────┐                ┌───────────────────────────────┐
│ DSH runtime（钉版本 npm 包）  │                │ FastAPI「中心」                │
│  ├─ profile edu              │                │  ├─ /api/auth    账号与令牌     │
│  ├─ 原生教育工具（进程内）    │  检索/网关/审计 │  ├─ /api/kb      公共库+校本库  │
│  ├─ /edu 桥接（页面唯一入口） │ ─────────────▶ │  │                向量+关键词  │
│  ├─ 户户端插件（8 个页面）    │                │  ├─ /api/llm     模型网关       │
│  └─ 会话日志（本机，不上传）  │                │  ├─ /api/audit   审计           │
│                              │                │  ├─ /api/events  事件队列       │
│ 本机数据服务（127.0.0.1）     │                │  ├─ /api/config  能力包与配置   │
│  ├─ lesson-plans + 成品文件   │                │  └─ /admin       管理控制台     │
│  ├─ 作业 / 班级 / 学生 / 待办 │                │                               │
│  ├─ 个人知识库（FTS5）        │                │  SQLite（center.db）           │
│  ├─ 确认中心（风险分档）      │                └───────────────┬───────────────┘
│  └─ 本机审计 + 待上报队列     │                                │ 学校密钥
│  SQLite（local/edu.db）+ 文件 │                                ▼
└──────────────────────────────┘                    学校采购的云模型（外部网络）
        │ 页面由 DSH Web 工作区渲染
        ▼
   Tauri 壳（窗口/托盘/单实例/更新分发；不承载业务逻辑）
```

- **DSH 是唯一执行循环**：重试、取消、完成判定都归它；本机服务只存数据，不自己跑循环。
- **本机服务**由启动器拉起，只监听 `127.0.0.1`，没有登录页（身份由启动环境注入并缓存）。
- **页面唯一入口**是 `/edu/api/*`：桥接把请求转给本机服务；令牌只在本机服务里，浏览器拿不到。
- **模型网关在中心**：教师机没有任何模型密钥；harness 的 `llm-deepseek` 指向中心 `/api/llm`。

## 数据落位

| 数据 | 位置 | 理由 |
|---|---|---|
| 公共资源、校本资料、受控资料（试卷/内部评审）、向量索引 | 校内中心 | 全校共享，NAS 上做向量化；受控资料按人授权 |
| 教师私有资料、教案、课件、作业、学生记录、会议纪要、待办 | 教师本机 | 最小化中心持有未成年人相关数据 |
| 会话日志 | 教师本机 | 可回放，不出本机 |
| 账号、审计、事件队列、能力开关 | 校内中心 | 学校统一管理与留痕 |
| 生成成品（.docx/.pptx） | 教师本机 + 本机文件副本 | 源文件在工作区，副本保证课程包可下载 |

## 一次备课的路径

1. 备课页填参数，点「生成课程包」：页面通过 `sessions.create({ cwd })` 在**教师工作区**建会话并提交提示词，不切走页面；
2. 模型调用 `edu_search_knowledge`：本机服务先查个人库（FTS5），再调中心 `/api/kb/retrieve`（向量+关键词融合），合并结果并给出权限档与 `outbound_class`；
3. 模型调用 `edu_lesson_plan_spec` 取块规范，产出课程包，调 `edu_save_lesson_plan`：本机规范化 + 校验 + 固化版本；
4. 模型用 `office-docx` / `office-pptx` 在工作区写 `.docx` 与 `.pptx`，调 `edu_attach_lesson_file` 登记到课程包（本机复制一份、校验必须落在工作区内）；
5. 页面轮询本机 `/api/lesson-plans`：看到新课程包与 ≥2 个成品即显示完成，列表直接给下载链接；
6. 教师逐项核对后确认：`POST /api/lesson-plans/{id}/confirm`，需要三项人工核对齐全；确认写本机审计；
7. 本机审计进待上报队列，联网时补报中心；中心另记检索与模型调用元数据（不含正文）。

## 身份与账号

- 账号由学校在中心建（控制台或 CSV 导入），教师端没有注册入口，也没有第三方账号登录；
- 登录 `POST /api/auth/login` → 令牌（库中只存哈希）+ `expires_at`（默认 12 小时）；启动器把令牌交给本机服务缓存；
- 断网 12 小时内可用本机数据；过期后只能查本地，必须回中心重新登录；
- 停用账号 = `status=disabled` + 撤销全部会话，已签发令牌立即失效；
- **离职只撤权**：中心吊销账号与令牌，本机私有文件保持原样，不做远程擦除（ADR-0013 D8）。

## 校内中心模块

| 模块 | 职责 | 关键约束 |
|---|---|---|
| `domain/auth` | 登录、会话、账号管理 | 失败不区分账号/口令；令牌只存哈希；单校部署 |
| `domain/accounts_routes` | 建号、改角色、停用、重置口令、CSV 导入 | 越权返回 403；停用即撤会话；导入返回一次性初始口令 |
| `domain/knowledge` | 四库（通用/校本/受控/教师自有分置）、分块、向量+关键词检索 | 受控库按人授权（`kb_grants`，可过期）；受控命中不出云；可整体委托外部 RAG（`EDU_KNOWLEDGE_URL`） |
| `domain/llm_gateway` | 学校模型网关 | 模型名由中心写死；`x-edu-data-class: controlled` 直接拒绝；审计只记元数据 |
| `domain/events` | 作业提交、成绩导入、家长留言排队 | 读后回执；不承诺实时推送 |
| `domain/capabilities` | 能力包与学校开关 | `required` 包不可关闭（409 `capability_required`） |
| `domain/audit` | 审计写入与按动作查询 | 保留期可配置；只收元数据 |
| `web/admin` | 管理控制台 | 服务端渲染、HTML 转义、POST 同源校验 |

检索排序：向量（余弦）+ 关键词（FTS5 trigram）各自排名后用 RRF 融合；向量候选先按分数下限过滤再取前 50，
避免"任何资料都排进来"。默认 embedding 是字符 n-gram 特征哈希（零依赖、确定性），
`EDU_EMBEDDING_URL` 指向 NAS 上的模型服务后切成语义向量，**换 embedder 必须重建索引**（旧向量不参与检索）。

## 本机服务模块

| 模块 | 职责 |
|---|---|
| `api/health` | 数据库、工作区、中心连通性 |
| `domain/state` + `state_routes` | 身份/令牌/配置缓存、工作区位置、`/api/bootstrap` |
| `domain/knowledge` | 个人库 CRUD + 合并检索 + 权限合成（`most_restrictive`） |
| `domain/lesson_prep` | 课程包版本、校验、确认、成品文件登记与下载 |
| `domain/teaching` | 班级与课表、班级育人、作业与讲评、待办（移植自云端旧实现） |
| `domain/meetings` | 会议纪要：标题、时间、参会人、纪要、待办（JSON），只在本机 |
| `domain/confirm` | 确认中心：风险分档、批量限制、撤销窗口 |
| `domain/audit` | 本机审计 + outbox 补报 |
| `domain/events` | 中心事件缓存与回执 |
| `domain/center` | 中心调用封装（超时、错误翻译、"离线"语义） |

## 产品技能（Skill 集）

四个技能随产品分发在 `packages/composition/skills/`，由 DSH 的 `skill-filesystem` 发现：

| 技能 | 解决什么 | 主要工具 |
|---|---|---|
| `courseware-cocreate` | 备课共创：九卡逐节共创 → 看板与页面清单 → 页面生成 .docx/.pptx | `edu_search_knowledge`、`edu_lesson_plan_spec`、`edu_save_lesson_plan`、`edu_attach_lesson_file` |
| `homework-review` | 作业与讲评：样本口径、共性错因、讲评草稿、确认 | `edu_create_homework`、`edu_record_error`、`edu_generate_review`、`edu_confirm_review` |
| `class-education` | 名册、观察记录、三段式跟进卡 | `edu_list_students`、`edu_add_observation`、`edu_create_followup_card` |
| `meeting-notes` | 会议纪要整理与归档（本机） | `edu_save_meeting_minutes`、`edu_list_meetings`、`edu_get_meeting` |

技能是**指令**不是循环：它不重试、不取消、不判定完成，只说明"这件事按什么顺序调用哪些工具、
哪些动作必须先确认"（ADR-0015）。能力包决定工具是否可用，技能只引用工具名。

## 审批单点
- **工具执行前**：DSH 自己的审批管线（高危工具、shell）照旧；
- **内容对外之前**：确认中心按风险分档（`high` 逐条 + 必须勾选已知风险；`low` 可批量 + 30 秒撤销窗口）；
  工具 `edu_request_confirmation`、页面上的确认中心、备课确认都走同一张表与同一组规则；
- **页面写入不绕过**：页面的写接口进本机服务，本机服务里需要对外分发的动作必须先建确认；
- **回检**：确认前调 `/api/lesson-plans/{id}/readiness`，成品不全（缺 .docx 或 .pptx）直接拦住（409 `readiness_blocked`），结构警示项转人工核对；
- **不采用模型自评置信度**：用可观测信号（成品件数、块完整度、警示条数）代替。

## 失败与降级

| 情况 | 行为 |
|---|---|
| 中心不可达 | 检索只搜个人资料并在页面说明"公共库暂不可用"；本机数据与生成照常；审计进队列 |
| 中心不可达且令牌过期 | 只能查本地数据；界面提示回校重登 |
| 断外网 | 检索可用；生成请求由网关返回明确错误（不静默降级） |
| 模型未配置 | `/api/config` 报 `configured=false`；网关返回 503 `llm_not_configured` |
| 本机服务未启动 | 桥接返回 502 `local_unreachable`；页面显示"本机服务未响应" |
| 课程包不合规 | 400 `lesson_plan_invalid`，消息直接给教师看 |
| 组合被上层补丁改坏 | `edu-guard` 改回必需行、写审计并告警，启动不因此失败 |

## 组合层

- `@deepseek-ai/dsh` 以精确版本作为 npm 依赖；profile `edu` 由 shipped `web` 模板派生，
  产品层是 `@edu-harness/bundle-education`（`dsh.bundle` 补丁层）；
- 补丁做四件事：覆盖人设、关闭官方账号/模型设置页、插入自有行（工具、桥接、面板、Office 技能、启动守卫）、
  固定启用基线（`edu-guard` 的 `required` 清单与补丁同一份事实）；
- `DSH_HOME`、教师工作区、本机数据固定在 `<产品>/data`；工作区可选绝对路径，存在 `<产品>/data/settings.json`；
- 升级动作与验证项见 `docs/upgrade-checklist.md`，记录在 `docs/upgrade-log.md`。

## 扩展方式

| 要加什么 | 加在哪 | 不要 |
|---|---|---|
| 新教学流程 | `packages/composition/skills/<name>/SKILL.md` + `scripts/check-skills.mjs` | 不要把流程写进系统提示词 |
| 新教学业务 | `services/workbench/app/domain/teaching/` + 迁移 + 页面 | 不要写进中心（中心不存业务数据） |
| 新公共资料能力 | `services/center/app/domain/knowledge/` | 不要把私有资料搬上中心 |
| 新模型可见工具 | `packages/composition/tools/index.js` | 不要 fork 上游源码 |
| 新页面 | `packages/client-education` | 不要把规则写进页面 |
| 新的学校级开关 | `services/center` 能力包 + 本机缓存 | 不要让教师端自行决定能力开关 |
