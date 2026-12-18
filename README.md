# edu-harness · 教师工作台

教师端产品：以 DeepSeek Harness（DSH）为唯一执行循环，教师电脑上跑本机数据服务与工作区，
学校服务器（NAS）上跑校内中心。教师不接触模型密钥，公共资料出校、私有资料不出门。

> 本仓库是完全独立的产品，不继承、不引用、不共享任何既有产品的代码、品牌与资源目录。

## 形态

| 位置 | 组件 | 内容 |
|---|---|---|
| 教师电脑 | DSH 运行时 + 产品 bundle | 会话、工具、审批、页面（9 个教学页）、Office/shell |
| 教师电脑 | 本机服务 `services/workbench`（127.0.0.1） | 课程包与成品文件、作业、班级、学生、个人知识库、确认中心、本机审计 |
| 学校服务器 | 校内中心 `services/center` | 账号与令牌、公共库/校本库检索、模型网关、审计、事件、能力包、管理控制台 |
| 外部网络 | 学校采购的云模型 | 生成；密钥只在中心 |
| 桌面壳（后续） | Tauri | 窗口、托盘、单实例、更新分发；不放业务逻辑 |

数据落位、审批单点、失败降级见 [docs/architecture.md](docs/architecture.md)；
可视化的当前架构见 [docs/architecture-diagram.md](docs/architecture-diagram.md)（根目录 `架构设计图.png` 是旧设计稿，不能直接用）；
决策见 [docs/adr/0013](docs/adr/0013-fused-architecture.md) 与 [docs/adr/0014](docs/adr/0014-workbench-and-center-implementation.md)。

## 仓库布局

```
docs/                     架构、ADR、运维、状态
teacher/                  教师工作台交付块：构建脚本 + 安装包说明
center/                   中心服务器交付块：部署脚本（systemd/备份/升级）+ 打包说明
services/center/          校内中心（FastAPI + SQLite）
services/workbench/       教师本机数据服务（FastAPI + SQLite）
services/embedding/       校内 embedding 服务（哈希 / 句向量）
packages/composition/     自有 DSH 组合层：bundle 补丁、启动器、桥接、原生工具、守卫、技能
packages/client-education 教师端界面插件（9 个页面 + 侧栏）
apps/desktop/             桌面壳（占位，尚未开始）
infra/docker/             校内中心容器化
scripts/                  校验与端到端脚本
```

## 快速开始

需要用本机通用题库备课或组卷时，请参阅[通用题库的来源、安装和更新说明](docs/general-bank.md)。5 万题数据包由 Releases 单独提供，日常同步源码无需下载。

### 1. 校内中心

```powershell
cd services\center
python -m venv .venv
.\.venv\Scripts\pip install -e ".[dev]"
$env:EDU_DATA_DIR = "E:\edu-center-data"
$env:EDU_SCHOOL_NAME = "示例中学"
$env:EDU_ADMIN_PASSWORD = "<至少 12 位>"
.\.venv\Scripts\python -m uvicorn app.asgi:app --port 8800
```

种子数据（开发用）：`EDU_SEED_ON_START=1`，账号 `admin01 / edu-admin-2026`、`teacher01 / 123456`（演示账号口令；正式建号仍要求至少 12 位）。
管理控制台 `http://127.0.0.1:8800/admin`。详见 [services/center/README.md](services/center/README.md)。

### 2. 本机服务

由启动器拉起，也可以单独跑（调试用）：

```powershell
cd services\workbench
$env:EDU_CENTER_URL = "http://127.0.0.1:8800"
$env:EDU_WORKSPACE_ROOT = "E:\teacher-workspace"
..\center\.venv\Scripts\python -m uvicorn app.asgi:app --port 8811
```

数据在 `data/local/edu.db` 与 `data/local/files/`；接口见 [services/workbench/README.md](services/workbench/README.md)。

### 3. 教师端 harness

```powershell
cd packages\composition
npm install
..\..\scripts\install-bundle.ps1     # 把产品 bundle 装进 profile 并校验组合
node launch.mjs --dump-config        # 只看组合结果
node launch.mjs                      # 登录中心 → 拉起本机服务 → 启动 Web 工作台
```

启动器做的事：`EDU_CENTER_URL`（默认 `http://127.0.0.1:8800`）登录 → 建/复用 profile →
拉起本机服务 → 把令牌与身份交给它缓存 → 首次同步配置与事件 → 启动 DSH。
默认每次都要登录；`EDU_REMEMBER=1` 复用 12 小时内的令牌；自动化用 `EDU_TOKEN`。

## 验证

```powershell
cd services\center; .venv\Scripts\pip install -e ".[dev]"; .venv\Scripts\python -m pytest tests -q
cd services\workbench; .venv\Scripts\pip install -e ".[dev]"; .venv\Scripts\python -m pytest tests -q
node scripts\check-bridge.mjs
node scripts\check-client-bundle.mjs
python scripts\verify_e2e.py            # 真进程：中心 + 本机服务，全链路
```

交付状态与目标对账见 [docs/status.md](docs/status.md)；部署、备份、升级与排障见 [docs/operations.md](docs/operations.md)。

## 打包
教师工作台安装包与中心服务器部署包见 [PACKAGING.md](PACKAGING.md)：

```powershell
powershell -NoProfile -File teacher/packaging/build-teacher.ps1   # → dist/teacher/
```

```bash
bash center/packaging/build-center.sh                             # → dist/center-<version>.tar.gz
```

## 学校策略

- **账号**：由校内中心签发，教师端无注册、无第三方登录（ADR-0007）；停用即撤销全部会话；
- **模型**：统一由中心配置并经网关转发，教师端零密钥、看不到模型设置（ADR-0007）；未配置时明确 503；
- **知识库**：公共/校本在中心做向量 + 关键词检索，个人资料留在本机用关键词检索（ADR-0013 D3）；
- **审批**：单一策略点——工具前审 + 内容后审，高风险逐条、低风险可批量且可撤销（ADR-0013 D6）；
- **能力包**：基础能力不可关闭，其他由学校按包开关（ADR-0011 / ADR-0013 D11）；
- **离职**：只撤权，不销毁教师本机数据（ADR-0013 D8）；
- **插件**：安装/更新只认 `EDU_PLUGIN_REGISTRY` 私有源（ADR-0008）。

## 已知限制

- Tauri 壳未实现，目前用浏览器打开 DSH Web 工作区；
- 教师换机不自动恢复课程包与作业：本机库是唯一副本，导出/导入未做；
- 权限档只有 `public/school/restricted`，没有按教研组/角色的细粒度授权；
- 默认 embedding 是字符哈希（字面匹配），生产需配 NAS 上的 embedding 服务并重建索引；
- 作业外发、成绩导出尚未在页面上强制建确认（备课与工具发起已覆盖）；
- 中心只有登录节流，接口级限流未做；SQLite 单副本；
- 班级育人只做名册、观察记录与跟进卡；家校沟通稿与学生画像按 ADR-0006 不做；
- `packages/mcp-education` 不再接入产品（ADR-0012 保留作第三方 MCP 参考实现），`services/cloud` 已重构为 `services/center`。

## 隔离规则

- 本仓库不放入 DSH 源码；DSH 作为 npm 依赖按精确版本安装；
- 不引用 `E:\MSfuture\多端教育系统` 等既有产品的路径：迁移是把领域规则重写进来，不是链接过去；
- 品牌、图标、文案在 `packages/composition/brand/` 下独立维护。
