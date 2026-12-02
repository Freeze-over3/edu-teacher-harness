# 打包总览（PACKAGING）

仓库交付分成两块：**教师工作台**（Windows 教师电脑）与**中心服务器**（Linux/NAS）。
两块各自独立构建、独立升级；本文件是给发布同学的一页索引。

## 两块各是什么

| | 教师工作台 | 中心服务器 |
|---|---|---|
| 目录 | [`teacher/`](teacher/README.md) | [`center/`](center/README.md) |
| 运行位置 | 教师电脑（Windows 10/11 x64） | 学校服务器 / NAS（Linux） |
| 内容 | DSH 运行时、产品组合层、9 个教学页、本机服务、技能、Python 依赖 | 中心服务、embedding 服务、systemd 单元、环境变量样例、备份/升级脚本 |
| 数据 | `<安装根>\data\`（本机唯一副本） | `<data-dir>/center.db` 与秘密文件（SQLite 单副本） |
| 依赖前提 | Node 24.9+、Python 3.11+、PowerShell 5.1 或 7（装依赖用） | Linux + systemd、Python 3.11+ |
| 产物 | `dist/teacher/`（绿色目录，可 zip） | `dist/center-<version>.tar.gz` + `.sha256` |
| 业务代码 | `packages/composition`、`packages/client-education`、`services/workbench` | `services/center`、`services/embedding` |

## 各自一条构建命令

在仓库根执行（Windows：`powershell` 5.1 或 `pwsh` 7 均可）：

```powershell
powershell -NoProfile -File teacher/packaging/build-teacher.ps1
# → dist/teacher/（约 700–800 MB，含随包 node_modules）
```

在仓库根执行（Linux / Git Bash）：

```bash
bash center/packaging/build-center.sh
# → dist/center-<version>.tar.gz 与 .sha256
```

两条命令都只做文件复制/归档，不执行 `npm install`、`pip install`、`docker`，也不联网。
教师包要求构建机上 `packages/composition/node_modules` 已存在（先 `npm ci`）；
中心包不依赖任何已安装的 Python 环境。

## 产物里有什么

```
dist/teacher/                         dist/center-0.1.0.tar.gz
├─ start.cmd                          └─ center-0.1.0/
├─ install-deps.ps1                      ├─ services/center/
├─ VERSION                               ├─ services/embedding/
├─ packages/composition/                 ├─ center/deploy/
│  ├─ launch.mjs                         ├─ docs/operations.md
│  ├─ bundle/ bridge/ tools/ guard/      └─ VERSION
│  └─ node_modules/（含 DSH）
├─ packages/client-education/
└─ services/workbench/
```

两边的 `VERSION` 都记录版本、构建时间；部署/升级前后用它核对现场版本。
教师包额外记录钉住的 DSH 版本与 bundle/client 版本；中心包额外记录 git commit。

## 版本一致性（ADR-0013 D9）

教师端的产品版本只有一个：`packages/composition/package.json` 的 `version`。

- **壳（Tauri）版本 = 产品版本 = `@edu-harness/bundle-education` 版本**，当前都是 `0.1.0`；
- **DSH 运行时钉精确版本**，当前 `0.2.2-rc.1`（`packages/composition/package.json` 的
  `dependencies."@deepseek-ai/dsh"`）；
- 三者是**同一次发布中绑定**的关系，不是三个数字相等：DSH 有自己的上游版本号；
- **不允许只升其中一个**。升 DSH 必须同时更新 bundle 的 `engines.dsh` 与补丁、重新跑组合校验、
  升产品版本，再一起出教师包与壳；壳不能单独升级导致运行时版本漂移；
- 中心服务器版本（`services/center/pyproject.toml`）与教师端可以独立发布，但发布记录里要写清
  本次教师包对应的中心最低版本；中心 API 变更时先升中心、再发教师包。

`teacher/packaging/build-teacher.ps1` 在构建时校验：

1. composition 与 bundle 的 `version` 相等；
2. bundle 的 `engines.dsh` 等于 composition 依赖的 DSH 版本；
3. 产物 `VERSION` 写入 `version`、`dsh`、`bundle`、`client`。

不一致会直接失败，避免“壳/运行时/bundle 各发各的”。中心包构建时把版本与 commit 写进 `VERSION`。

## 发布注意

- `dist/` 是构建产物，根 `.gitignore` 已忽略；**不要 `git add -f` 或提交**；
- 教师包的 `node_modules` 是原样拷贝，保证离线可用；不要把它替换成符号链接；
- 中心包会排除 `.env`、`data/`、数据库与秘密文件，构建脚本会扫描并拒绝打包含这些文件的包；
- 桌面壳（Tauri）已能编译并产出 NSIS 安装包：`cd apps/desktop && npm run build`
  → `src-tauri/target/release/bundle/nsis/教师工作台_<版本>_x64-setup.exe`；
  **尚未**把 `dist/teacher` 作为资源合进安装包，也尚未签名；
- 安装器与签名的后续路径见 [`teacher/packaging/README.md`](teacher/packaging/README.md)
  与 [`apps/desktop/README.md`](apps/desktop/README.md)；
- 部署、备份、升级、排障的完整步骤见 [`docs/operations.md`](docs/operations.md)，
  中心打包的裸机/容器与离线 wheels 见 [`center/packaging/README.md`](center/packaging/README.md)。

## 最短验证路径

```powershell
# 教师包（构建机）
powershell -NoProfile -File teacher/packaging/build-teacher.ps1
node scripts\check-client-bundle.mjs
```

```bash
# 中心包（构建机 / 目标机）
bash center/packaging/build-center.sh
cd dist && sha256sum -c center-*.tar.gz.sha256
tar -tzf center-*.tar.gz | head
```

目标机上的完整验收（干净虚拟机、非管理员、离线、升级/回滚）见
[`teacher/packaging/README.md`](teacher/packaging/README.md) 与
[`center/packaging/README.md`](center/packaging/README.md) 的检查清单。
