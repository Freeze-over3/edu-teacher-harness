# GitHub Flow（本仓库版）

> 本仓库唯一的工作流基准。与 [CONTRIBUTING.md](../CONTRIBUTING.md)、[协作例程.md](协作例程.md)、[AGENTS.md](../AGENTS.md) 冲突时，以本文为准。
> 一句话：**`main` 永远可发布；改动从 `main` 切短命分支 → 本地提交并自检 → 维护者发令后推送、开 PR → CI 全绿 + 评审 → 维护者发令合并 → 删分支、同步 `main`。**

## 1. 原则

1. **`main` 永远可发布**：只有通过 PR 合入的提交才进 `main`；不直接向 `main` 推送。
2. **短命主题分支**：一个分支只对应一件事（一组能自己验完的改动）；合并后立即删除（本地和远端）。
3. **谁改谁验**：推送前在本地跑与 CI 等价的快速检查（`scripts/preflight.ps1`）；CI 只做复核，不是第一次发现错误的地方。
4. **对外动作由人拍板**：推送、开 PR、合并是三个独立动作，分别由维护者发令（见 §5「三枚口令」）。
5. **推送后不改写历史**：分支推送并进入评审之后只追加 commit；修复 CI 红或评审意见一律新提交。

> 为什么不用 Git Flow / develop 分支：本仓库是小团队持续交付的桌面产品，`main` 的每个合并提交都应处于可交付状态；发布由打包脚本（`teacher/packaging/build-teacher.ps1`）从 `main` 产出，不需要长命集成分支。热修走 §8。

## 2. 分支模型

| 分支 | 角色 | 规则 |
|---|---|---|
| `main` | 唯一长期分支，永远可发布 | 只接受 PR 的 merge commit；不直推、不 force push、不删除 |
| `feat/<范围>` | 新功能 | 从最新 `main` 切出；例 `feat/homework-exam-bank` |
| `fix/<范围>` | 缺陷修复 | 例 `fix/lesson-prep-pdf-export` |
| `docs/<范围>` | 只改文档 | 例 `docs/github-flow` |
| `chore/<范围>` | 构建、依赖、脚本等杂项 | 例 `chore/start-desktop` |

- 命名全部小写、连字符分隔、范围用英文短词（如 `classroom-bottom-bar`）。
- 开始新工作前先同步，再从最新 `origin/main` 切出：
  ```powershell
  git fetch --prune
  git checkout main
  git pull --ff-only
  git checkout -b feat/<范围>
  ```
- 分支存在期间若 `main` 前进：在**推送/进入评审之前**先 `git rebase origin/main` 再整理提交；已获得评审（approve）之后不再改写，只能追加提交或让合并方处理冲突。

## 3. 提交

- 提交信息用**中文祈使句**，一句话说清做了什么，至少 4 个字；不要写 `update`、`fix`、`wip`、`修改` 等无信息量的标题（PR 门禁会标红）。
  例：`修复作业门户迁移校验`、`教室页：班级选择移到底部栏，场次下拉向上弹，学情弹窗居中`。
- 改动较大时，正文空一行写动机与影响。
- 本地允许细碎提交（WIP 也可以），**推送前整理**为 1～N 个清晰的语义提交（见 §4 第 5 步）。
- 提交前确认没有密钥、口令、token、Cookie 进入暂存区（`.env`、`data/`、`tmp/`、`dist/` 都已忽略）。

## 4. 一次标准循环

| 步 | 做什么 | 谁发起 | 通过条件 |
|---|---|---|---|
| 1 | 从最新 `main` 切主题分支 | 维护者 / 助手 | `git status` 干净、分支名合规 |
| 2 | 写代码，本地小步提交 | 任何人 | — |
| 3 | 本地门禁：`.\scripts\preflight.ps1`（碰后端加 `-WithTests`）；装了 pre-push 钩子后每次 push 自动跑四项静态检查（§10） | 任何人 | 全部通过 |
| 4 | 口令「推分支」（可选）→ 只 push 到远端同名分支作为远程备份；**不开 PR，不触发 CI** | 维护者 | push 成功 |
| 5 | 口令「发起 PR」→ 整理提交（squash / reword 成语义提交，必要时 rebase 到最新 `main`）→ push → 开 PR | 维护者 | PR 标题与正文符合模板；CI 与「PR 门禁」启动 |
| 6 | CI 红或评审意见 → 在分支上**追加**修复 commit → 本地复跑 → push → 等 CI 再跑 | 作者 / 助手 | CI 全绿、门禁无红标、评审意见已回复 |
| 7 | 口令「合并」→ merge commit → 删本地与远端分支 → 同步 `main` → 回报 | 维护者 | 见 §6 合并门槛 |
| 8 | 新工作回到第 1 步 | — | — |

> 第 4 步（推分支备份）是可选的：网络不稳或跨天未完成时推荐做，只耗一次 push，不耗 CI 与评审。

## 5. 三枚口令（人与助手的契约）

| 维护者说 | 助手 / 协作者做什么 |
|---|---|
| 「推分支」/「发起推送」 | 只 `push` 当前分支到远端同名分支并确认远端 HEAD；**不开 PR**（`ci.yml` 只在 `push main` 与 `pull_request` 触发，所以分支推送不耗 CI） |
| 「发起 PR」 | 若已过本地门禁：整理提交 → push（如未推）→ 向 `main` 开 PR（正文写清「改了什么 / 为什么 / 怎么验证的」）→ 报 PR 号与 CI 状态 |
| 「合并」/「合并 #N」 | 只合 **CI 全绿 + PR 门禁通过 + 至少 1 个 approve** 的 PR；用 merge commit；删本地与远端分支；`main` 同步到 `origin/main`；回报合并结果与仍需处理项 |
| 「修 CI」 | 在现有 PR 分支上追加修复 commit 并 push，不改写已推历史 |

没有口令时：不改写历史、不擅自 push、不擅自开 PR、不擅自合并。不合并也要回报「哪些 PR 为什么没合」（CI 红 / 缺 approve / 冲突），不沉默。

## 6. 合并门槛（缺一不可）

1. **CI 全绿**：`静态检查`、`校内中心测试`、`本机服务测试` 三个 job 全过（`.github/workflows/ci.yml`）。
2. **PR 门禁无红标**：提交信息说清改了什么、PR 描述含「怎么验证的」小节、改动 ≤ 1500 行（`.github/workflows/pr-gate.yml`）。
3. **至少 1 个 approve**：作者不能 approve 自己的 PR。CODEOWNERS 会按路径自动请求评审——`services/center/` 由 @Hailong-Ye 主审；`services/workbench/app/migrations/` 需双方看过。
4. **无冲突**：`main` 已前进时先在本地 rebase 到最新 `origin/main` 再验证；若因此改写了历史需 `git push --force-with-lease`，**仅在尚无 approve 时允许**。
5. **同一主题**：一个 PR 只做一件事，不夹带无关改动。

> 说明：当前账号是 GitHub Free，私有仓库开不了分支保护，1～5 条靠上述门禁与约定保证；升级 Pro 后按 `CONTRIBUTING.md` 的清单开启真正的平台强制。
>
> **自审例外**：作者是维护者、且协作者超过 1 个工作日未回应时，可在 PR 里写明自审结果（本地 preflight + CI 全绿）后合并；但 `services/center/`、`services/workbench/app/migrations/`、`.github/workflows/` 等高风险路径不适用自审，必须 @Hailong-Ye 看过。
>
> **规模建议**：一个 PR 目标 ≤ 400 行改动、单一主题；门禁对 > 1500 行的 PR 标红提醒拆分。大改造拆成多个串行 PR（前一个合并后再开下一个），不要堆叠长分支。

## 7. 合并方式：统一 merge commit

- 合并必须产生 **merge commit**（GitHub 的 *Create a merge commit*），**不用 squash、不用 rebase**。
- 原因：`main 推送守卫`（`.github/workflows/guard-main.yml`）按 `Merge pull request #N` 或标题里的 `(#N)` 判定「是否经 PR 合入」；merge commit 也保留每个 PR 的可回溯边界与 blame 信息。
- 合并后立即清理：
  ```powershell
  git checkout main
  git pull --ff-only
  git branch -d <分支>
  git push origin --delete <分支>   # 若远端存在
  ```
- 只合指定 PR 时按「合并 #N」执行；其他 PR 继续等待。

## 8. 例外：紧急热修

线上事故可以缩短节奏，但不跳过 PR 与 CI：
1. 仍从 `main` 切 `fix/hotfix-<范围>` 分支，只做最小修复；
2. 本地跑 `scripts/preflight.ps1`，开 PR 并写明「热修」与影响面；
3. CI 全绿后立刻用 merge commit 合并；来不及等协作者时由维护者在 PR 上说明原因，事后补评审；
4. 只有在无法走 PR 的极端情况（如 GitHub 不可用）才允许直推 `main`：提交信息必须带 `[skip-guard]`，事后补记录（Issue / PR 说明）并告知协作者。

## 9. 红线

- 不向 `main` 直接推送（紧急热修见 §8）。
- 不把多个不相干的主题塞进同一个分支 / PR。
- 不在推送并评审后改写已推历史（不 `--force`、不 `--amend`）。
- 不跳过本地门禁就 push 并开 PR（至少跑 `scripts/preflight.ps1` 的相关项）。
- 不把密钥、真实凭证、`data/`、`tmp/`、`dist/` 提交进仓库。
- PR 描述不写「应该没问题」，要写实际跑过的命令和结果。

## 10. Free 方案下的等效护栏

| 手段 | 文件 | 作用 |
|---|---|---|
| CODEOWNERS | `.github/CODEOWNERS` | 改动命中路径时自动请求对应人评审 |
| PR 模板 | `.github/pull_request_template.md` | 固定「改了什么 / 为什么 / 怎么验证的」 |
| PR 门禁 | `.github/workflows/pr-gate.yml` | 提交信息、高风险路径、规模、验证段缺失 → 评论并标红 |
| 推送守卫 | `.github/workflows/guard-main.yml` | 非 PR 合入的 main 推送 → 记 Issue 并标红 |
| 本地预检 | `scripts/preflight.ps1` | 推送前跑与 CI 等价的快速检查 |
| 本地钩子 | `.githooks/pre-push`（`scripts/install-hooks.ps1` 一次安装） | 每次 `git push` 自动跑四项静态检查，忘了跑也会被拦下；`git push --no-verify` 仅热修应急 |
| CI 分诊 | `.github/workflows/ci.yml` 的 `changes` job | `静态检查` 永远跑；`校内中心测试`、`本机服务测试` 只在改动触及对应范围（`services/center/`、迁移、`ci.yml`；`services/`、`packages/`、`scripts/`、`teacher/`）时才跑 |

这些**不阻止合并**，但把该做的事变成 PR 上一眼可见的红标。升级 Pro 后按 `CONTRIBUTING.md` 开启真正的分支保护即可。

## 11. 与官方 GitHub Flow 的对照

- 相同：`main` 永远可部署；一切改动经短命分支 + Pull Request；PR 上跑 CI 与评审；合并后立即回到 `main` 开下一个分支。
- 本仓库的增补：因为仓库私有 + Free 方案（开不了平台级保护），额外约定——**三枚口令由人拍板、统一 merge commit、本地预检前置、PR 门禁与推送守卫留痕**。

## 12. 发布与标签（Release）

- 发布物从 `main` 出：`main` 上每个合并提交都应是可打包状态；出包用 `teacher\packaging\build-teacher.ps1`。
- 出包验证通过后，在同一个 `main` 提交上打 annotated tag：`git tag -a teacher-vX.Y.Z -m "教师工作台 X.Y.Z"`，再 `git push origin teacher-vX.Y.Z`；版本号与 `dist\teacher\VERSION` 的 `version` 一致。
- tag 只从 `main` 最新提交创建，不移动、不删除；要重新发布就升版本号。
- GitHub Release（可选、按需）：正文附本次包含的 PR 列表与打包验证记录（`git log --oneline <上个 tag>..<新 tag>`）。
- 不发布就不打 tag；日常 PR 合并不打 tag。

## 13. 时间与 token 预算（写给助手 / 省事的做法）

- 本地门禁只回读结论行（`PREFLIGHT OK` 或失败项），不把整段日志贴进对话；
- 与 GitHub 交互走连接 / 服务端（PR、CI 状态），不为看 PR 把仓库历史拉到本地；
- PR 正文一次写全（改了什么 / 为什么 / 怎么验证的）；CI 红时追加修复后一次回报；
- 回报固定四样：分支 + 提交、改了什么（要点，≤5 条）、验证命令与结果、PR 号与 CI 状态；不贴大段 `git diff`、`git log`；
- 同一个检查在「改过相关文件」之前不重复跑；图像验证优先 1～2 张关键截图或文本断言；
- 能用脚本一次跑完的不拆成多次手工命令；每个主题一个分支一个 PR，避免重复 CI。

## 14. 速查

```powershell
git fetch --prune; git checkout main; git pull --ff-only
git checkout -b feat/<范围>
# …改代码，本地小步提交…
git add -A; git commit -m "中文祈使句：做了什么"
.\scripts\preflight.ps1          # 本地门禁（-WithTests 连 pytest 一起）
# 人说「推分支」→ git push -u origin <分支>（备份，不开 PR）
# 人说「发起 PR」→ 整理提交 → push → 开 PR（CI 自动跑）
# CI 绿 + 门禁过 + ≥1 approve
# 人说「合并」→ merge commit → 删本地/远端分支 → git checkout main; git pull --ff-only
```
