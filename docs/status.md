# 交付状态

> 目标形态：DSH 内核 + Tauri 壳 + 校内中心（[ADR-0013](adr/0013-fused-architecture.md)）。
> 本文件记录**已经实现并验证**的部分；未实现的一律进「已知缺口」。

## 形态

```
教师电脑                                   学校服务器（NAS）
DSH 运行时（钉版本 npm 包）                 校内中心 FastAPI + SQLite
 ├─ profile edu + bundle 补丁层              ├─ 账号与令牌
 ├─ 原生教育工具（进程内，12 个）             ├─ 公共库/校本库（向量+关键词）
 ├─ /edu 桥接（页面唯一入口，无令牌）         ├─ 模型网关（学校密钥）
 ├─ 客户端插件（9 个页面 + 侧栏）             ├─ 审计 / 事件 / 能力包
 └─ 本机服务 FastAPI + SQLite（127.0.0.1）    └─ 管理控制台 /admin
     ├─ 课程包 + 成品文件
     ├─ 作业 / 班级 / 学生 / 待办
     ├─ 个人知识库（FTS5）
     ├─ 确认中心（风险分档）
     └─ 本机审计 + 待上报队列
```

## 本轮完成

| 项 | 实现 | 证据 |
|---|---|---|
| 中心服务重构 | `services/cloud` → `services/center`，只保留身份、知识、网关、审计、事件、配置；单校部署、接口无学校编码；迁移 `0001..0004` 全新 | `services/center/tests` 通过；`app/main.py` 装配表 |
| 知识库（公共 + 校本） | 段落分块（600 字 / 80 字重叠）、embedding（内置哈希 / NAS 服务可切）、向量 + FTS5 关键词 RRF 融合、权限档 `public/school/restricted`、受控资料不进教师结果 | `tests/test_kb.py`：入库/命中/权限/重建索引/删除 |
| 知识层四库化 | 通用/校本/受控/教师自有四库；受控库按人授权（`kb_grants`，可过期、撤销即时失效）；检索先多取再按权限过滤；命中受控库按 `controlled` 处理 | `tests/test_kb.py` 6 个受控用例、`test_admin_console.py` 控制台授权 |
| 外部 RAG 接缝 | `KnowledgeBackend`：内置检索 / `EDU_KNOWLEDGE_URL` 外部实现（DeepTutor/LightRAG 等）；外部故障 502、不静默回退 | `tests/test_knowledge_backend.py` 5 个用例 |
| 教师投稿 | 迁移 `0007`：教师只能投稿（公共/校本），待审内容不参与检索；管理员批准后以管理员身份入库并进索引队列，驳回必须写原因；全程写审计 | `tests/test_submissions.py` 8 个用例 |`n| DeepTutor 索引同步 | 迁移 `0006`：`kb_index_jobs` 出站队列 + `indexed_checksum`/`external_ref`；写时入队、worker 导出 `<corpus>/<id>.md` 并执行重建命令、失败退避重试；检索过滤未索引文档；`GET /api/kb/index-status` | `tests/test_indexer.py` 5 个用例（入队/落盘/更新隐藏/删除/失败重试/状态） |
| 模型网关 | 教师令牌换学校密钥、模型名由配置写死、`x-edu-data-class: controlled` 直接拒绝、审计只记元数据 | `tests/test_llm_gateway.py`（含新增两项） |
| 审计双通道 | 本机全量审计 + `audit_outbox` 补报；中心 `POST /api/audit/events` 批量接收，保留 `occurred_at` | `tests/test_events_audit.py`、workbench `test_local.py` |
| 事件队列 | 中心排队、教师拉取、按教师回执；v1 不推送 | `tests/test_events_audit.py` |
| 能力包 | `required` 不可关（409）、学校级开关、`/api/config` 一次下发、本机缓存 | `tests/test_capabilities.py`、`test_config.py` |
| 本机数据服务 | `services/workbench`：身份/令牌缓存、设置、个人库、课程包与成品文件、确认中心、审计、事件、教学域（班级/课表/育人/作业/待办） | `services/workbench/tests` 通过 |
| 备课链路本地化 | 生成的文件登记到本机课程包（校验必须落在工作区内）、本机复制副本、页面直接下载；不再上传云端 | `test_local.py`：`attach → list → download` 字节一致 |
| 合并检索与权限合成 | `/api/knowledge/search` 合并个人 + 中心结果，`most_restrictive()` 与 `outbound_class()`；中心不可用明确降级 | `test_local.py`、`verify_e2e.py` |
| 确认中心 | 风险分档（high 逐条 + 勾选、medium/low 可批量、low 30 秒撤销）、批量拒绝高风险、页面与工具同一入口 | `test_local.py` 4 个分档用例 |
| 生成后回检 | `/readiness` 用可观测信号（成品件数、完整度、警示项）决定 ready / manual_review / needs_revision；成品不全时确认被 409 `readiness_blocked` 拦住，备课页禁用确认并显示缺什么 | `test_local.py`：`readiness` 与 `readiness_blocked` 用例 |
| 会议记录 | 本机 `meetings` 表（待办 JSON）、5 个端点、3 个原生工具、第 9 个页面（纪要全文/待办增删/新建）；审计只记元数据，纪要不进补报队列 | `tests/test_meetings.py` 9 个用例；`check-client-bundle` 9 页断言 |
| Skill 集 | 四份 `SKILL.md`（备课/作业讲评/班级育人/会议记录），组合层用 `edu-skills` 提供方挂载、`EDU_SKILLS_DIR` 注入；补齐 10 个原生工具（作业 5 + 班级育人 5），技能引用的 19 个工具全部存在 | `scripts/check-skills.mjs` 0 警告；`test_tool_contract.py` 8 个用例 |
| 双交付块 | `teacher/packaging/build-teacher.ps1` 产出绿色包（**739.4 MB / 70,264 文件**，VERSION 三方一致，`.ps1` 带 BOM 兼容 5.1）；`center/packaging/build-center.sh` 产出部署包（88K / 106 条目 + sha256，无秘密文件）；`center/deploy` 含 systemd 单元、安装/备份/升级脚本 | 5.1 下实跑教师包构建通过；`bash -n` 4/4；`install.sh --no-deps` 演练；`backup.sh` 实跑 |
| 桥接改造 | 只连本机服务、浏览器路径无令牌、`/edu/-/host`、`/edu/-/status`、工作区设置落 `data/settings.json` | `scripts/check-bridge.mjs` |
| 启动器 | 登录中心 → 拉起本机服务（复用已运行实例）→ 缓存令牌与身份 → 首次同步 → 启动 DSH；退出收掉本机服务 | `launch.mjs`；`verify_e2e.py` 用同一套环境变量 |
| 工具改造 | 12 个原生工具指向本机服务；`edu_attach_lesson_file` 只登记工作区内 .docx/.pptx；新增 `edu_request_confirmation` | `packages/composition/tools/index.js` |
| 页面 | 9 个页面各一个侧栏入口（新增「确认中心」「会议记录」）；检索标注 我的/公共/学校 并提示公共库不可用；备课页下载本机成品 | `scripts/check-client-bundle.mjs`、`scripts/check-contract.mjs` |
| 管理中心 | `/admin`：登录、总览、账号（建号/停用/重置/CSV 导入）、知识库（入库/删除/重建索引）、能力包开关、事件、审计；服务端渲染 + 同源校验 + 转义 | `tests/test_admin_console.py`（13 个用例） |
| 运维文档 | `services/center/README.md`、`services/workbench/README.md`、`docs/operations.md`、容器编排 | 本文件与 `docs/architecture.md` |
| 接口限流 | `/api/*` 按令牌或 IP 滑动窗口计数（默认 240/分钟，可关），超限 429 + `Retry-After`；健康检查与管理控制台放行 | `tests/test_ops.py` 3 个用例 |
| 审计保留期 | 启动清理一次 + 每 24 小时后台清理；`POST /api/audit/purge` 可手工触发；清理动作写 `audit.purged` | `tests/test_ops.py`：越界保留期、只删旧行、手工触发 |
| 外部事件入口 | `POST /api/ingest/events` + `x-edu-ingest-token` 共享口令，教务/作业系统可直接推事件；只能推事件，不能登录或读知识库 | `tests/test_ops.py` 4 个用例 |
| embedding 服务 | `services/embedding`：`POST /embed` 协议、哈希/句向量两种模式、维度一致性；配了模型缺依赖则启动即失败 | `services/embedding/tests`（7 个用例） |

## 领域对账

| 能力 | 位置 | 状态 |
|---|---|---|
| 账号、学校、审计 | 中心 | 已迁移（单校） |
| 备课（课程包、版本、确认、成品） | 本机 | 已迁移，成品文件本地化 |
| 作业与讲评 | 本机 | 已迁移（讲评稿生成改为草稿，不调模型） |
| 班级与课表 | 本机 | 已迁移 |
| 班级育人（名册/观察/跟进卡） | 本机 | 已迁移 |
| 待办 | 本机 | 已迁移 |
| 知识库 | 中心（公共/校本）+ 本机（个人） | 重新设计 |
| 家校沟通稿、学生画像 | — | 明确不做（ADR-0006） |
| 会议/录音卡、首页概览 | — | 丢弃（交接文档中的 v4.4 异步 Skill 未纳入） |

## 复现验证

```powershell
# 校内中心
cd services\center; .venv\Scripts\python -m pytest tests -q

# 本机服务
cd services\workbench; ..\center\.venv\Scripts\python -m pytest tests -q

# embedding 服务
cd services\embedding; ..\center\.venv\Scripts\python -m pytest tests -q

# 产品组合与页面
node scripts\check-bridge.mjs
node scripts\check-client-bundle.mjs
node packages\composition\launch.mjs --dump-config

# 端到端（真进程：中心 + 本机服务）
python scripts\verify_e2e.py
```


## 已知缺口

1. **Tauri 壳只到"能编译、能出安装包"**：Rust 1.99.1 已装（MSVC target，链接器用现有 VS BuildTools），
   `cargo check`/`cargo build` 通过，debug 窗口能打开，NSIS 安装包已产出
   （`教师工作台_0.1.0_x64-setup.exe`，1.84 MiB）。还没做：壳自己拉起 DSH 并在拿到带 token 的 URL 后导航、
   托盘/单实例/自动更新、签名、把 `dist/teacher` 作为资源合进安装包（ADR-0013 D2/D9）。
2. **权限粒度**：只有 `public/school/restricted` 三档，没有按教研组/角色的细粒度授权；
   受控资料目前只是"不返回给教师"。
3. **外发类动作的页面强制确认**：备课确认与工具发起已覆盖；作业外发、成绩导出还没有真实通道，
   页面也就没有接确认中心（接口与规则已就绪，缺的是分发动作本身）。
4. **教师换机不恢复**：按用户决定不做导出/导入；本机库是唯一副本，换机=重新开始。
5. **`packages/mcp-education`**：不再接入产品（ADR-0012 保留作第三方 MCP 参考实现），
   其指向的旧云端接口已不存在，不随产品分发。
6. **教师机 Python 依赖**：需要 Python 3.11+ 且能装 fastapi/uvicorn/httpx/python-docx/python-pptx；
   离线部署要预置 `<产品>/data/python` venv 或设 `EDU_LOCAL_PYTHON`。
7. **限流粒度**：中心只做"每令牌/IP 每分钟固定上限"，没有按接口分别配置；多副本部署前
   需要换成反代或 Redis 计数。
8. **审计导出**：管理控制台可查、可清理，但没有导出文件（CSV/PDF）功能。

## 2026-11-14 知识库两维模型（ADR-0016）

- 归属区 zone（public/school/class/controlled）× 访问级别 access_level（public/school/private/controlled）
- staging 暂存状态 + expires_at，默认不检索；class 区强制本地（cloud_allowed=false）
- evidence_role：constraint/reference/adaptation；module 画像限定可检索归属区
- 中心 132 测试（含 4 条 zone 测试）、本机 59 测试通过；云端已部署验证

## 2026-12-09 通知中心、我的待办与备课共创调整

### 前端 `packages/client-education/lib/client.js`

- **通知中心**：删掉“查看全部 →”“去处理 →”等额外入口，学校通知与我的待办各自只保留一个三角箭头展开/收起；通知保留未读高亮（新通知同样高亮）。
- **我的待办**：分类统一为 学校事务 / 班级事务 / 个人备忘录，去掉场景分组；保留待办区域的黑色边框；待办固定 14px 字号、24px 行距，区域内部滚动（默认约 5 行），支持拖拽排序并把顺序持久化到本机；个人备忘录里的待办文字与正文同字号。
- **共创/备课首页**：教材版本只保留在“默认设置”；班级选择改为“班级·学科”并随教师/班级联动学科；最近备课新增 全部/教案/课件 文件类型筛选；工作流、教案格式、教学风格的添加/移除保留在主区域内联展示，不放右键菜单。
- **新建备课**：文体由后端按课题自动识别，前端不再提供文体下拉；课型改为学科自适应（完整集合 新授/复习/习题/实验/写作/阅读，语文不含实验），切换学科时自动纠正不合法的已选课型。
- **逐节共创**：对话区保留 AI 标识、记录说明、时间戳与引用操作等原有对话内容；流程由 9 节收口为 7 节（1/2 自动环节不出现）；上部标题为“环节·问答”、下部为“环节（AI生成）”；去掉页面最右侧外层滚动条；生成正文过滤“待核对/待确认/感叹号”；去掉按钮点击后的全局解释性 toast，并补回生成成功烟花动效的触发函数。

> 2026-12-09 晚回滚：通知高亮、待办区域黑色边框、主区域内联的模板元素入口、对话区 AI 标识与完整对话内容，均恢复为改动前的表现；其余调整保留。

### 后端 `services/workbench/app/domain/teaching/lesson_cocreate*`

- 新增 `GET /api/lesson-cocreate/options?subject=`；`POST /api/lesson-cocreate` 接收并校验 `lesson_type`，按 学科+年级+课题 自动判定 `course_type` 并写 `course_type_auto`。
- 流程收口：`meta.flow_ids=[3,4,5,6,7,8,9]`、`meta.flow_total=7`；1/2 环节的回答、初稿、推进、跳过、定稿、编辑均返回 400 `section_auto`（sections 仍保留 11 项供生成教案）。
- 逐节问题改为模型网关动态生成：prompt 限定 学科/年级/课题/教材版本/当前环节/教师已答/课文原文（本机知识库检索），硬性禁止混入其他课文的人物、情节、地点、诗句与专有名词；模型不可用时回退通用模板题，不再含具体课文人物情节。
- 生成文案去噪：draft/preset/checks/docx 参考来源去掉 ⚠️待核对、待确认与感叹号。
- `list_lessons` 增加 `file_types`（教案/课件），供首页文件类型筛选用。

### 验证

- `node --check packages/client-education/lib/client.js`、`node scripts/check-client-bundle.mjs` 通过（校验脚本断言已同步到 7 节流程、通知高亮与待办边框、内联模板元素入口、对话区 AI 标识）。
- 本机服务备课共创定向测试 37 passed（含《观沧海》《伤仲永》《背影》串课回归）。
- 全量本机服务测试 177 passed / 6 failed；失败集中在作业模块（`test_homework_*`），对应源文件本次未改动，属既有失败。
## 2026-12-10 待办分类、文件类型与逐节共创细节

- **待办分类回滚**：不再统一成「学校事务 / 班级事务 / 个人备忘录」三组；恢复按重复/日期分组并把名字改为「日常待办 → 学校事务」「无日期待办 → 班级事务」。「个人备忘录」仍是下方日历区。
- **待办卡片**：直接沿用旧「日常待办 / 无日期待办」的左右场景卡布局（固定高度、卡片内滚动），卡片标题改为学校事务 / 班级事务；去掉卡片左侧彩色条带；旧的按重复/日期分组逻辑不再使用，改按待办来源归类（学校任务 → 学校事务，其余 → 班级事务）。
- **个人备忘录**：卡片固定且更紧凑（288px，日历保持原尺寸，靠收紧内边距略微抬高下沿）；当日待办白底、固定 14px/24px 行距、最多显示 4 条（超出内部滚动）；待办可拖拽排序，勾选完成后显示勾选态 + 删除线并自动沉底；输入框默认高度减半（占编辑区一半），随待办增多继续自适应压缩。
- **学校事务/班级事务卡片**：列表区最多显示 4 条，超出在卡片内滚动；完成后同样自动沉底。
- **通知中心整页**：隐藏最右侧外层滚动条（内容较多时仍可用滚轮滚动，只是不显示滚动条）。
- **作业中心卡片动效**：卡片动效统一为「资料中心 · 审核状态」卡片的跟随鼠标轻微摆动：`.edu-card` 与作业中心/备课共创卡片容器（`.hw-sheet`、`.hw-start`、`.hw-panel`、`.hw-rpt-card`、`.hw-destination-entry`、`.edu-cocreate-board` 等）共用同一套 `--edu-rx/--edu-ry` 鼠标倾斜（`perspective(900px) rotateX/rotateY + translateY(-1px)`），移出后回正；作业统计顶部一排指标卡（应交/已交/待批改/待确认/已确认/未交）也纳入同一套倾斜；所有页面不再单独实现悬停上浮。
- **会话区**：隐藏新建会话页的“日常”预设下拉（`.cubgiG_seat`），保留左侧工作区选择。
- **侧边栏**：激活项不再显示左侧竖条（展开/收起都不显示）；收起态红框只比展开态轻微加深（浅色主题 `rgba(215,16,25,.06)` 底 + `.12` 描边，深色主题 `.08` + `.22`），不再使用夸张重色。
- **侧边栏改名与会议待办分类**：侧边栏「备课共创」改名「备课中心」；会议记录的把勾选要点加入待办拆成两个按钮「将勾选加入学校事务」「将勾选加入班级事务」（另保留「手动输入」），加入时按分类写入待办类型（`school.meeting.action` / `class.meeting.action`，缺省仍为 `meeting.action`）。
- **暂时禁用三个入口**：「班级学情」恢复可用；「生成学情分析报告」「个体成绩诊断」「生成详细学情报告」按钮可点击但不给反应（不显示禁用态，文案不变）；备课共创对话区头部 AI 标识改为纯黑圆角方块、不再显示 AI 字样；备课共创的「开始备课」「生成教案 .docx/强制导出草稿」恢复原来的启用逻辑。最近备课的模板元素（工作流/教案格式/教学风格 + 移除）改为浅色描边胶囊、13px 加粗更显眼；侧边栏收起时激活项不再显示图标左侧竖线，激活红框背景与描边加深（展开状态保持原样，未改动）。
- **班级学情分析**：只保留「综合学情」「班级结构」「重点关注规模」三张卡片，其余统计、共性短板、维度表、结构分布、数据门禁与说明文字已删除；班级首页鼠标悬停学生时的悬浮小卡（学生姓名/座位/查看档案）已删除。
- **学情分析报告接入技能**：「生成详细学情报告」「生成学情分析报告」「个体成绩诊断」三条入口统一改为**静默后台生成**（`runPrompt`：后台会话提交提示词，创建后立即归档、不在会话区出现可见会话，不切页也不在自由问答里打开草稿；生成任务进度存在模块级存储里，切换页面再回来仍保留显示；生成期间插件页只显示进度条；完成后自动取消归档并打开该后台会话，由会话区**原生文件交付组件**展示生成的 Word 文档（不再自绘文件卡），可直接预览/用 WPS 打开），分别加载 `k12-student-analysis`（班级/个体）与 `score-diagnosis`（成绩诊断）技能；产物要求用 office-docx 生成 Word 并 `present`，以 DSH 原生交付文件卡片显示与交互，不再使用插件自建的报告下载/预览卡片。通知中心删除顶部「+ 新建待办」按钮（卡片上的 + 保留）。
- **学情展示**：学生抽屉「学情分析」页删除维度卡片行、维度说明行与 D6 风险行（只保留雷达图、目标分与生成报告）；概览页雷达图各维度文字放大到 13.5px（与「学习情况」正文字号一致）。
- **新建备课共创**：新增「文件类型」下拉（教案 / 幻灯片），随创建请求写入 meta.file_type；后端校验非法值返回 400 bad_file_type。
- **逐节共创工作区**：删除「只记录 AI 提问与教师回答」「记录中」「AI 先问再写；进入下一节后仍可返回修改」与「忽略并记录」按钮；AI 标识保留。
- **添加环节按钮**：不再写死宽高，改为与环节同高的正方形（aspect-ratio:1/1，高度随环节行）。
- **逐节问题不再兜底**：模型不可用或调用失败时返回 400 model_unavailable，提示「连接不到模型，请检查网络或校内中心后重试」；自定义环节的问题生成同样不回退。

### 验证

- node --check packages/client-education/lib/client.js、node scripts/check-client-bundle.mjs 通过。
- 本机服务备课共创定向测试 38 passed（新增文件类型、模型不可用报错用例）。
- 全量本机服务测试 178 passed / 6 failed（既有作业模块失败未变）。


## 2026-12-14 会议纪要文案调整

- **「手动输入」改名「添加摘要」**：该按钮本来就只新增摘要要点（展开「补充一个要点」输入行），不直接生成待办；名字与实际行为对齐，避免与旁边的「将勾选加入待办」混淆。
- **摘要要点右侧截止日期框**：未设日期时不再显示「无截止日期」，改为「添加截止日期」，与「添加摘要」同一套动作式措辞；已设日期时仍按中文写法显示。

### 验证

- node --check packages/client-education/lib/client.js、node scripts/check-client-bundle.mjs 通过。


## 2026-12-14 教室页底部栏与学情弹窗

- **班级选择移到底部栏**：从左上角移到「首页 / 成绩 / 排座」左侧，拼成一条并整体居中；班级与场次两个选择器统一用自绘浮层（向上展开）。
- **场次下拉不再被裁**：插件会把原生 select 统一换成 Combo，浮层向下展开会被窗口底部裁掉；改为自绘浮层向上展开。
- **班级学情分析弹窗居中**：内联样式把遮罩改成 position: static，破坏了 place-items: center，弹窗贴在左上角；改为沿用居中遮罩。

## 2026-12-14 合并 13 日演示包中的教师工作台改动

- **背景**：12 日晚至 13 日凌晨对教师工作台的修复直接改在了三套演示包目录（教师工作台-演示版-20261210 / 教师工作台-演示包-20261212 / 解压验证-20261213-02）里，源码仓库落后于演示包；按源码以加壳桌面形态启动后，这些改动全部丢失。本次把演示包版本合并回仓库。
- **通知中心个人备忘录**：添加待办恢复为选中日下方的虚线输入框 + 添加按钮；输入框在上、到期待办在下（按 order 固定顺序）。
- **作业中心**：去掉出题范围栏与「请填写出题范围」校验（为空时用作业名称兜底）。
- **设置页位置**：设置面板固定尺寸、margin:60px auto auto 198px、关闭过渡；外观分组在 DOM 变更时同步隐藏，不再打开时闪一下。
- **打印座位表**：打印弹窗被拦截时改用隐藏 iframe 直接打印，不再提示失败。
- **备课链路**：课件只交付 HTML（页数下限 6、重试 3 次、保留真实错误）；新增 /api/files/open-default、/api/files/reveal；bridge 把备课共创及生成类请求超时放宽到 900s 并在报错里带方法与耗时；报告/文件卡右键菜单与 HTML 课件改用默认浏览器打开；launch.mjs 把 DSH 输出写入 logs/dsh.log。
- 合并方式：演示包版 client.js 与 main 做三方合并（保留 PR #3 文案与 PR #12 教室页底部栏），bridge/launch/lesson_cocreate* 直接采用演示包版本。

### 验证

- node --check packages/client-education/lib/client.js、node scripts/check-client-bundle.mjs 通过。

## 2026-12-14 固化 GitHub Flow 协作流程

- 新增 docs/github-flow.md 作为唯一流程基准：短命主题分支、本地提交与自检、三枚口令（推分支 / 发起 PR / 合并）由维护者发令、推送后不改写历史、统一 merge commit 合并、紧急热修例外与红线。
- 新增 scripts/preflight.ps1：推送前本地跑与 CI 等价的四项静态检查，-WithTests 可连跑 workbench / center 的 pytest。
- CONTRIBUTING.md、docs/协作例程.md、AGENTS.md 同步对齐：合并方式统一 merge commit（不再提 squash），PR 节奏改为「一组改动一次推送与合并」，本地验证一节指向 preflight 脚本。

### 验证

- scripts\preflight.ps1 通过（node --check client.js、check-skills、check-client-bundle、check-contract）。

## 2026-12-15 GitHub Flow 流程加固：本地钩子、CI 按路径分诊、发布标签与预算

- 新增 `.githooks/pre-push` 与 `scripts/install-hooks.ps1`：`git config core.hooksPath .githooks` 后每次 push 自动跑四项静态检查（`--no-verify` 仅热修应急）。
- `.github/workflows/ci.yml` 增加 `changes` job：静态检查永远跑；`校内中心测试`、`本机服务测试` 仅在 PR 改动触及对应路径时运行，仅改文档的 PR 不再耗两份 windows 测试时间。
- docs/github-flow.md 增补 §12 发布与标签、§13 时间与 token 预算、自审例外、PR 规模建议，§10 补本地钩子与 CI 分诊两行；CONTRIBUTING.md、docs/协作例程.md、AGENTS.md 同步。

### 验证

- scripts\preflight.ps1 通过（PREFLIGHT OK）。
- .github/workflows/ci.yml 经 PyYAML 解析通过（jobs、needs、if 输出正确）；.githooks/pre-push 经 bash -n 与直接执行均通过（exit 0）。

## 2026-12-15 最近备课：手牌扇形卡牌

- 备课中心「最近备课」从列表改为手牌扇形：卡片底边中心落在同一条圆弧上（圆心在扇形下方，半径 2200px，每格 4.5°、最大 14°），越靠边倾斜越大并略微缩小，两侧卡片相互叠压；默认把中间那张卡对到视口中心。草稿排在最前（按更新时间倒序），已完成排在草稿之后（按更新时间倒序）；保留「全部 / 教案 / 课件」筛选。
- 单卡按扑克牌比例：200×280（宽高 1:1.4，卡槽 166px，卡片横向叠压 34px）；flex 容器显式禁止收缩，否则宽度会被挤到 178px、比例失真。
- 模板元素上移：工作流 / 教案格式 / 教学风格三个保存状态标签紧跟在「课题 + 年级·学科·时间」下方（间距 7px），不再压在右下角按钮上；右下角只留默认打开方式与编辑。
- 默认打开方式按钮显示**这台电脑上真正会用来打开它的那个程序的图标**：本机服务新增 GET /api/default-apps，按扩展名解析文件关联（HKCU FileExts 用户选择优先，其次 HKCR 默认），取该 ProgId 的 DefaultIcon / 打开命令找到可执行文件，从 exe 里抽出图标转成 PNG data URL 回给页面；实测本机 .docx → WPS.Docx.6（WPS 文字，wps.exe，红色 W 图标），.html → MSEdgeHTM（Microsoft Edge，msedge.exe，蓝色 swirl 图标）。取不到图标时回退到内联的浏览器/文档线框图标。
- 按钮提示语同步改成实际程序名（「用WPS 文字打开教案」/「用Microsoft Edge打开课件」）：用 data-edu-tip 直写，避免组件的 title→data-edu-tip 只写一次导致程序名到位后提示语仍是旧文案。
- 滑动沿弧线：焦点卡片的序号随滚动连续变化，卡片沿圆弧移动——靠近中间时抬升、越过中心后下沉，与扇形弧度一致（实测同一张卡随滚动 dx 177→0→-177、dy 814→796→814）；拖拽松手带惯性滑行（每帧衰减 0.945，低于 40px/s 停止后吸附到最近整格）；滚轮 / 触控板横滑同样沿弧线；左右边缘渐隐、不放箭头。
- 悬停：该卡被「抽起」——上抬、转正、放大，相邻两张各让位；不再弹大预览卡。
- 编辑：已完成卡片点「编辑」在卡片上就地展开面板——三个模板元素勾选（切换即调用 /archive-scope 保存，状态实时更新）、删除、返回；未完成草稿的按钮显示为「删除」，点击弹确认后删除记录与产物文件。
- 后端：新增 DELETE /api/lesson-cocreate/{lesson_id}（delete_lesson）删除记录并仅清理 documents/lesson-cocreate 下的产物文件；桥接白名单补 DELETE /api/lesson-cocreate/{id}；修正 NotFound 构造签名不接受 code 参数的历史问题。
- 桌面窗口不再被裁：备课页列容器 .edu-cocreate 原为 height:100% + overflow:hidden，扇形超出视口的下半段被直接裁掉（桌面窗口 1280×820 下容器高 728px、内容高 902px）；改为整列可滚动（隐藏滚动条），逐节共创（有看板布局）时仍保持固定列高与内部滚动；扇形上下留白也收紧（46px / 108px），整叠卡牌完整落在「最近备课」卡片内。
- 卡牌尺寸自适应 + 下限：不再写死，而是按「最近备课」这一段真正分到的宽高现算（宽 160~200px、保持扑克牌比例 1:1.4），标题/信息/模板元素字号用 clamp 随卡宽缩放；宽度有下限 160px，保证卡面内容（课题、信息、三个模板元素标签、右下两个按钮）不被压叠。
- 滚动改为沿弧形轨道的虚拟轨道：不再用原生横向滚动（原生平移与弧线位置互相拉扯，卡牌会来回跳跃），改为自维护的虚拟滚动量，卡片位置每帧由「焦点序号 → 圆心角 → 圆弧坐标」算出，卡底边始终指向虚拟圆心（底边方向 = 半径反向），拖拽/滚轮/惯性/吸附都只改这个量，因此滑动严格沿弧线、连贯无跳动。
- 列容器统一：备课中心原本对 .edu-body / .edu-cocreate 有一组专属参数（flex 列、overflow:hidden、固定列高、压缩内边距），与通知中心（走通用 .edu-body：flex:1、overflow:auto、padding 20/32/48、max-width 1280）不同；现改为备课中心也走通用参数，只有逐节共创（有看板布局）才保留固定列高与内部滚动——软件内各页的列容器参数一致。
- 备课中心一页显示完整：开始备课表单由固定三列改为 auto-fit 多列（课题跨两列）、行距与控件高度收紧（359px → 261px）；扇形高度按「页面可视下沿减去列内边距、页面下边距、卡片内边距与呼吸空间」现算，1280×860 默认尺寸下列溢出为 0、内容完整显示，上边距 46px、下边距 108px，列容器自身从不滚动（内容超出时由页面滚动）。
- 悬停动画改为「面片层」承担：卡牌的变换只负责弧线布局（每帧重算，不加过渡），抬起/转正/让位放在卡面这一层，用 transition transform .24s cubic-bezier(.22,1,.36,1) 做缓动，因此抬起落下的过程连贯、不与滚动位置打架。抬起幅度 14px、放大 1.04、邻居让位 8px。悬停不再弹出大预览卡（预览卡与其样式、状态一并移除）。
- 悬停命中范围收紧：改用「指针必须落在卡牌自身横向范围内（4px 容差）+ 取中心最近的一张」，不再按圆弧角度近似换算——边缘卡牌在指针还没指到时不会被判为悬停（实测指针在左端卡左侧 30px 与右端卡右侧 30px 处均为 0 张悬停，指针落在卡上才命中该卡）。
- 开始备课共创参数排布固定：表单改为固定 5 列（课题跨两列），两行都排满且顺序稳定（第一行 课题 | 班级与学科 | 课型 | 备课类型，第二行 课时 | 模式 | 教案格式 | 工作流来源 | 教学风格），课时不再被挤到第一行；窗口窄于 860px 时退回两列。列数不再随窗口宽度漂移。
- 悬停判定不再依赖 DOM 的 enter/leave：按指针在圆弧上的角度换算成焦点卡（指针在弧外则不悬停），卡牌抬起后指针不再落到别的卡上，因此不会在「抬起—落下」之间反复横跳；实测指针在卡牌上抖动 ±6px 连续 6 次，始终只有 1 张卡处于抬起状态。
- 弧线轨道居中对称：焦点改为「焦点序号」而非像素位移，尺寸自适应不再带动焦点漂移；可见卡牌以焦点为轴左右对称（实测 7 张：-414/-278/-139/0/140/278/414，中间卡偏移 0）。同时修掉两处实现缺陷：变换原本写在外层格子而非卡牌（旋转轴心不对），以及排队的动画帧捕获旧一轮渲染的闭包（用旧卡宽算位置，整体偏移 24px）——改为直接变换卡牌、尺寸走 ref 读取。
- 首帧测量的坑：布局未稳定时量到的可用高度偏小，尺寸会锁死在最小值；改为在下一帧再量一次，并让重新居中用新的卡宽。
- 实测：1280×860（桌面默认）列不裁剪（overflow:visible）、页面整体滚动，卡面 186×260（比例 1.4，介于上下限之间）；滚轮滚动时同一张卡的轨迹为 (cx,bottom) 479/296 → 379/318 → 224/364，即沿圆弧下行；拖拽松手有惯性并吸附到整格；逐节共创看板列高与内部滚动不受影响。

### 验证

- scripts\preflight.ps1 通过（node --check、check-skills、check-client-bundle、check-contract：98 条页面调用）。
- pytest services/workbench tests/test_lesson_cocreate.py 全过（含新增「删除记录并清理产物文件」用例）。
- 本地工作台实机（Edge/CDP）核对：1280×860 一页显示完整（列溢出 0、上下边距 46/108px）、1600×1000 与 1920×1080 同样完整并用满 200×280、1366×768 与 1024×700 空间不足时页面滚动而列容器不滚动，各档扇形均居中对称（中间卡偏移 0）；教案卡显示红色 WPS 图标、课件卡显示 Edge 图标，提示语对应实际程序名；卡面 200×280（比例 1.4）、模板元素紧贴信息行下方 7px 且与按钮无重叠、课件卡为浏览器图标 / 教案卡为文档图标、悬停预览浮在卡上方 26px、三档窗口尺寸下焦点卡偏移均为 0、整列可滚动且卡牌下沿不外溢、逐节共创看板与对话区布局不受影响。

## 2026-12-16 教案技能完整加载（去掉截断）

- **教案初稿 system 提示不再截断**：`lesson_cocreate._skill_text()` 去掉 `[:limit]` 字数截断；`lesson-plan-coach` 现完整加载 `SKILL.md` 与 `references/*.md` 全部 13 个参考文件（workflow、formal-lesson-plan、templates、qa-script、layered-guidance、yuwen-lesson-types、question-bank、word-output-spec、pattern-interface、knowledge-base、style-profile、sample-kongyiji、subject-adapters；后续新增的 `.md` 自动补入），`_lesson_draft_system()` 实测 42537 字符（原 7000 字符；截断时 `formal-lesson-plan.md` 完全未进入上下文）。课件提示同步去掉截断（`_courseware_system()` 21791 字符，references 清单未改）。
- **同课题 A/B（《背影》，八年级语文新授，同一组「2 问/节 × 7 节」教师回答，deepseek-flash，走真实 generate_draft + generate_docx 链路；关闭思考以免 1200 max_tokens 被思考占满）**：
  - A（旧版 7000 字截断）→ B（新版 42537 字完整技能）：system 提示 7000 → 42537 字符；单轮 10 次模型调用 prompt tokens 31457 → 188950；各节初稿合计 2546 → 2356 字，成稿 docx 2452 → 2548 字；check_lesson 两组均为 12/13 通过，均未过 C7（教学过程时间合计 ≠ 45：A 把全部环节揉进导入一行，B 输出 6 个环节但缺「机动 8 分钟」）。
  - 质量变化：B 的板书设计不再复述提示词，教学目标/重难点更贴「可观察动作 / 判断标准 / 依据」，教学环节拆成 6 段并保留教师时间（A 揉成 1 段）；但 B 仍残留过程话（「待时间表定稿后补入」「请以你手中的教材原文为准」）、Markdown 星号与【】标签，课标依据仍是占位句。结论：去掉截断只带来局部改善，主要瓶颈在 `_ai_draft` 的「2–4 段短初稿 / max_tokens=1200」提示、教学过程格式解析与模板机械填充。
  - 原始链路（未关思考）复测：A 丢 2 节（6、8）、B 丢 2 节（3、9）模型空回复（思考占满 1200 tokens，`_ai_draft` 静默回退到确定性 `_draft_blocks`），后续需提高输出预算与重试。
- 新增 `services/workbench/tests/test_lesson_skill_loading.py`（完整 references、无截断、legacy 开关 3 个用例）；`docs/skills.md` 同步更新加载说明。

### 验证

- `pytest -q`（services/workbench）：490 个用例全部通过（退出码 0）。
- `scripts\preflight.ps1 -WithTests`：node --check、check-skills（10/10）、check-client-bundle、check-contract（99 条页面调用）、workbench pytest 通过；center pytest 未通过：workbench venv 缺 `cryptography`（本机依赖环境问题，与本次改动无关）。
- 临时 A/B 产物：`E:\MSfuture\edu-harness-src\tmp\lesson-ab-20261216-224503\`（A/B docx、文本与 report.json）。

## 2026-12-16 备课生成链路 P0/P1 修复

### 教案 P0
- **初稿提示重写（`_ai_draft`）**：注入全部课前预设与知识库材料（`_question_material` 提到 5 条×600 字、最多 3000 字）；按节给出两段/结构要求并明确「教师对本节的回答是本节唯一依据，逐条写进正文，不得改写成通用套话」；去掉「2–4 段短初稿、每段不超过三行」；`max_tokens` 1200→4000；`_llm_text` 大输出（max_tokens≥3000）超时 90→240 秒；空回复/异常重试 1 次。
- **教学过程结构化**：新增 `_ai_process_blocks()` 用 JSON 数组约束生成（`name/minutes/activity`），保留教师回答里全部环节名与分钟数；JSON 失败回退 `_split_process_text()` 逐行解析；`_segment_name` 去掉「一、」「第 1 步」这类序号。
- **清洗（`_clean_formal_text`）**：去 Markdown 星号/标题/`【标签】`行；含「待核对/待补/请以你手中的教材原文为准」等写作过程提示的句子整句删除，不再静默替换成中性空话。
- **门禁与体检**：`generate_draft` 对第 4、6 节要求全部问题已回答才生成初稿；第 4 节回答只含「理解/体会/掌握/培养/激发/感受/了解」且无可观察动词时打回 `answer_needs_observable`；`check_lesson` C2 改为比例/数量正则（至少/八成/七成/六成/半数/百分之/N%），C9 改看渲染文本，新增 C10「课标依据有具体内容」。
- **兜底修复（`_fill_missing_drafts`）**：只补 3–9 节与自定义环节，注入技能规范与预设/材料，结果写入 `draft.blocks`；修复以 `draft.text` 判空导致已有 `blocks` 被误判缺失、全部被兜底稿覆盖的缺陷（本次复测实测触发并修复）；第 2 节课标依据改用课前预设 `standard` + `unit_element`，第 11 节按实际预设生成参考来源。

### 共创问答 P1-B
- `_question_generation_prompt` 注入全部课前预设、课型、文章类型、课型专属底线与更大知识库材料；标准模式每节固定 2 题（`_question_count`），指导层级只改选项展开详略（L4 不给选项），不再因层级减少必答数。

### 课件 P0-C / P1-A
- `_courseware_system()` 完整加载 `primary-html-courseware` 正文 + `references/*.md` 全部 9 个参考文件 + 范例节选（5000 字），共 50504 字符；系统提示与 `_slides_valid` 对齐 build/qa 规则（10 种版式、按 kind 页数区间、每页必填 `data-title/data-duration/data-layout/data-notes`、禁 `<script>`/`onclick`、允许 `<style>`）。
- `_courseware_prompt` 给出课型 kind、学段、课时、课前预设、全部节稿（不再 600 字截断）、`PRESET:` 行与构建约束（总时长、相邻版式不重复、过程演示数量、学段字数、图示/互动）；新增 `_courseware_kind/_courseware_stage/_default_courseware_preset/_parse_courseware_output`，模型选风格包（解析不到按学科默认）。
- `_build_courseware()` 走技能脚本流水线：`build_deck.py` → `qa_deck.py` → `qa_render.py`（找不到 Edge 跳过），失败把脚本报错反馈给模型重试（最多 4 次）；`_normalize_courseware_durations()` 把每页 `data-duration` 归一化到课型总时长区间/课时（每页 1–9 整数）；`generate_courseware()` 先清旧产物，成功后 `_export_courseware_pptx()` 输出 HTML + PPTX 双件（`kind=pptx`，保留 `html_path/pptx_path/preset/kind_detail/stage`），导出失败降级 HTML 并把原因写入 `pptx_note`；`_pptx_matches_html` 页数校验允许导出脚本追加的答案页/拆帧（PPTX 页数 ≥ HTML 页数）。

### 验证

- `pytest -q`（services/workbench）：502 个用例全部通过（退出码 0）。
- `scripts\preflight.ps1 -WithTests`：静态四项与 workbench pytest 通过；center pytest 仍因 workbench venv 缺 `cryptography` 未通过（本机依赖环境问题，与本次改动无关）。
- **教案真实复测**（《背影》，同课题/同回答/同模型 deepseek-flash，关闭思考；`tmp\lesson-p0-ab-20261216-231309`）：7 次模型调用、0 重试、21.4 秒；初稿合计 2375 字、成稿 docx 2612 字；`check_lesson` M1–M4 + C1–C10 全部通过（修复前 C7 失败）；教学过程 7 行「导入 3 / 独处 8 / 对话 6 / 公开 8 / 追问深化 8 / 收束 4 / 机动 8 = 45 分钟」；正文保留「攀、缩、倾」「藤野先生」「46 人 6 组」「至少八成」等教师回答要点，课标依据由 preset 生成不再占位，参考来源按实际预设生成。
- **课件真实复测**（`tmp\courseware-retest-20261216-232204`）：3 次调用 46.5 秒；`preset=editorial`、`kind=lesson`、`stage=high`；`build_deck`/`qa_deck`/`qa_render`/`export_pptx` 全部通过，产出 HTML 67.8 KB（60.2 K 字符；14 页、10 种版式、讲稿均值 57 字、5 个互动按钮）+ PPTX 2.1 MB（`kind=pptx` 两件交付）；模型偶发超总时长/单页字数时由脚本拦截反馈重试，总时长再由归一化兜底。

## 2026-12-17 模型只返回思考块时的空正文回退

- `_llm_text()` 在 Anthropic 兼容端点收到 200 但只有 `thinking` 块、没有 `text` 正文时（推理模型思考占满 `max_tokens`，课件 8k 输出常见），自动带 `"thinking": {"type": "disabled"}` 重试一次；仍为空才抛「模型没有返回内容」；HTTP 错误带状态码与原因，不再被统称为连接不到模型。
- 本机中心配置：补齐 gitignored 的 `services/center/.env`（指向本地 DeepSeek Anthropic 兼容端点），`/api/health` 的 `model_configured` 为 true；工作台重启后使用最新代码。
- 复测：用 50511 字符的 `_courseware_system()` 在 `max_tokens=40` 下实机调用 `_llm_text()` 返回 OK（思考空回复后重试成功）；本机 `POST /api/lesson-cocreate` 返回 200 并生成 2 个问题，测试备课已删除；新增 `_llm_text` 思考回退与双空报错 2 个单元测试；workbench `pytest -q` 全部通过。

## 2026-12-17 模型调用默认关闭思考；课标依据占位清理

- `_llm_text()` 默认请求体带 `"thinking": {"type": "disabled"}`，网关返回 400/422 时自动退回不带该字段的请求；解决 DeepSeek 思考块占满 `max_tokens` 导致空正文和半句截断。
- 清理课标依据占位默认值：`DEFAULT_PRESETS["standard"]` 置空，`_preset_summary`/`_section_content` 忽略含「本课对应的课标条目与出处」的占位值并去掉重复「课标依据：」前缀。
- 桌面端实测：在本机桌面客户端（备课中心）以《秋天的怀念》七年级语文新授完成 7 节问答与初稿，生成 `《秋天的怀念》教案.docx`（约 2.4 K 字）与 `《秋天的怀念》课件.html`（12 页、10 种版式、讲稿均值 67 字）+ `《秋天的怀念》课件.pptx`（1.2 MB，preset=paper、kind=lesson、stage=high）；文件在 `dist/teacher/data/documents/lesson-cocreate/`。技能加载：教案 `_lesson_draft_system()` 42537 字符（13 个 references），课件 `_courseware_system()` 50511 字符（9 个 references + 范例节选）。
- 验证：`pytest -q`（services/workbench）506 个用例全部通过；桌面端 8800/8811/3080 在线。

## 2026-12-17 教案导出保持模板版式（不新增标题）

- `word-output-spec.md` 的 Word 版式只有整份教案表格，默认模板 `default-lesson-template.docx` 没有任何段落（无标题段）。原 `_clear_template_body()` 在模板无标题时会凭空插入 `Title` 样式的「《课题》教学设计」段落（Word Title 样式自带下划线横线），与模板不一致；现改为只沿用模板自身已有的标题段，模板没有标题时不新增标题/副标题，强制导出的复核提示改为插入正文最前面。
- 重导出桌面端教案《秋天的怀念》：docx 无段落（paragraphs 为空）、正文第一个元素是模板表格（1 张表），去掉了「《秋天的怀念》教学设计」大标题及横线。
- 测试更新：`test_generated_lesson_plan_keeps_template_without_added_title` 断言正文以表格开头且无 Title 段落；用户模板自带标题时仍替换为《新课》教学设计（原模板替换用例保留）。`pytest -q` 全过。
- 技能适用范围核对：`lesson-plan-coach` 面向初中语文（其他学段学科走 `subject-adapters.md` 适配层），`primary-html-courseware` 面向小学全学科 HTML 课件；`courseware-coach` 是初中语文 .pptx 课件技能但当前未接入运行链路。

## 2026-12-17 小学学段教案链路（按备课参数自动切换）

- 新增独立技能 `primary-lesson-plan-coach`（`packages/composition/skills/primary-lesson-plan-coach/`，`SKILL.md` + 14 个 `references/*.md`，约 9.3 千字符；`scripts/check-skills.mjs` 的 `SKILLS` 登记，走七小节校验）：面向小学 1–6 年级全学科，按低（1–2）/中（3–4）/高（5–6）年级给分轮问答与目标/评价/过程/板书/作业要求；一二年级不布置书面作业、三至六年级作业≤20 分钟；Word 输出延续「模板无标题段时不新增标题」。
- 工作台按备课参数自动选链路（`lesson_cocreate.py`）：`_lesson_stage()` 由年级/班级名判定学段（一~二年级 primary_low、三~四年级 primary_mid、五~六年级 primary_high、七八九年级 junior、高中 senior，未注明默认 junior）；`_lesson_skill_name()` 小学返回 `primary-lesson-plan-coach`，其余返回 `lesson-plan-coach`；`_create_lesson` 把 `stage` 与 `lesson_skill` 写入 meta；`_lesson_draft_system()` / `_fill_missing_drafts` / `_ai_draft` / `_ai_process_blocks` 按学段取技能，小学技能目录缺失时自动回退 `lesson-plan-coach`；`_lesson_skill_reference_files()` 只加载实际存在的 references。
- 小学课型与问答：`PRIMARY_COURSE_TYPES`（拼音、识字写字、字词积累、古诗词、文言文启蒙、阅读、习作与写话、口语交际、整本书阅读、综合性学习、单元复习、试卷讲评）及各自底线/关键词；`_guess_course_type` / `_detect_course_type` 增加小学分支；`_question_generation_prompt` 带学段标签、学段要求与小学课型底线，`OBSERVABLE` 增加认读/拼读/书写/背诵/指出/标出/圈画/描红/书空/读准；`check_lesson` C8 按学段使用对应关键词与底线。
- 接口：`GET /api/lesson-cocreate/options?grade=` 返回按学段计算的 `course_types` 与 `stage`、`lesson_skill`；不传 `grade` 保持原初中列表。
- 学段识别边界：班级年级是教师自由输入，`_lesson_stage()` 补识别「3年级」「三」「三（2）班」「小学3年级（2）班」等写法，初/高中前缀优先（「初三年级」「高三年级」「初一年级」不落到小学）；`create_lesson` 在 grade 为空且班级为小学时从班级名推导年级（不再写死八年级）。新增对应参数化用例与建课用例。
- 默认预设清理：`DEFAULT_PRESETS` 去掉初中化的具体猜测值（`unit_element`「通过细节把握人物」、`unit`「第三单元」、`class_size`「46 人 / 6 组」、`materials`「课本、学习单」），不再把错误单元要素/班额写进问答与初稿；问答提示补充「同一课型底线只问一次」，避免每题重复同一措辞；补回归断言。
- 验证：新增 `services/workbench/tests/test_primary_lesson_skill.py`；`pytest -q`（services/workbench）530 个用例全部通过；`node scripts/check-skills.mjs` 通过（11/11 技能）；`docs/skills.md` 同步补充小学链路与学段自动选择说明。
- 实机验证（8811 工作台 + 8800 中心真实模型，三年级语文《秋天的雨》，40 分钟）：建课自动得到 `stage=primary_mid`、`lesson_skill=primary-lesson-plan-coach`、`course_type=阅读`（自动判定）；7 节问答与初稿 AI 全部成功（教学过程 6 个环节合计 40 分钟）；`check_lesson` 的 M1–M4 均通过，C1–C4、C7、C8、C9 通过（C5/C6/C10 未过是脚本回答没写「不教什么」「三套预案」与未填课标依据预设，不影响导出）；非强制导出《秋天的雨》教案.docx（32474 bytes，1 张表格，无标题段，模板版式保持）。清预设后重启复验：建课预设 `unit/unit_element/class_size/materials/standard` 均为「未填写」，首节提问不再出现「通过细节把握人物」。验证后已通过接口删除测试备课及产物。

## 2026-12-17 逐节共创进入下一节不再跳到第二题

- 现象：生成初稿后点「进入下一节」，有时直接显示第 2/2 题，需手动点「上一题」才能回到第 1 题。
- 原因：`questionCursor` 只按环节 id 记录题号，换课、进入下一节或切换环节时都没有清空，上一节课或上次访问留下的题号被带到下一节；同时答题后的自动跳题用 `selected` 闭包作键，存在与当前环节错位的可能。
- 修复（`packages/client-education/lib/client.js`）：`answer()` 显式传入环节 id 并只推进该节题号；新增 `selectSection()` / `resetQuestionCursor()`，推进、跳过、添加或切换环节时清掉目标环节的残留题号；载入和新建备课时清空全部题号，进入任一节从第 1 题开始显示。
- 验证：`node --check packages\client-education\lib\client.js` 通过；`scripts\preflight.ps1` 通过（PREFLIGHT OK）。未做桌面端逐题点击复测。

## 2026-12-18 教案核心素养/评价关注点与课件图示互动修复

### 归因（技能本身 vs 工作台链路）

- 「对应核心素养」空白：技能 `word-output-spec` 有该行与「☑ 文字」格式，但没写维度来源；工作台 `_TEMPLATE_SECTION_ALIASES` 无「核心素养」别名、`_value_for_basic_label` 无该分支，且 `_clean_formal_text` 的 emoji 清理会误删 ☑/□，导致导出必空白。判为工作台链路缺陷为主，技能规则不够明确为辅。
- 多个环节「评价关注点」空白 / 单元格被拉长：技能要求每个教学环节有简洁评价关注点；工作台把独立的「评价设计」两段按行号整段塞进教学过程前两行，后面行空白，且长文把窄列撑高。判为工作台链路缺陷。
- 课件背景/图示与互动：技能已明确规定互动五件套、互动频率（每 2–3 页 1 次）和「图示必须服务内容、禁止装饰性色块」；但工作台提示只要求「至少 2 页带课堂动作」且鼓励 `.obj` 充当视觉锚点，`_slides_valid` 不校验互动，`qa_deck` 仅 WARN 不阻断，导致 12 页课件只有 1 页计时器互动、封面/情境页用无文字渐变圆冒充「菊花/秋天」。判为工作台链路缺陷。

### 修复

- 教案（`lesson_cocreate.py`）：
  - 核心素养：新增学科核心素养维度表（语文为文化自信/语言运用/思维能力/审美创造）与 `_core_literacy_from_llm` / `_normalize_core_literacy` / `_core_literacy_fallback`（模型优先，失败按目标关键词兜底），导出按技能格式写「☑ 维度　□ 维度」；`_clean_formal_text` 清理 emoji 时保留 ☑/☐/□/✓/✔。
  - 评价关注点：`_ai_process_blocks` 增加 `evaluation` 字段（每环节 1 句、≤24 字）；旧文字里的「评价方式为…」「评价：…」由 `_split_activity_evaluation` 拆出且不吞掉「时间紧/全班卡住」等预案；`_short_eval_focus` 按引号外句读/连接词压缩，`_exit_focus` 把出口题压短并入最后一行；`_process_segments` 携带 `evaluation` 写入第三列，不再按行号灌入整段评价设计。
- 课件（`lesson_cocreate.py`）：
  - 风格包：新增 `_courseware_preset_choices` 按技能 design-systems 与学段给适用列表（低年级不用 editorial/noir，高年级不用 bloom；语文现代文 editorial/paper、写作 picturebook、数学 studio、科学 nature 等），模型只能从列表内选，否则用默认。
  - 输出要求重写为逐条硬约束：页数、每页属性、唯一 `.bd` 版式与 data-layout 一致、相邻版式不同、正文按学段上限、讲稿 40–120 字、data-timeline 数量、互动页数与至少两种含 data-pick/data-toggle、图示必须服务内容、禁止无文字渐变圆/.obj 冒充景物、先列页面清单核对。
  - 校验：新增 `_courseware_interaction_issues`（互动页密度按每 4 页至少 1 页兜底、至少 2 种互动、必须有 toggle/pick）与 `_courseware_precheck_issues`（把字数/标题/讲稿/版式/过程演示/互动等常见构建错误合并为一次反馈）；构建重试 6 次，只附最新失败原因与修正提示，失败信息保留最近 3 次历史。
- 技能文档补充（未改七小节结构）：`primary-lesson-plan-coach` 的 `word-output-spec.md` / `formal-lesson-plan.md` 补对应核心素养勾选规则与每环节一句评价关注点；`lesson-plan-coach/references/word-output-spec.md`（外部技能）第 7 条补语文四项勾选与未落实写 □，新增第 8 条评价关注点每行一句。

### 验证

- `pytest -q`（services/workbench）：537 passed；`scripts\preflight.ps1`：PREFLIGHT OK（check-skills 11/11、check-contract 99 条页面调用）。
- 真实重导《秋天的怀念》教案（lsn_ccb5…）：对应核心素养 = `□ 文化自信　☑ 语言运用　☑ 思维能力　☑ 审美创造`；7 个教学环节的评价关注点均非空、前 6 行 18–28 字、最后一行（含短出口题）39 字；活动列 25–50 字，不再空白或整段撑高。
- 临时三年级《秋天的雨》课件实跑成功：13–15 页、互动 5 页（toggle/pick）、HTML+PPTX 导出成功、无装饰 `.obj`（验证后已删除测试备课）。
- 真实重生成《秋天的怀念》课件（lsn_eca4…）：`preset=editorial`、`stage=high`、`kind=lesson`；12 页内容页中互动 4 页（timer/roll_call/pick/toggle 四种），过程演示 2 页，无 `.obj`，HTML+PPTX 导出成功。

## 2026-12-18 教案内容量写足与课件主题背景插画

### 技能对内容量的要求（复查）

- `lesson-plan-coach` 与 `primary-lesson-plan-coach` 都没有硬性总字数要求；要求的是各模块内容要素写足：教学目标分条编号（行为动词+学习内容+达成程度）并标注素养维度；重难点写确定依据与突破策略；教学过程写清师生活动、关键活动的观察判断与典型错误追问/支架；评价设计含形成性「目标编号 ↔ 评价任务」对照与 2–3 题附参考答案的当堂检测；板书写结构、教师写什么与学生补写什么；作业分三层、标时长、写反馈。
- 内容偏少的原因在工作台提示自加的限制：`_ai_draft` 写了「只分两段」「总字数 250–500 / 200–450 字」，`_ai_process_blocks` 写「activity 1–2 句」，`_fill_missing_drafts` 写「120–300 字」及截断重试「每节 1–2 句」；同时漏掉目标编号/素养标注、评价 2–3 题附答案、板书与作业细节等要素。属工作台链路问题；技能侧补了「按要素写足、不压成提纲、不得为凑篇幅编造内容或新增环节」的说明。

### 修复

- 教案（`lesson_cocreate.py`）：`_ai_draft` 各节写作要求改为按模块要素写足（字数放开到 300–800 区间：教材学情 400–750、目标 300–600 且 1./2./3. 分条+句末括号素养维度、重难点 300–550 含确定依据与突破策略、评价设计 350–650 含形成性对照+终结性 2–3 题附参考答案+证据收集、板书 250–450、作业 300–550 三层+时长+反馈、自定义 350–800）；`_ai_process_blocks` 的 activity 要求 3–5 句并含分层任务或典型错误追问/支架，evaluation 仍保持 ≤24 字；`max_tokens` 4000→5000；`_fill_missing_drafts` 改为每节 300–600 字按要素补足，截断重试改为保留要素、压缩重复；`_exit_focus` 优先从含「出口题/当堂检测/终结性」的段落取短句。
- 课件主题背景：`primary-html-courseware` 新增离线主题背景层：`assets/motifs/*.svg`（autumn/rain/blossom/moon/ink/grid/forest/books/waves/stars，单色矢量，按风格包主色 `--pri` 蒙版着色）；`assets/shell.html` 增加 `data-motif` 与 `{{MOTIF_CSS}}`；`assets/kit.css` 增加 `#stage::before` 底图层（默认 0.10 不透明度、`.sl { z-index: 1 }` 内容在上）；`scripts/build_deck.py` 增加 `--motif` 参数并注入 SVG base64 CSS；新增 `references/backgrounds.md`。工作台 `_courseware_motif(meta)` 按学科与课题关键词确定性选主题（秋天/怀念→autumn，雨→rain，静夜/月→moon，古诗词/文言/历史→ink，数学/信息→grid，科学→forest，英语/阅读→books 等），构建参数带 `--motif`，输出记录 `motif`；提示说明背景由系统自动铺、页面不写背景/图片。

### 验证

- `pytest -q`（services/workbench）：538 passed；`scripts\preflight.ps1`：PREFLIGHT OK。
- 真实临时七年级语文《秋天的怀念》初稿（验证后已删除测试记录）：各节初稿 360–784 字（教材学情 599、目标 360 为 3 条编号目标并标素养维度、重难点 632、教学过程 699、评价设计 784 含形成性对照与当堂检测、板书 478、作业 412）；渲染 Word 后教学目标 3 条编号+素养标注，教学过程每行活动 81–97 字、评价关注点 11–14 字。
- 课件 12 页合成片段加 `--motif autumn` 构建：build_deck 通过，qa_deck 0 ERROR，产物含 `data-motif="autumn"`、`--bg-motif` base64 与 `#stage::before`；Edge 1280×720 截图可见淡秋叶/风线底纹且文字清晰。
- 真实重生成《秋天的怀念》课件（lsn_eca4…）：`preset=editorial`、`motif=autumn`、`stage=high`、`kind=lesson`；HTML 含 `data-motif="autumn"` 与 `--bg-motif`；互动 8 页（toggle/pick/timer 三类）、过程演示 2 页；HTML+PPTX 导出成功。

## 2026-12-18 生成限制按技能对齐（撤掉工作台自加限制）

按「硬性限制全部遵循 skill；skill 没有限制的，工作台不擅自限制生成内容」复查并调整：

- 教案撤掉的限制：`_ai_draft` 各节总字数区间（300–800 / 400–750 / 300–600 等）、「只分两段」「不要编号」等非模板必要写法限制（仅保留模板拆行所需的「内容分析/学情分析两部分」「重点/难点两部分」）；`_ai_process_blocks` 的 activity「3–5 句」与 evaluation「≤24 字」及 120 字截断；`_fill_missing_drafts`「每节 300–600 字」与截断重试的篇幅压缩；教学目标「2–3 条」只保留小学技能规定的低 1–2 / 中高 2–3，初中按技能写 1..n 条；核心素养勾选「2–3 项」与小学逐条标素养维度的要求（初中 formal 要求标注时才标）；技能文档里此前写入的「约 40 字内 / 1–2 句 / 2–3 项」数值限制同步删除。
- 问答撤掉的限制：去掉工作台自加的「至少 1 个落到课型底线」「同一课型底线只问一次」等提示限制。
- 课件撤掉的限制：去掉 `_courseware_interaction_issues` 硬门槛（skill 只规定互动五件套与学段频率建议，`qa_deck` 对互动少只 WARN 不拦截；提示改为按 skill 五件套、学段互动频率与练习页答案揭示要求引导）；风格包只保留 `design-systems` 的学段避开规则（低年级避开 editorial/noir、高年级避开 bloom），不再按学科缩小可选范围；页数提示改回技能课型区间（新授 8–26、常用 14–18、约 16 页）。
- 仍保留（来自技能脚本/模板/技能正文）：`build_deck.py`/`qa_deck.py` 的页数/时长/版式白名单/相邻版式不同/标题与正文上限（高年级正文按 `qa_deck` 80 字）/讲稿≥30 字/过程演示数量/唯一 `.bd` 版式与 data-layout 一致/离线无 script 与外链图片；初稿分内容分析/学情分析与重点/难点便于模板拆行；技能要求的编号、初中目标素养标注、初中 2–3 题检测等。
- 工作台仍保留、待用户判断的额外规则：每节固定 2 题（快速模式 1 题）的问答数量；`_exit_focus` 截取首分句（≤34 字）把出口题并入最后一行评价关注点；过程环节保留教师回答里的环节名与分钟数；课件生成最多 6 次重试；课件主题背景由工作台按课题自动选择（非模型自选）。

验证：`pytest -q`（services/workbench）537 passed；`scripts\preflight.ps1`：PREFLIGHT OK。

## 2026-12-18 题量由模型按难度决定；课件背景每次独立生成

- 问答题量：按用户确认，去掉工作台固定的「标准模式每节 2 题 / quick 1 题」与解析层 `[:3]` 截断；`_question_generation_prompt` 改为说明「问题数量由你根据本节内容的难度与教学重要性自行决定（简单环节可少问，关键或难点环节可多问），不要为凑数拆题，也不要把多个独立问题塞进一条」，`_parse_question_specs` / `_questions_from_specs` 不再截断题数；`_llm_question_specs` 输出预算 900→1600；`_question_count` 函数删除。
- 其余待确认项按用户要求保持现状：`_exit_focus` 仍把出口题压成首分句短摘要并入最后一行评价关注点；教学过程仍保留教师回答里的环节名与分钟数；课件互动质量只做提示引导，不重新加硬门槛。
- 课件主题背景改为每次独立生成，不再从固定素材库挑选：删除 `primary-html-courseware/assets/motifs/*.svg` 固定素材库与工作台 `_courseware_motif` 固定映射；`scripts/build_deck.py` 的 `--motif` 改为 `--bg-svg <文件>`，读取本课生成的背景 SVG 内联为 `--bg-motif` 并写 `data-motif="custom"`；`references/backgrounds.md` 同步改为独立生成规范。
- 工作台新增 `_valid_courseware_bg_svg`（校验 `viewBox 0 0 1280 720`、禁止 `<style>/<script>/<text>/<foreignObject>/<image>/外链/事件属性` 等）、`_courseware_bg_prompt`、`_courseware_bg_from_model`（每次生成课件时调用模型独立创作 1280×720 单色主题背景 SVG，非法最多重试一次，仍失败则用 `_fallback_bg_svg` 按当次随机种子生成新的边缘构图作保底，每次不同不复用模板）；输出记录 `bg_source`（ai / fallback）。
- 验证：实机调用背景生成两次均 `source=ai`、合法且两张不同（4288 / 5213 字符）；真实重新生成《秋天的怀念》课件 `preset=editorial`、`stage=high`、`kind=lesson`、`bg_source=ai`，HTML 含 `data-motif="custom"`、`--bg-motif` 与 `#stage::before`，PPTX 导出成功；新增题量动态测试（模型返回 4 题时保留 4 题）与背景校验/独立生成测试。
- `pytest -q`（services/workbench）：538 passed；`scripts\preflight.ps1`：PREFLIGHT OK。

## 2026-12-18 登录界面三层重做与启动动画衔接

- 登录页改为三层结构：底层沿用主界面银灰画布（顶栏 64px，右上角仅最小化/最大化/关闭三个按钮，移除左侧品牌）；中层为四周内缩白色圆角面板（顶部 64px、其余 8px，圆角 32px）；上层登录卡居中，保留品牌、副标题、账号/口令、记住账号与登录按钮；登录页与启动动画移除 `#D71019` 正红，改为中性黑白灰。
- 本地 8812 服务新增 `/dsh-startup/splash.css`、`/dsh-startup/splash.js` 与 `/dsh-startup/asset/*` 路由，页面生成拆到 `packages/composition/login-pages.mjs`；登录提交改为 fetch 后立即 `replay()` 播放 `dsh-startup-screen` 启动动画，同时后台连接中心、工作台与 DSH。
- 删除「正在启动工作台…」等待页；`/` 在会话恢复场景直接渲染启动动画页。`splash.js` 在终幕与 `.dsu-handoff` 之间加入 `window.__DSH_STARTUP_HOLD__` / `API.release()` 门闩：服务未就绪时停在终幕，就绪后再淡出；跳过或兜底请求时显示中性等待层；动画播完且服务就绪才跳转。
- 进入主界面不重复播放：跳转地址追加 `#edu_splash=played`（hash 可穿过 DSH token 303 重定向），`dsh-startup-screen` 的 bootstrap 识别该标记并跳过启动动画、同时写入已播标记；登录失败（含中心不可达/口令错误）回到登录表单并显示错误，可重试。
- 验证：无头 Edge 1280×860 实测登录页三层视觉与无正红、错误口令恢复、正确登录 → 动画 → 带标记跳转工作台且主界面 `skip=true` 无启动节点；延迟 `/status` 实测终幕停留（`__DSH_STARTUP_HELD__=true`）与跳过兜底等待层；`node --check` 与 `scripts\preflight.ps1` 通过。

## 2026-12-18 登录页细节调整（顶栏/品牌字体/记住账号/登录卡比例）

- 顶栏高度与主界面一致改为 26px（窗口按钮 46×26），白色面板随之上移（inset 26px 8px 8px）；品牌名「meansfuture」与 HARNESS 标牌改用随包分发的 Unbounded 700（SIL OFL 1.1，字体与许可证位于 `packages/composition/vendor/dsh-startup-screen/lib/fonts/`，由 8812 服务的 `/dsh-startup/fonts/*` 路由提供）。
- 居中登录卡保持 700px 宽与 1280/860 宽高比（与默认桌面窗口 1280×860 一致），改为上下布局：品牌区仅居中显示 Unbounded 700 的「meansfuture」与 HARNESS 角标（去掉副标题），下方居中账号/口令表单；口令输入框右侧增加眼睛按钮切换明文/密文。
- 「记住账号」勾选并登录成功后保存账号与口令到本机 localStorage，下次启动自动填写账号与口令并勾选；退出登录只清除口令、保留账号，下次打开不自动填写口令。
- 本机中心需运行在 `http://127.0.0.1:8800`；开发种子账号 `teacher01`（及 `teacher02`）口令为 `123456`（`services/center/app/seed.py`，仅 `EDU_SEED_ON_START=1` 时允许弱口令，并在启动时确保为 123456、清除登录锁定；正式建号/改密仍要求至少 12 位），多次错误仍会触发 15 分钟锁定。
- 验证：无头 Edge 1280×860 实测顶栏 26px、登录卡 700×470（比例 1.488）、上下布局品牌居中且无副标题、Unbounded 字体加载成功、页面无 `#D71019`；眼睛按钮切换 `password/text` 与图标状态正常；记住账号后重新打开自动填写账号+口令，`?logout=1` 后仅保留账号且口令为空；登录跳转工作台 `skip=true`。

## 2026-12-18 登录卡紧凑化与演示口令恢复 123456

- 登录卡保持 1280/860 宽高比，尺寸由 700×470 缩小为 440×296；品牌区改为 20px Unbounded 700 的 meansfuture 与 7px HARNESS 角标作为点缀，去掉多余留白与副标题；保留口令眼睛切换与记住账号逻辑。
- 开发/演示种子账号 teacher01/teacher02 口令恢复为 123456：`seed.py` 的 `DEMO_PASSWORD=123456`，`auth_service.create_teacher` / `ensure_demo_password` 增加 `allow_weak_password`（默认 False，仅种子调用）；同步更新中心测试、start-desktop / verify 脚本与 README；本机 `.center-data` 已应用并重启中心。
- 验证：`services/center` pytest 159 passed；重启中心后 `teacher01 / 123456` 登录 200、`edu-teacher-2026` 返回 401；无头 Edge 实测登录卡 440×296（比例 1.488）、品牌 20px、无副标题、眼睛按钮切换正常。

## 2026-12-19 作业生成页：作业内容单入口

- 作业中心「作业生成」页中，卡片标题由「生成作业」改为「作业内容」；默认展示原「手动布置作业」界面（逐题输入、添加内容、查看/发布作业），右上角不再提供模式切换，改为单个「添加书面作业」按钮。
- 点击「添加书面作业」进入原 AI 共创界面（生成方式/出题范围/难度/题量/生成预览），AI 界面头部与预览头部提供「返回」按钮，可返回默认的手动布置界面；两界面草稿各自保留。
- 验证：无头浏览器实测默认显示作业内容 + 手动输入 + 添加书面作业；点击进入 AI 共创（生成方式、返回），点击返回恢复手动布置界面，无旧「手动布置作业 / AI 共创作业」切换；`node --check` 与 `scripts\preflight.ps1` 通过。
