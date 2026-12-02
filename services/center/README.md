# 校内中心（center）

教师工作台在**学校自己的服务器**上运行的那一半：账号、知识库检索、模型网关、审计与事件队列。
它不保存教案、课件、作业或学生记录——那些在教师本机（见 `services/workbench`）。

## 职责边界

| 做 | 不做 |
|---|---|
| 学校账号与令牌签发、停用即失效 | 不做注册、不做第三方登录、不做多学校租户 |
| 公共库与校本库的入库、分块、向量+关键词检索 | 不长期保存教师个人库原始文件 |
| 个人库原始文件临时解析、切块、索引；处理完删除临时原件 | 不把个人库变成共享库 |
| 统一配置模型、持有学校密钥、转发模型请求 | 不部署本地生成模型、不缓存生成内容 |
| 账号/检索/模型调用审计（只元数据） | 不记提示词正文、不记文件内容 |
| 作业提交/成绩导入/家长留言排队 | 不常驻推送、不承诺实时 |
| 能力包开关（基础能力不可关） | 不决定教师端页面行为 |

## 快速开始（校内）

```bash
cd services/center
python -m venv .venv
.venv/Scripts/pip install -e ".[dev]"     # Linux/macOS: .venv/bin/pip
set EDU_DATA_DIR=E:\edu-center-data       # PowerShell: $env:EDU_DATA_DIR="E:\edu-center-data"
set EDU_SCHOOL_NAME=示例中学
set EDU_ADMIN_ACCOUNT=admin
set EDU_ADMIN_PASSWORD=<至少 12 位>
.venv/Scripts/python -m uvicorn app.asgi:app --host 0.0.0.0 --port 8800
```

首次启动会：

1. 建库并执行迁移（`app/migrations/0001..0004`）；
2. 写入本校与管理员账号（口令取 `EDU_ADMIN_PASSWORD`；未设置则随机生成并写到 `<数据目录>/admin_password.txt`）；
3. 在 `<数据目录>/secret_key` 生成会话密钥。

管理控制台：`http://<中心地址>:8800/admin`（管理员账号登录）。
教师端登录走 `POST /api/auth/login`，由启动器完成。

## 配置

| 变量 | 默认 | 说明 |
|---|---|---|
| `EDU_DATA_DIR` | `./data` | 数据目录（SQLite 与秘密文件） |
| `EDU_HOST` / `EDU_PORT` | `127.0.0.1` / `8800` | 监听地址与端口 |
| `EDU_SCHOOL_NAME` / `EDU_SCHOOL_CODE` / `EDU_SCHOOL_STAGE` | `示例学校` / `demo` / `primary` | 本校信息；改名后重启即生效 |
| `EDU_ADMIN_ACCOUNT` / `EDU_ADMIN_PASSWORD` | `admin` / 随机 | 首个管理员 |
| `EDU_SESSION_HOURS` | `12` | 令牌有效期（也是离线缓存上限） |
| `EDU_LLM_BASE_URL` / `EDU_LLM_API_KEY` / `EDU_LLM_MODEL` | 空 | 学校采购的云模型；三者齐备才算"已配置" |
| `EDU_LLM_TIMEOUT` | `300` | 流式请求总时长上限（秒） |
| `EDU_EMBEDDING_URL` / `EDU_EMBEDDING_DIM` | 空 / `512` | NAS 上的 embedding 服务；不配则用内置字符哈希 |
| `EDU_RETRIEVE_TOP_K` / `EDU_RETRIEVE_MIN_SCORE` | `8` / `0.05` | 返回条数、向量命中分数下限 |
| `EDU_AUDIT_RETENTION_DAYS` | `365` | 审计保留期（学校确认后调整）；后台每天清理一次 |
| `EDU_RATE_LIMIT_PER_MINUTE` | `240` | 每个令牌/IP 每分钟的 `/api/*` 请求上限；0 表示关闭 |
| `EDU_INGEST_TOKEN` | 空 | 外部系统（教务/作业）推送事件用的共享口令；不配则数据入口返回 503 |
| `EDU_KNOWLEDGE_URL` / `EDU_KNOWLEDGE_TOKEN` | 空 | 外部 RAG（DeepTutor 式部署）的检索地址与口令；不配则用内置检索 |
| `EDU_KNOWLEDGE_TIMEOUT` | `20` | 外部检索超时（秒） |
| `EDU_COOKIE_SECURE` | `0` | 走 TLS 反代时设为 `1` |
| `EDU_LOGIN_MAX_FAILURES` / `EDU_LOGIN_LOCK_MINUTES` | `5` / `15` | 登录节流 |
| `EDU_SEED_ON_START` | `0` | 仅开发：写入演示教师与三份知识库资料 |

## 接口一览

| 方法 | 路径 | 谁能用 | 说明 |
|---|---|---|---|
| POST | `/api/auth/login` | 公开 | 账号口令 → 令牌 + 过期时间 |
| POST | `/api/auth/logout` | 教师 | 撤销当前会话 |
| GET | `/api/auth/me` | 教师 | 当前身份 |
| GET | `/api/config` | 教师 | 能力包、模型名、检索模式、待读事件数 |
| POST | `/api/kb/retrieve` | 教师 | 检索公共/校本库；`scope=personal` 时只查本人个人库 |
| POST | `/api/kb/personal/ingest` | 教师 | 临时上传个人文件，解析/索引后中心不保留原件 |
| GET/DELETE | `/api/kb/personal/documents/{id}` | 教师 | 本人个人库资料状态/删除 |
| GET | `/api/kb/documents` | 教师 | 资料清单（无正文） |
| GET | `/api/kb/stats` | 教师 | 语料与索引统计 |
| POST/PATCH/DELETE | `/api/kb/documents[/{id}]` | 管理员 | 入库、修订、删除（自动重建索引） |
| GET/POST/DELETE | `/api/kb/grants[/{id}]` | 管理员 | 受控库按人授权 / 撤销（可带有效期） |
| POST | `/api/kb/reindex` | 管理员 | 全量重建（换 embedding 后必须执行） |
| GET | `/api/events`、POST `/api/events/{id}/ack` | 教师 | 拉取待读事件、回执 |
| POST/GET | `/api/school/events` | 管理员 | 推送事件、查看全部 |
| POST | `/api/audit/events` | 教师 | 补报本机审计（≤200 条/次） |
| GET | `/api/audit` | 管理员 | 按动作查审计 |
| POST | `/api/audit/purge` | 管理员 | 按保留期手工清理一次（后台每天也会跑） |
| POST | `/api/ingest/events` | 外部系统（`x-edu-ingest-token`） | 作业提交/成绩导入/家长留言推入事件队列 |
| GET/POST/PATCH | `/api/school/teachers[/{id}]` | 管理员 | 账号管理 |
| POST | `/api/school/teachers/{id}/password` | 管理员 | 重置口令（撤销该教师全部会话） |
| POST | `/api/school/teachers/import` | 管理员 | CSV 导入，返回一次性初始口令 |
| GET/PUT | `/api/capabilities`、`/api/school/capabilities/{key}` | 教师/管理员 | 有效能力、学校开关（基础能力不可关） |
| POST | `/api/llm/{path}` | 教师令牌 | 模型网关（流式透传） |
| GET | `/api/health` | 公开 | 健康检查（含检索模式与模型是否配置） |

## 检索设计

知识层按四个库组织（DeepTutor 式），教师端只拿到分类结果，不直接访问库：

| 库 | 位置 | 谁能检索 | 权限档 |
|---|---|---|---|
| 通用库 `public` | 中心 | 全校 | `public` |
| 校本库 `school` | 中心 | 全校 | `school` |
| 受控库 `controlled` | 中心 | 管理员 + 被授权教师（`kb_grants`，可过期） | `controlled` |
| 教师自有 `private` | 教师本机 | 本人 | `private` |

- 入库时按段落分块（约 600 字、80 字重叠），块里保留最近标题；
- 检索 = 向量余弦 + FTS5 trigram 关键词，两路排名用 RRF 融合；向量候选先按分数下限过滤再取前 50；
  先多取候选再按权限过滤，避免受控资料被挡掉时返回条数跟着变少；
- 结果带 `chunk_id`、`corpus` 与 `permission`，教师端再与个人库做"最严格档"合成
  （`most_restrictive`）：命中受控库时整段答案按 `controlled` 处理，不出云；
- 默认 embedding 是字符 n-gram 特征哈希：零依赖、确定性，**不是语义检索**，控制台会明确标注；
  接 NAS 上的模型服务（`services/embedding`）后换 `EDU_EMBEDDING_URL`，再执行 `/api/kb/reindex`；
- **外部 RAG**：配 `EDU_KNOWLEDGE_URL` 后，检索整体交给外部实现（DeepTutor/LightRAG 等均可，
  只要按 `app/domain/knowledge/backend.py` 里的请求/响应契约映射）；外部不可用返回 502，
  不静默回退内置检索。外部实现必须自己按 `teacher_id`/`is_admin` 过滤受控库；
- 检索写审计只记语料、命中条数与 `chunk_id`，不记查询串。

## 模型网关

- 教师端把 `baseURL` 指向 `<中心>/api/llm`，用教师令牌作 `x-api-key`；网关校验令牌后换成学校密钥转发；
- 请求体里的 `model` 一律改写为 `EDU_LLM_MODEL`：教师端传什么都不生效；
- 请求头 `x-edu-data-class: controlled`（或 `restricted`）直接 403 `outbound_blocked`，不静默降级；
- 审计记路径、模型、状态码、请求字节数，不记正文。

## 备份与恢复

```bash
python -m app.ops.backup create --data-dir <数据目录> --out D:\backup\center-2026-11-12.zip
python -m app.ops.backup restore --archive D:\backup\center-2026-11-12.zip --data-dir <空目录>
```

备份用 `VACUUM INTO` 生成一致快照（不是复制 WAL 中的库）；恢复拒绝非空目标（除非 `--force`）、
拒绝路径穿越、拒绝不是本产品的库。

## 限流、保留期与外部数据入口

- **限流**：`/api/*` 按令牌（无令牌按来源 IP）滑动窗口计数，超限 429 + `Retry-After`；
  健康检查与管理控制台不受限。正常备课每分钟十几次调用，离 240 的上限很远；
- **保留期**：启动时清理一次，之后每 24 小时清理一次；清理动作本身写 `audit.purged`；
- **数据入口**：`POST /api/ingest/events` + `x-edu-ingest-token`。这是给教务/作业系统用的
  单一口令，只能推事件，不能登录、不能读知识库、不能调模型。轮换口令只改环境变量并重启。

## NAS 部署要点

1. **单进程**：`uvicorn` 只开 1 个 worker（SQLite + 进程内向量缓存在多进程下会不一致）；
2. **只在学校网段开放**：中心不需要公网入口；教师端在外网时先连学校 VPN；
3. **TLS**：由反代（Caddy/Nginx）终止，`EDU_COOKIE_SECURE=1`；
4. **数据目录放本地磁盘**，不要放会被同步工具频繁改写的目录；
5. **每日备份**，保留至少 30 天；恢复演练每学期一次；
6. **模型密钥只在这台机器**：写在服务环境变量里，不写进仓库、不下发教师端。

## 测试

```bash
cd services/center
.venv/Scripts/python -m pytest tests -q
```

覆盖：登录与节流、会话失效、账号管理与 CSV 导入、知识入库/检索/权限/重建索引、事件与审计、
能力包 `required` 不可关、网关转发与受控数据拒绝、备份恢复、管理控制台。

## 安全约定

- 单校部署：库里只有一所学校，接口里没有学校编码参数；
- 令牌只存 SHA-256 哈希，明文只出现在登录响应；
- 所有管理接口在路由层强制 `require_admin`，不靠声明字段；
- 审计只收元数据；未成年人相关记录在教师本机，中心不持有；
- 离职处置只撤权（停用账号 + 撤销会话），不销毁教师本机数据（ADR-0013 D8）。
