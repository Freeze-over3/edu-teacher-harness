# 协作指南

本仓库是「教师工作台」产品源码。代码库当前由多人协作开发，所有改动通过 GitHub Pull Request 合入 `main`。

流程基准见 [docs/github-flow.md](docs/github-flow.md)（GitHub Flow 本仓库版）：`main` 永远可发布；改动走短命主题分支 → 本地预检 → 由维护者发令后推送 / 开 PR → CI 全绿 + 评审 → 由维护者发令后 merge commit 合并。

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

从最新 `main` 切出，一个分支只做一件事，合并后立即删除（本地与远端）。命名用斜杠前缀：

| 前缀 | 用途 |
|---|---|
| `feat/<范围>` | 新功能，例如 `feat/homework-exam-bank` |
| `fix/<范围>` | 缺陷修复，例如 `fix/lesson-prep-pdf-export` |
| `docs/<范围>` | 只改文档 |
| `chore/<范围>` | 构建、依赖、脚本等杂项 |

## main 分支保护（当前状态与启用清单）

仓库是**私有仓库**，账号是 **GitHub Free 方案**。GitHub 的分支保护有方案门槛：

> Protected branches are available in public repositories with GitHub Free …, and in public and private repositories with GitHub Pro, GitHub Team, GitHub Enterprise Cloud …
> — [GitHub REST API · Protected branches](https://docs.github.com/en/rest/branches/branch-protection)

因此 **classic 分支保护与 Ruleset 目前都开不了**。这不是配置遗漏，是方案限制。两条出路：

1. **升级 GitHub Pro**（推荐）：升级后照下面的清单勾选，平台就会真正强制；
2. 把仓库改公开：不建议，源码不该公开。

### Free 方案下的替代：推送守卫

`.github/workflows/guard-main.yml` 会在每次往 `main` 推送时检查这次提交是不是 PR 合入的。不是的话，它会开一条 Issue 记录，并把这次检查标红。

它**拦不住推送，只留痕**。紧急情况（线上事故要立刻热修）可以在提交信息里带 `[skip-guard]` 跳过这一次。

### 升级 Pro 后照着勾

**Settings → Branches → Add classic branch protection rule**

| 选项 | 取值 |
|---|---|
| Branch name pattern | `main` |
| Require a pull request before merging | 开 |
| Required number of approvals before merging | `1` |
| Dismiss stale pull request approvals when new commits are pushed | 开 |
| Require approval of the most recent reviewable push | 开 |
| Require status checks to pass before merging | 开 |
| Require branches to be up to date before merging | 开 |
| 必过的状态检查 | `静态检查`、`校内中心测试`、`本机服务测试` |
| Require conversation resolution before merging | 开 |
| Allow force pushes | 不开 |
| Allow deletions | 不开 |
| Do not allow bypassing the above settings | 保持不勾（个人仓库默认管理员可绕过，避免把自己锁死） |

若改用 Ruleset，等价配置是：目标 `refs/heads/main`，强制级别 `active`，规则含 `pull_request`（approving_review_count=1、required_review_thread_resolution、dismiss_stale_reviews_on_push、require_last_push_approval）、`required_status_checks`（上面三个 context、strict=true）、`non_fast_forward`、`deletion`。

不要往 `main` 直接推。改动按「一组能自己验完的改动」走 PR，**不必每次提交都开一个**——什么时候该开见 [docs/协作例程.md](docs/协作例程.md)。为什么这条目前靠约定而不是平台强制，见下一节。

## 日常开发回路

完整操作手册见 [docs/协作例程.md](docs/协作例程.md)（怎么改、怎么验、怎么合 PR）。

本地验证用**开发直连**：profile 里的五个插件指回仓库源码，改完刷新浏览器即生效，不必每次重装。

```powershell
.\scripts\install-bundle.ps1 -Link
```

验收与发版前用默认的拷贝模式收口（去掉 `-Link`）。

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
3. 至少需要 **1 个 approve**，作者自己不能 approve 自己的 PR。
4. CI 必须全绿。
5. 合并统一用 **merge commit**（保留 PR 号，`main 推送守卫` 依赖 `Merge pull request #N` 或标题里的 `(#N)` 判定；不用 squash / rebase 合并）。

> 第 3、4 条目前是**约定而非平台强制**——Free 方案下私有仓库开不了分支保护（见上一节）。升级 Pro 开启保护后，它们才成为硬性门槛。

## 提交前必须自己跑一遍

CI 跑的是同样的命令，本地先跑能省掉一轮往返。也可以一条命令跑完静态四项：`.\scripts\preflight.ps1`（加 `-WithTests` 连两个 pytest 一起跑）。装上 pre-push 钩子后每次 push 自动跑这四项：`powershell -NoProfile -ExecutionPolicy Bypass -File scripts\install-hooks.ps1`（等价于 `git config core.hooksPath .githooks`）；应急可 `git push --no-verify`：

```powershell
node scripts\check-skills.mjs          # 技能集结构与工具引用
node scripts\check-client-bundle.mjs   # 客户端插件产物
node scripts\check-contract.mjs        # 页面调用契约

cd services\center
python -m venv .venv
.\.venv\Scripts\pip install -e ".[dev]"
.\.venv\Scripts\python -m pytest -q

cd ..\workbench
python -m venv .venv
.\.venv\Scripts\pip install -e ".[dev]"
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

`静态检查` 永远运行；`校内中心测试` 仅在 PR 改动触及 `services/center/`、`services/workbench/app/migrations/` 或 `ci.yml` 时运行；`本机服务测试` 仅在改动触及 `services/`、`packages/`、`scripts/`、`teacher/` 或 `ci.yml` 时运行（由 `changes` job 判定；被跳过的测试 job 在 GitHub 上记为 success）。仅改文档的 PR 因此只跑 `静态检查`。

## 发布

出包用 `teacher\packaging\build-teacher.ps1` 从 `main` 产出；打包验证通过后在同一个 `main` 提交上打 annotated tag `teacher-vX.Y.Z` 再推送（`git tag -a teacher-vX.Y.Z -m "教师工作台 X.Y.Z"`；`git push origin teacher-vX.Y.Z`）。tag 只从 `main` 最新提交创建，不移动、不删除；详见 [docs/github-flow.md](docs/github-flow.md) §12。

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
