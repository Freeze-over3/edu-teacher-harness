# 中心服务器打包说明

这一层把**校内中心**打成一个可拷贝到 Linux/NAS 的部署包：

```
dist/center-<version>.tar.gz
dist/center-<version>.tar.gz.sha256
```

包内（顶层目录 `center-<version>/`）：

```
services/center/          FastAPI 中心（账号、知识库、模型网关、审计、事件）
services/embedding/       校内 embedding 服务（哈希 / 句向量）
center/deploy/            install.sh、systemd 单元、env.example、backup.sh、upgrade.sh
docs/operations.md        运维手册（与仓库同源）
VERSION                   版本、commit、构建时间
```

不包含：`.env`、`data/`、`SQLite` 库、`secret_key`、`admin_password.txt`、测试缓存与虚拟环境。
构建脚本会做一次归档扫描，发现这些文件直接失败。

## 构建

在仓库根执行：

```bash
bash center/packaging/build-center.sh
```

版本号取自 `services/center/pyproject.toml` 的 `version`。脚本只做文件操作（tar），
不执行 pip、docker，也不联网；可在任意目录执行，输出目录可用 `OUT_DIR` 覆盖：

```bash
OUT_DIR=/srv/release bash center/packaging/build-center.sh
```

产物约几 MB（不含依赖与数据），结尾会打印大小、条目数、SHA-256 和校验文件路径。
发布时把 `.tar.gz` 与 `.sha256` 一起拷到目标机，先校验：

```bash
sha256sum -c center-0.1.0.tar.gz.sha256
```

## 裸机（systemd）还是容器

| 维度 | 裸机 + systemd（默认推荐） | 容器（Docker Compose） |
|---|---|---|
| 适用 | 学校 NAS / 机房小服务器，单校单实例 | 已有容器平台、希望环境可复制 |
| 安装 | `install.sh` 建 venv、装单元、`enable --now` | 用 `infra/docker/compose.yaml` 构建镜像 |
| 数据 | `<data-dir>/center.db`，直接备份 | 命名卷 `edu-center-data`，备份要 `docker compose exec/cp` |
| 升级 | `upgrade.sh`（备份 → 换代码 → pip → 重启） | 拉镜像 → 重建容器；卷保留 |
| SQLite | 单副本、单 worker | 同样只能 1 个容器副本，不要横向扩 |
| 观测 | `journalctl -u edu-center` | `docker compose logs -f center` |
| 反向代理 | Caddy/Nginx → 127.0.0.1:8800 | 端口映射到 127.0.0.1:8800 |

选择建议：

- 学校只有一台 NAS、要求“出问题能直接上机器看”，选 **裸机 + systemd**；
- 学校已有 Docker 运维规范，选容器，但**不要**因为容器就开多副本——SQLite 和进程内向量缓存
  在多副本下会不一致；
- 两条路都只监听回环，对外由反向代理终止 TLS，并设 `EDU_COOKIE_SECURE=1`。

容器化步骤见 [`infra/docker/README.md`](../../infra/docker/README.md)；本目录的
`install.sh` / systemd 单元只用于裸机。

## 首次部署（裸机）

```bash
tar -xzf center-0.1.0.tar.gz
cd center-0.1.0

sudo bash center/deploy/install.sh \
  --prefix /opt/edu-center \
  --data-dir /var/lib/edu-center

sudoedit /opt/edu-center/.env     # 改学校信息、管理员口令、模型/embedding
sudo systemctl restart edu-center edu-embedding
```

`install.sh` 会建 `edu` 系统用户、venv、数据目录，生成 `.env`（不覆盖已有文件），
安装两个 unit 并 `enable --now`。首次启动会建库、写入本校与管理员、生成 `secret_key`。

> 管理员口令只在首次启动创建账号时读取。若不改 `.env` 就启动，程序会随机生成口令并写到
> `<数据目录>/admin_password.txt`；之后改 `.env` 不会改口令，请到 `/admin` 重置。
> 想指定初始口令，可在首次安装时用环境变量：
> `sudo EDU_ADMIN_PASSWORD='至少12位' bash center/deploy/install.sh ...`。

## 离线部署（无外网）

pip 会读取标准环境变量，不需要改脚本：

1. 在一台**同发行版、同 Python 版本、同架构**的联网机器上下载 wheels：

   ```bash
   mkdir -p vendor/wheels
   python3 -m pip download -d vendor/wheels \
     "fastapi>=0.115" "uvicorn>=0.30" "httpx>=0.27" "tzdata>=2024.1" \
     "hatchling" "editables" "pathspec" "pluggy" "trove-classifiers" \
     "packaging" "setuptools" "wheel"
   ```

   两个本仓库服务用 `pip install -e` 安装，构建隔离还会用到 `hatchling`，所以
   build backend 也要放进 wheel 目录。

2. 把 `vendor/wheels` 拷到目标机，安装时关闭索引：

   ```bash
   sudo PIP_NO_INDEX=1 PIP_FIND_LINKS=/srv/vendor/wheels \
     bash center/deploy/install.sh
   ```

3. embedding 模型（可选）：`pip download` 不会下载 HuggingFace 模型。需要语义检索时，
   在联网机器上把模型缓存（`HF_HOME`）一起拷过去，并设置离线变量：

   ```bash
   HF_HOME=/srv/hf-cache
   HF_HUB_OFFLINE=1
   TRANSFORMERS_OFFLINE=1
   EDU_EMBEDDING_MODEL=BAAI/bge-small-zh-v1.5
   ```

   不配模型时 embedding 服务仍可用内置哈希（字面匹配，不是语义检索）；中心控制台会如实标注。

4. 离线升级同理：把新版本 `center-<version>.tar.gz` 拷过去，用
   `upgrade.sh --archive`，pip 仍读 `PIP_NO_INDEX` / `PIP_FIND_LINKS`。

## 目录与端口

| 路径/端口 | 说明 |
|---|---|
| `/opt/edu-center` | 程序与 venv（`--prefix` 可改） |
| `/var/lib/edu-center` | 数据：`center.db`、`secret_key`、`admin_password.txt`（`--data-dir` 可改） |
| `/opt/edu-center/.env` | 两个服务共用的环境变量 |
| `127.0.0.1:8800` | 中心 HTTP；`/admin` 管理控制台；`/api/health` 健康检查 |
| `127.0.0.1:8890` | embedding 服务；中心用 `EDU_EMBEDDING_URL` 调它 |
| `/var/backups/edu-center` | `backup.sh` 默认备份目录 |

## 备份与升级

- 备份：`sudo bash /opt/edu-center/center/deploy/backup.sh`；
  内部调用 `python -m app.ops.backup create`（`VACUUM INTO` 一致快照），
  默认保留 30 天，权限 0600，并生成 `.sha256`。
- 升级：`sudo bash /opt/edu-center/center/deploy/upgrade.sh --archive ...`
  或 `--git <干净工作区>`；顺序是备份 → 解包/pull → 停服务 → 换代码 → `pip install -e`
  → 重启 → 健康检查。失败时只打印回滚步骤，不自动回滚。
- 回滚：恢复上一版程序快照（`<prefix>/.rollback/<时间>/`）并 `pip install -e`；
  若数据库已被新版本迁移，还要用升级前备份 `restore --force`。SQLite 迁移不保证向后兼容。

建议用 cron 每天备份：

```cron
15 2 * * * root /opt/edu-center/center/deploy/backup.sh >> /var/log/edu-center-backup.log 2>&1
```

## 上线前检查

- [ ] `sha256sum -c` 通过；
- [ ] `.env` 里学校信息、管理员口令、`EDU_COOKIE_SECURE=1` 已确认；
- [ ] 反向代理只在学校网段开放，中心没有公网入口；
- [ ] `EDU_LLM_*` 三项齐备，教师端备课能返回；
- [ ] 备份与恢复各演练一次；
- [ ] 若启用 embedding：`/api/health` 显示 `semantic=true`，并已执行 `/api/kb/reindex`；
- [ ] 只开 1 个 uvicorn worker。
