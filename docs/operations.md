# 运维手册（校内中心 + 教师本机）

产品由两半组成：学校服务器上的**校内中心**（`services/center`）与教师电脑上的**本机服务**
（`services/workbench`，由启动器拉起）。DSH 运行时与页面在教师电脑上，Tauri 壳只负责窗口。

数据落位与责任边界见 [architecture.md](architecture.md)；决策见
[ADR-0013](adr/0013-fused-architecture.md)、[ADR-0014](adr/0014-workbench-and-center-implementation.md)。

## 1. 位置一览

| 组件 | 跑在哪 | 数据 | 日志 |
|---|---|---|---|
| 校内中心 | NAS / 机房小服务器 | `<EDU_DATA_DIR>/center.db`（+ `secret_key`） | `journalctl` 或 `docker compose logs center` |
| 本机服务 | 教师电脑 127.0.0.1:8811 | `<产品>/data/local/edu.db`、`data/local/files/` | 启动器终端（uvicorn `--log-level warning`） |
| DSH 运行时 | 教师电脑 | `<产品>/data/dsh-home/`（会话、profile） | 启动器终端 |
| 教师工作区 | 教师电脑 | 默认 `<产品>/data/workspaces/<账号>/`，可在设置页改 | — |
| 工作区设置 | 教师电脑 | `<产品>/data/settings.json` | — |

## 2. 首次部署校内中心（NAS）

```bash
# 1) 代码与依赖
cd /opt/edu-harness/services/center
python3 -m venv .venv
.venv/bin/pip install -e .

# 2) 环境变量（写进 systemd unit 或 .env）
EDU_DATA_DIR=/srv/edu-center
EDU_HOST=127.0.0.1          # 由反代对外，不直接监听 0.0.0.0
EDU_PORT=8800
EDU_SCHOOL_NAME=XX中学
EDU_SCHOOL_CODE=xxzx
EDU_ADMIN_ACCOUNT=admin
EDU_ADMIN_PASSWORD=<至少 12 位>
EDU_LLM_BASE_URL=https://api.deepseek.com/anthropic
EDU_LLM_API_KEY=<学校密钥>
EDU_LLM_MODEL=deepseek-chat
EDU_EMBEDDING_URL=http://127.0.0.1:8890/embed   # NAS 本地 embedding 服务
EDU_EMBEDDING_DIM=512
EDU_AUDIT_RETENTION_DAYS=365
EDU_COOKIE_SECURE=1

# 3) 启动
.venv/bin/python -m uvicorn app.asgi:app --host 127.0.0.1 --port 8800
```

首次启动做三件事：迁移建库、写入本校与管理员、生成会话密钥。管理员口令未显式设置时会随机生成，
写在 `<数据目录>/admin_password.txt`（只在那台机器上可读）。

反代（Caddy 示例）：

```
edu.example.internal {
    reverse_proxy 127.0.0.1:8800
}
```

**只在学校网段开放**；教师在外网时先连学校 VPN。中心不需要公网入口。

## 3. 教师机首次安装

1. 安装产品目录（含 `services/`、`packages/composition/` 与已安装的 profile）；
2. 确保本机有 Python 3.11+：启动器会在 `<产品>/data/python` 建 venv 并装
   `fastapi/uvicorn/httpx/python-docx/python-pptx`（离线环境需提前用 `EDU_LOCAL_PYTHON` 指向已装依赖的解释器）；
3. 设置 `EDU_CENTER_URL`（默认 `http://127.0.0.1:8800`）指向中心；
4. 运行启动器，按提示输入学校账号口令：
   ```
   node packages/composition/launch.mjs
   ```
   启动器依次：登录中心 → 拉起本机服务 → 缓存令牌与身份 → 首次同步配置与事件 → 启动 DSH。
5. 打开终端打印的地址即工作台；页面在「设置」里可改工作区位置（绝对路径）。

## 4. 启动与停止

- 启动：`node launch.mjs`（或桌面快捷方式）。退出时启动器会收掉本机服务；若本机服务已在跑
  （例如开了第二个窗口），会复用而不是再起一个。
- 只停本机服务：结束占用 8811 的进程；下次启动会重新拉起。
- 中心停机：教师端照常可用本机数据，检索只剩个人资料，页面会标注「公共库暂不可用」。

## 5. 备份与恢复

### 中心

```bash
# 快照（VACUUM INTO，不是复制 WAL 文件）
.venv/bin/python -m app.ops.backup create --data-dir /srv/edu-center --out /srv/backup/center-$(date +%F).zip

# 恢复（目标目录必须为空，或显式 --force）
.venv/bin/python -m app.ops.backup restore --archive /srv/backup/center-2026-11-12.zip --data-dir /srv/edu-center-restored
```

建议：每日一次、保留 30 天、每学期演练一次恢复。

### 教师本机

本机数据是教师业务数据的唯一副本（ADR-0013 已接受"换机不自动恢复"）：

- 让教师复制整个工作区目录（教案、课件在里边）与 `<产品>/data/local/`（业务库与文件副本）；
- 离职交接时按学校书面约定处理，系统**不做**远程擦除（ADR-0013 D8）。

## 6. 账号与离职

| 动作 | 做法 | 结果 |
|---|---|---|
| 建号 | 管理控制台 `/admin/accounts` 或 CSV 导入 | 返回一次性初始口令，中心不留明文 |
| 改名/改角色 | 控制台行内操作 | 写审计 `account.updated` |
| 重置口令 | 控制台 | 撤销该教师全部会话，旧口令立即失效 |
| 离职/停用 | 控制台「停用」 | 账号 `disabled` + 全部会话撤销；本机数据保留 |
| 复职 | 重新启用 + 重置口令 | 需重新登录；本机历史数据仍在 |

中心能保证的是"账号与中心资源不可再访问"，不能保证"本机数据被回收"——这一点写进产品承诺，
合规依赖合同与制度，不靠系统强删。

## 7. 模型网关与配额

- 中心持有学校密钥；教师端零密钥。换模型只改 `EDU_LLM_MODEL`（请求体里的 model 会被中心改写）；
- 审计 `llm.call` 记路径、模型、状态码、字节数；不记提示词与回答；
- 受控数据（`x-edu-data-class: controlled`）被拒绝（403 `outbound_blocked`）；
- 配额与限流：当前只有登录节流，接口级限流未做；如需按教师限额，在反代或网关前加一层；
- 网关故障：教师端收到 `502 llm_upstream_unreachable`；备课页会显示失败原因，可重试。

## 8. embedding 与索引

| 模式 | 何时用 | 检索质量 |
|---|---|---|
| 内置字符哈希（默认） | 还没部署 embedding 服务 | 字面匹配，短查询弱 |
| NAS embedding（`EDU_EMBEDDING_URL`） | 生产推荐 | 语义相近也能命中 |

embedding 服务单独跑（`services/embedding`）：

```bash
cd services/embedding
python -m venv .venv && .venv/bin/pip install -e ".[model]"
EDU_EMBEDDING_MODEL=BAAI/bge-small-zh-v1.5 .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8890
```

中心侧：`EDU_EMBEDDING_URL=http://127.0.0.1:8890/embed`、`EDU_EMBEDDING_DIM=<模型维度>`。
换 embedder 后必须重建索引（旧向量不参与检索）：

```bash
curl -X POST <中心>/api/kb/reindex -H "Authorization: Bearer <管理员令牌>"
```

`/api/health` 里 `embedding` 与 `semantic` 如实反映当前模式；管理控制台也会显示。
维度不一致时中心写入/检索会明确报 `EmbeddingError`，不会静默丢结果。

## 9. 能力包

- `required` 包（账号、班级、备课、作业、知识库）在中心不可关闭（409 `capability_required`）；
- 其他包由管理员开关，教师端下次同步生效；本机缓存让断网时仍按上次配置执行；
- 查看有效列表：`GET /api/config`（教师令牌）或控制台「能力包」区块。

## 9.1 知识库运营（四库）

- 入库：控制台「知识库」选语料（公共/校本/受控），保存即分块建索引；
- 受控库：默认教师检索不到，控制台「受控库授权」按人授权，可设有效期，撤销即时生效；
- 换 embedding 后必须「重建索引」，否则旧向量不参与检索；
- 外部 RAG：`EDU_KNOWLEDGE_URL` 指向外部检索服务后，受控库过滤由外部实现负责；
  外部故障返回 502（不会悄悄退回内置检索）。

## 10. 审计与保留期

- 本机：登录、生成、确认、写入、删除全量记录；待上报队列在断网时积压，联网自动补报；
- 中心：账号事件、检索（语料/命中数/`chunk_id`）、模型调用（路径/模型/状态/字节数）、配置变更；
- 保留期 `EDU_AUDIT_RETENTION_DAYS`（默认 365 天）：启动时清理一次，之后每 24 小时清理；
  管理员也可 `POST /api/audit/purge` 手工触发，清理动作本身写 `audit.purged`；
- 谁能看：管理控制台 `admin` 角色。审计不含正文，导出不涉及学生隐私。

## 10.1 限流与外部数据入口

- `/api/*` 限流（默认 240 次/分钟/令牌或 IP，`EDU_RATE_LIMIT_PER_MINUTE=0` 关闭）；
  超限 429 + `Retry-After`，不排队；
- 外部系统（教务/作业）推事件：`POST /api/ingest/events`，请求头 `x-edu-ingest-token`
  等于 `EDU_INGEST_TOKEN`；该口令只能推事件，不能登录、读知识库或调模型。

## 11. 升级

| 部件 | 怎么升 | 注意 |
|---|---|---|
| 中心 | 拉代码 → 迁移自动执行 → 重启 | SQLite 先备份；`uvicorn` 仍只开 1 worker |
| 本机服务 | 随产品目录一起替换 | 数据库迁移在本机执行，先备份 `data/local` |
| DSH 运行时 + bundle | 同一版本号一起发布（ADR-0013 D9） | 不允许只升其中一个 |
| Tauri 壳 | 壳只做窗口与更新分发 | 壳与运行时版本必须匹配 |

升级后自检（5 分钟）：

```bash
node scripts/check-client-bundle.mjs
node scripts/check-bridge.mjs
python scripts/verify_e2e.py
cd services/center && .venv/bin/python -m pytest tests -q
cd services/workbench && ../center/.venv/bin/python -m pytest tests -q
```

## 12. 排障

| 现象 | 原因 | 处理 |
|---|---|---|
| 页面提示「本机服务未响应」 | 本机服务没起来（Python 依赖缺失、端口被占） | 看启动器终端；`curl 127.0.0.1:8811/api/health` |
| 「公共库暂不可用」 | 中心不可达或令牌过期 | 检查 VPN / `EDU_CENTER_URL`；重新登录 |
| 登录 429 | 连续失败触发节流 | 等 `EDU_LOGIN_LOCK_MINUTES` 后重试，或管理员重置口令 |
| 备课失败 `llm_not_configured` | 中心没配 `EDU_LLM_BASE_URL/API_KEY/MODEL` | 补齐三项后重启中心 |
| 备课失败 `llm_upstream_unreachable` | 中心出网失败 | 在中心上测 `curl` 上游地址 |
| 生成的文件登记失败 `outside_workspace` | 文件写到了工作区外 | 让会话跑在教师工作区（启动器已设 cwd） |
| 检索结果很差 | 还是内置哈希模式 | 配 `EDU_EMBEDDING_URL` 并重建索引 |
| 下载 404 | 课程包文件记录在、文件副本被删 | 重新登记该文件，或从工作区重新生成 |
| 组合被改坏 | 上层补丁关掉了必需行 | `edu-guard` 会改回并写审计；查 `GET /api/school/guard-events`（旧接口，现并入 `/api/audit`） |

日志位置：

- 中心：systemd/journal 或 `docker compose logs center`；
- 本机服务：启动器终端（同一窗口）；
- DSH：同一终端的输出；会话在 `data/dsh-home/sessions/`。

## 13. 断网演练（每学期一次）

1. 拔掉外网（保留校内网）：检索可用、生成明确失败并提示原因；
2. 再断校内网：个人库检索与本地文件仍可用，界面标注「公共库暂不可用」；
3. 恢复网络：本机审计自动补报，事件重新拉取；
4. 记录结果到运维日志，确认"失败是可见的"而不是静默降级。
