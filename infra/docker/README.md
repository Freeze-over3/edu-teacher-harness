# 容器化

校内中心的镜像与编排在这里；Dockerfile 放在服务目录，构建上下文就是 `services/center`。
教师本机服务（`services/workbench`）**不容器化**：它跑在教师电脑上，由启动器拉起。

## 文件

| 文件 | 作用 |
|---|---|
| `../../services/center/Dockerfile` | 镜像定义：python:3.12-slim、非 root、`/data` 卷 |
| `../../services/center/.dockerignore` | 排除 venv、测试、本地数据 |
| `compose.yaml` | 本地编排：只监听 127.0.0.1、数据卷 `edu-center-data` |

## 运行

```powershell
cd infra\docker
$env:EDU_ADMIN_PASSWORD = "<至少 12 位>"
$env:EDU_LLM_BASE_URL = "https://api.deepseek.com/anthropic"
$env:EDU_LLM_API_KEY = "<学校密钥>"
$env:EDU_LLM_MODEL = "deepseek-chat"
docker compose up --build -d
docker compose logs -f center
```

默认地址 `http://127.0.0.1:8800`（`EDU_HOST_PORT` 可改），管理控制台 `/admin`。
首次启动会建库、写本校与管理员账号；`EDU_SEED_ON_START=1` 才会写入演示数据（仅开发）。

## 数据与备份

数据只有一处：容器内 `/data`（`center.db` 与 `secret_key`、未显式设置时的 `admin_password.txt`），
挂在卷 `edu-center-data` 上。

```powershell
docker compose exec center python -m app.ops.backup create --data-dir /data --out /tmp/center.zip
docker compose cp center:/tmp/center.zip .\center.zip
```

恢复：停服务 → 用一次性容器把归档写回卷 → 启服务。详见 `docs/operations.md`。

## 上线前必须完成

- [ ] 反向代理终止 TLS，并设 `EDU_COOKIE_SECURE=1`；
- [ ] 备份与恢复演练（`VACUUM INTO` 快照，不是复制 WAL 文件）；
- [ ] 模型密钥只存在这台机器，不进仓库、不下发教师端；
- [ ] 审计保留期按学校书面约定设置（`EDU_AUDIT_RETENTION_DAYS`）；
- [ ] 配好 embedding 服务并执行一次全量重建索引（否则检索是字面匹配）。

## 已知限制

- SQLite 单文件：只允许单副本部署；要扩容先换 PostgreSQL（`core/db.py` 需要扩展连接串）；
- 镜像未在本仓库 CI 中构建，只在开发机验证过；
- 健康检查只回答问题"进程在跑 + 检索模式"，不检查数据库可写状态。
