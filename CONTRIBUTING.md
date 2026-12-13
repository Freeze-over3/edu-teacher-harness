# 协作指南

本仓库是「教师工作台」产品源码。代码库当前由多人协作开发，所有改动通过 GitHub Pull Request 合入 `main`。

## 快速开始

```powershell
git clone https://github.com/Freeze-over3/edu-teacher-harness.git
cd edu-teacher-harness

# 本机服务依赖（Python 3.14）
cd services\workbench
python -m venv .venv
.\.venv\Scripts\pip install -e ".[dev]"

# 教师端组合层依赖（Node 24）
cd ..\..\packages\composition
npm install
```

各组件的启动方式见 [README.md](README.md)。

## 分支

从 `main` 切出，命名用斜杠前缀：

| 前缀 | 用途 |
|---|---|
| `feat/<范围>` | 新功能，例如 `feat/homework-exam-bank` |
| `fix/<范围>` | 缺陷修复，例如 `fix/lesson-prep-pdf-export` |
| `docs/<范围>` | 只改文档 |
| `chore/<范围>` | 构建、依赖、脚本等杂项 |

不要往 `main` 直接推。`main` 受保护，只能通过 PR 合入。

## 提交信息

沿用仓库既有风格：**中文祈使句，一句话说清做了什么**。

```
修复作业门户迁移校验
优化成绩诊断窗口并取消手动导入
新增学科组异动与阅卷任务分配
```

不要写「更新代码」「fix bug」这类无信息量的标题。改动较大时，正文用空行分段补充动机和影响。

## Pull Request

1. 从你的分支向 `main` 开 PR，标题同样用中文祈使句。
2. 描述里写清：**改了什么、为什么、怎么验证的**。有截图就附上。
3. 至少需要 **1 个 approve** 才能合入，作者自己不能 approve 自己的 PR。
4. CI 必须全绿。
5. 合并用 squash 或 merge commit 都可以，由评审人决定。

## 提交前必须自己跑一遍

CI 跑的是同样的命令，本地先跑能省掉一轮往返：

```powershell
node scripts\check-skills.mjs          # 技能集结构与工具引用
node scripts\check-client-bundle.mjs   # 客户端插件产物
node scripts\check-contract.mjs        # 页面调用契约

cd services\center
..\workbench\.venv\Scripts\python -m pytest -q

cd ..\workbench
.\.venv\Scripts\python -m pytest -q
```

注意：`scripts\check-bridge.mjs` 需要本机服务在跑，**不属于 CI 检查**，本地按需执行。

## CI 说明

GitHub Actions 跑在 `windows-latest` 上（产品本身是 Windows 优先的桌面端，业务代码里有 `os.name != "nt"` 分支），分三个 job：

| Job | 内容 |
|---|---|
| 静态检查 | 三个 Node 校验脚本，无外部依赖 |
| 校内中心测试 | `services/center` 的 pytest |
| 本机服务测试 | `services/workbench` 的 pytest |

## 改动的额外要求

### 新增或修改技能

技能在 `packages/composition/skills/<kebab-case-name>/SKILL.md`。硬约束：

1. frontmatter 必须有 `name`（与目录同名、kebab-case）、`description`、`whenToUse`；
2. 正文必须有七个小节：`## 适用场景`、`## 输入`、`## 步骤`、`## 产出`、`## 权限与出云`、`## 确认`、`## 失败处理`；
3. 正文提到的每个 `edu_*` 工具，都必须在 `packages/composition/tools/index.js` 里注册；
4. 新技能要加进 `scripts/check-skills.mjs` 的 `SKILLS` 数组；
5. 改了组合层补丁后，确认 `node packages\composition\launch.mjs --dump-config` 里 `customSkillDirs` 指向了 `EDU_SKILLS_DIR`。

详细步骤见 [docs/skills.md](docs/skills.md)。

### 新增工具

工具是唯一的执行面：读写本机服务、落审计、走确认中心。新增后要在 `packages/composition/tools/index.js` 注册 `name: 'edu_...'`，否则技能引用它会报错。

### 新增数据库迁移

迁移放在 `services/workbench/app/migrations/`，命名为 `NNNN_描述.sql`（当前最新是 `0042_meeting_point_due.sql`）。同步补上 `services/center` 侧对应的迁移。

## 红线

### 不要提交密钥

仓库历史上出过明文第三方凭证（钉钉机器人 access_token、应用 Client Secret、企业微信 Secret），已从 git 历史中清除。**任何新凭证都不许进仓库**：

- 放进环境变量或校内中心的配置里，不写死；
- 本地要留的凭证文件，加进 `.gitignore` 并 `git rm --cached`；
- 万一已经推上去，**先轮换密钥**，再谈历史清洗——清洗不等于失效。

参考 `services/center/.env.example` 的写法。

### 不要提交这些目录

`tmp/`、`data/`、`dist/`、`node_modules/`、`.venv/`、`*.pyc` 已在 `.gitignore` 里。临时脚本请放到 `tmp/` 下，别放在源码目录里。

### 不要引入外部产品的代码

本仓库是独立产品：不放入 DSH 源码（DSH 按精确版本作 npm 依赖安装），不引用其他既有产品的路径，迁移是把领域规则重写进来，不是链接过去。品牌、图标、文案在 `packages/composition/brand/` 下独立维护。

## 需要帮助

- 架构与决策：[docs/architecture.md](docs/architecture.md)、[docs/adr/](docs/adr/)
- 当前进度：[docs/status.md](docs/status.md)
- 部署与排障：[docs/operations.md](docs/operations.md)
- 打包：[PACKAGING.md](PACKAGING.md)
