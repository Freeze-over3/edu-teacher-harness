# 中心服务器交付块（center/）

这一块负责**学校服务器上的那一半**：账号与令牌、公共库/校本库检索、模型网关、审计与事件、
能力包和管理控制台。它不保存教案、课件、作业或学生记录——那些在教师电脑上
（`services/workbench`）。

教师端见 [`teacher/`](../teacher/README.md)；两边的版本与产物总览见
[`PACKAGING.md`](../PACKAGING.md)。

## 这块包含什么

| 路径 | 内容 |
|---|---|
| `deploy/install.sh` | 建目录/venv、复制两个服务、`pip install -e`、生成 `.env`、装 systemd 单元并启动 |
| `deploy/edu-center.service` | 中心 unit：`uvicorn app.asgi:app`，`User=edu`，`Restart=always` |
| `deploy/edu-embedding.service` | embedding unit：`uvicorn app.main:app`，`User=edu`，`Restart=always` |
| `deploy/env.example` | 中心全部环境变量（含学校、管理员、模型、embedding、审计、限流、入口口令） |
| `deploy/backup.sh` | 调 `python -m app.ops.backup create` 做一致快照，默认保留 30 天 |
| `deploy/upgrade.sh` | 备份 → 解包/git pull → 换代码 → `pip install` → 重启 → 健康检查；失败提示回滚 |
| `packaging/build-center.sh` | 产出 `dist/center-<version>.tar.gz` 与 SHA-256 |
| `packaging/README.md` | 裸机/容器选择、离线 wheels、上线检查 |

> `deploy/` 与 `packaging/` 是交付层；业务代码仍在仓库的 `services/center` 与
> `services/embedding`，打包时原样收进部署包。

## 部署包结构

```
center-0.1.0/
├─ services/
│  ├─ center/             FastAPI + SQLite + 管理控制台
│  └─ embedding/          FastAPI embedding（哈希 / 句向量）
├─ center/deploy/
│  ├─ install.sh
│  ├─ edu-center.service
│  ├─ edu-embedding.service
│  ├─ env.example
│  ├─ backup.sh
│  └─ upgrade.sh
├─ docs/operations.md     运维手册
└─ VERSION                版本 / commit / 构建时间
```

不包含 `.env`、`data/`、数据库、`secret_key`、`admin_password.txt`。

## 系统要求

| 项 | 要求 |
|---|---|
| 系统 | Linux x86_64 / aarch64（NAS 常见发行版均可）；需要 systemd 才能用默认安装路径 |
| Python | **3.11+**（含 venv）；`install.sh` 会检查 |
| 数据库 | SQLite，**单副本、单 worker**；多进程/多副本会导致缓存与写入不一致 |
| 内存 | 中心 1 GB 起步；embedding 走句向量模型时建议 4 GB+ |
| 端口 | `8800`（中心）与 `8890`（embedding），都只监听 `127.0.0.1` |
| 磁盘 | 程序 + venv 约 300 MB；数据随知识库/审计增长 |
| 网络 | 教师在校内网或 VPN 访问；中心不需要公网入口 |
| 反向代理 | Caddy/Nginx 终止 TLS；设 `EDU_COOKIE_SECURE=1` |
| 权限 | 安装/升级用 root；服务以 `edu` 系统用户运行 |

容器方式见 [`packaging/README.md`](packaging/README.md) 与
[`infra/docker/`](../infra/docker/README.md)。

## 一条命令打包

在仓库根执行：

```bash
bash center/packaging/build-center.sh
```

产物：`dist/center-<version>.tar.gz` 与 `.sha256`。版本取自
`services/center/pyproject.toml`。构建只做 tar，不联网、不装依赖。

## 首次部署

```bash
# 1. 校验并解包
sha256sum -c center-0.1.0.tar.gz.sha256
tar -xzf center-0.1.0.tar.gz
cd center-0.1.0

# 2. 安装（默认 /opt/edu-center + /var/lib/edu-center）
sudo bash center/deploy/install.sh

# 3. 改配置（至少改管理员口令、学校信息，配模型）
sudoedit /opt/edu-center/.env
sudo systemctl restart edu-center edu-embedding

# 4. 验证
curl -fsS http://127.0.0.1:8800/api/health
```

`install.sh` 参数：

| 参数 | 默认 | 说明 |
|---|---|---|
| `--prefix` | `/opt/edu-center` | 程序与 venv 目录 |
| `--data-dir` | `/var/lib/edu-center` | SQLite、`secret_key`、管理员口令文件 |
| `--no-systemd` | 关 | 只建目录/venv/.env，不装 unit；适合容器或无 systemd 的 NAS |

安装脚本会创建 `edu` 系统用户、复制 `services/center` 与 `services/embedding`、
在 `<prefix>/.venv` 安装两个包、从 `env.example` 生成 `<prefix>/.env`（已存在则不覆盖）、
把两个 unit 渲染到 `/etc/systemd/system`、`daemon-reload`、`enable --now`。

### 管理员口令

账号只在**首次启动**时创建：

- `.env` 里 `EDU_ADMIN_PASSWORD` 非空 → 用它；
- 留空 → 随机生成并写到 `<data-dir>/admin_password.txt`（只在那台机器可读，不打印到日志）。

因此：

- 想指定初始口令，请在首次启动前设置。可以在安装时传环境变量：
  `sudo EDU_ADMIN_PASSWORD='至少12位' bash center/deploy/install.sh ...`；
- 如果已经启动过，改 `.env` 不会改已有账号口令，请登录 `/admin` 重置；
- 管理员账号名由 `EDU_ADMIN_ACCOUNT` 决定（默认 `admin`），同样只在首次启动创建。

### 反向代理（Caddy 示例）

```
edu.example.internal {
    reverse_proxy 127.0.0.1:8800
}
```

只在学校网段开放；教师在外网时先连学校 VPN。TLS 终止后把 `.env` 的
`EDU_COOKIE_SECURE` 设为 `1` 并重启。

## 环境变量

完整清单与中文注释见 [`deploy/env.example`](deploy/env.example)。最常改的几组：

| 变量 | 作用 |
|---|---|
| `EDU_SCHOOL_NAME` / `EDU_SCHOOL_CODE` / `EDU_SCHOOL_STAGE` | 本校信息，改名后重启生效 |
| `EDU_ADMIN_ACCOUNT` / `EDU_ADMIN_PASSWORD` | 首个管理员，只在首次启动创建 |
| `EDU_LLM_BASE_URL` / `EDU_LLM_API_KEY` / `EDU_LLM_MODEL` | 学校模型；三项齐备才算已配置，教师端零密钥 |
| `EDU_EMBEDDING_URL` / `EDU_EMBEDDING_DIM` | NAS 上的 embedding；不配则内置哈希（字面匹配） |
| `EDU_AUDIT_RETENTION_DAYS` | 审计保留天数，默认 365；启动时清理一次，之后每 24 小时一次 |
| `EDU_RATE_LIMIT_PER_MINUTE` | 每令牌/IP 每分钟 `/api/*` 上限，0 关闭 |
| `EDU_INGEST_TOKEN` | 教务/作业系统推事件的口令；留空则入口 503 |
| `EDU_COOKIE_SECURE` | 走 HTTPS 时设为 1 |

改完 `.env` 后：`systemctl restart edu-center edu-embedding`。
模型密钥只在这台机器上，不进仓库、不下发教师端。

## 日常操作

```bash
# 状态与日志
systemctl status edu-center edu-embedding --no-pager
journalctl -u edu-center -n 100 --no-pager
journalctl -u edu-embedding -n 100 --no-pager

# 健康检查（公开，不含账号信息）
curl -fsS http://127.0.0.1:8800/api/health
curl -fsS http://127.0.0.1:8890/api/health

# 重启 / 停止
sudo systemctl restart edu-center edu-embedding
sudo systemctl stop edu-center edu-embedding

# 不需要语义检索时
sudo systemctl disable --now edu-embedding
```

管理控制台：`http://<中心地址>:8800/admin`。教师端登录由启动器完成，
不在这里创建教师账号之外的东西。

## 备份

默认位置：`/var/backups/edu-center/center-YYYYmmdd-HHMMSS.zip`（+ `.sha256`，权限 0600）。

```bash
sudo bash /opt/edu-center/center/deploy/backup.sh
# 指定目录 / 保留天数
sudo bash /opt/edu-center/center/deploy/backup.sh --out-dir /srv/backup/edu-center --keep-days 30
```

备份走 `python -m app.ops.backup create`，用 SQLite `VACUUM INTO` 生成一致快照，
不是复制 WAL 中的库文件。恢复（目标目录必须为空，或显式 `--force`）：

```bash
cd /opt/edu-center
sudo .venv/bin/python -m app.ops.backup restore \
  --archive /var/backups/edu-center/center-2026-11-12-020000.zip \
  --data-dir /var/lib/edu-center \
  --force
```

建议每日一次、保留 30 天、每学期演练一次恢复。备份含账号与审计，不要放教师可读的共享目录。

## 升级与回滚

```bash
# 交付包升级
sudo bash /opt/edu-center/center/deploy/upgrade.sh \
  --archive /tmp/center-0.1.1.tar.gz

# 或从干净的 git 工作区
sudo bash /opt/edu-center/center/deploy/upgrade.sh --git /srv/edu-harness-src
```

顺序：**备份 → 解包/git pull → 停服务 → 换程序文件 → pip install -e → 重启 → 健康检查**。

- 升级前备份写到 `/var/backups/edu-center/center-pre-upgrade-<时间>.zip`；
- 旧程序快照写到 `<prefix>/.rollback/<时间>/`；
- 健康检查失败时退出码 1，并打印手动回滚命令，**不自动回滚**；
- 数据库迁移在启动时自动执行，旧版本不保证能读新库；回滚程序时若要一起回滚数据，
  用升级前备份 `restore --force`；
- 只开 1 个 uvicorn worker；SQLite 不支持多副本。

回滚步骤（脚本失败时会打印，这里留一份）：

```bash
sudo systemctl stop edu-center edu-embedding
sudo rm -rf /opt/edu-center/services/center /opt/edu-center/services/embedding
sudo cp -a /opt/edu-center/.rollback/<时间>/center /opt/edu-center/services/center
sudo cp -a /opt/edu-center/.rollback/<时间>/embedding /opt/edu-center/services/embedding
sudo /opt/edu-center/.venv/bin/pip install -e /opt/edu-center/services/center -e /opt/edu-center/services/embedding
sudo systemctl daemon-reload
sudo systemctl start edu-center edu-embedding
```

## 排障

| 现象 | 原因 | 处理 |
|---|---|---|
| 服务起不来 | `.env` 路径/权限、Python 依赖、端口占用 | `journalctl -u edu-center -n 100`；确认 `.env` 可读 |
| 登录 429 | 连续失败触发节流 | 等 `EDU_LOGIN_LOCK_MINUTES`，或管理员重置口令 |
| 备课 `llm_not_configured` | 模型三项没配齐 | 补 `EDU_LLM_BASE_URL/API_KEY/MODEL` 后重启 |
| 备课 `llm_upstream_unreachable` | 中心出网失败 | 在中心上 `curl` 上游地址 |
| 检索结果差 | 仍是内置哈希 | 配 `EDU_EMBEDDING_URL` 并 `POST /api/kb/reindex` |
| 健康检查 `semantic=false` | embedding 未配或维度不一致 | 看 `/api/health`，查 embedding 日志 |
| 外部系统推事件 503 | 没设 `EDU_INGEST_TOKEN` | 设置后重启 |
| 升级后健康检查失败 | 迁移/依赖/端口问题 | 看日志，按上面的回滚步骤操作 |

更多运维细节见 [`docs/operations.md`](../docs/operations.md)。

## 安全约定

- 单校部署：库里只有一所学校，接口没有学校编码参数；
- 令牌只存 SHA-256 哈希，明文只出现在登录响应；
- 管理接口在路由层强制 `require_admin`；
- 审计只收元数据（账号事件、检索命中、模型调用的路径/状态/字节数），不记提示词与正文；
- 未成年人相关记录在教师本机，中心不持有；
- 离职只撤权（停用账号 + 撤销会话），不销毁教师本机数据（ADR-0013 D8）。
