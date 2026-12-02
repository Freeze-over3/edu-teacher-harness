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
