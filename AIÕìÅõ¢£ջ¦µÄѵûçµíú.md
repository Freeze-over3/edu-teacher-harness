# AI 协作对接文档

> 面向下一个直接进入 `E:\MSfuture\edu-harness` 协作的 AI。
> 先读本文，再读源码；不要先改代码。
> 快照：2026-11-21，提交 `dd3da05`，教师包约 758 MB。
> 本仓库不是 DeepSeek Harness 源码仓库；DSH 是钉版本的 npm 依赖。

## 1. 一句话理解

这是**独立教师工作台**：DSH 作为执行循环，本机 FastAPI 存教师数据，校内中心 FastAPI 存账号/知识库/模型网关。
教师端只面对一个桌面工作台和 7 个教学页；模型密钥只在中心。

## 2. 第一次进入先读什么

按顺序：

1. 本文
2. `README.md`
3. `docs/architecture.md`
4. `docs/status.md`（注意：部分内容是旧状态，和源码冲突时以源码为准）
5. `PACKAGING.md`
6. `packages/client-education/lib/client.js` 顶部：`TABS`、`CSS`、`Combo`、`page()`
7. `packages/composition/bridge/index.js`
8. `services/workbench/app/domain/teaching/routes.py`
9. `packages/composition/skills/` 下各 `SKILL.md`

会议结论与合规要求在这些文件里：

- `一些内容的记录/余永泰的个人会议室-元宝笔记.txt`
- `一些内容的记录/余永泰的个人会议室-元宝笔记（排版）.txt`
- `预置知识库内容来源与授权规范V1.0.md`
- `通用教材库合规使用规范V1.0.md`
- `一些内容的记录/测试账号.txt`（测试账号、企微/钉钉应用信息）
- `一些内容的记录/企业微信测试应用.txt`
- `一些内容的记录/钉钉测试应用.txt`
- `一些内容的记录/钉钉测试群机器人webhook.txt`

**教材内容不得预置、不得分发；只允许外部链接；`textbook` 许可强制不走云端。**

## 3. 运行时地图

```text
教师电脑
  edu-shell.exe / start.cmd
    └─ packages/composition/launch.mjs
         ├─ 登录中心（默认 http://47.103.32.230:8800）
         ├─ 启动本机 workbench（127.0.0.1:8811）
         ├─ 本机登录页（127.0.0.1:8812）
         └─ 启动 DSH Web（127.0.0.1:3080）

本机服务 services/workbench
  ├─ FastAPI + SQLite
  ├─ 数据：dist/teacher/data/local/edu.db
  ├─ 工作区：dist/teacher/data/workspaces/teacher01
  └─ 页面通过 /edu/api/* 经 bridge 访问它

校内中心 services/center
  ├─ FastAPI + SQLite
  ├─ 公网/校内：http://47.103.32.230:8800
  ├─ /admin 管理控制台
  └─ 教师令牌、公共/校本库、模型网关、审计、事件、能力包

录音服务（会议记录）
  └─ Docker lvdou-server，127.0.0.1:3000，DB /home/admin/lvdou-server/data/lvdou.db
```

教师端产品版本：`packages/composition/package.json` 的 `0.1.0`；DSH 钉 `0.2.2-rc.1`。
不要单独升级其中一个。

## 4. 目录速查

| 路径 | 作用 |
|---|---|
| `packages/client-education/lib/client.js` | **教师端全部页面**，单文件，原生 `h()`，不是 JSX |
| `packages/composition/bridge/index.js` | `/edu/api/*` → 本机 `/api/*` 白名单；新增页面调用必须在这里加规则 |
| `packages/composition/tools/index.js` | DSH 原生教育工具（备课/作业/班级/会议等） |
| `packages/composition/launch.mjs` | 登录页、启动 workbench、启动 DSH |
| `packages/composition/skills/` | `lesson-prep`、`homework-review`、`class-education`、`meeting-notes`、`k12-*`、`parent-communication` |
| `services/workbench/app/domain/` | 本机业务：备课、作业、班级、六维、会议、家长、资源 |
| `services/workbench/app/domain/teaching/routes.py` | 教学域 HTTP 路由，页面接口大多在这里 |
| `services/workbench/app/migrations/` | SQLite 迁移，按编号递增，启动自动执行 |
| `services/center/app/domain/` | 中心：账号、知识库、模型网关、渠道、录音 |
| `teacher/packaging/build-teacher.ps1` | 构建 `dist/teacher` |
| `scripts/check-contract.mjs` | 检查 `client.js` 调用是否都在 bridge 白名单 |
| `scripts/check-client-bundle.mjs` | 检查页面注册、侧栏、关键 UI 行为 |
| `scripts/check-skills.mjs` | 检查技能 frontmatter 和引用工具 |
| `scripts/render_check.cjs` | Node 桩渲染每个页面，抓立即抛错 |
| `scripts/cdp_eval.mjs` | 连 9222 调试端口执行 JS |
| `dist/teacher/` | 构建产物；不要提交，不要直接改源码后不重建 |

## 5. 当前页面

侧栏只有 7 个：

```text
通知中心 / 备课 / 作业 / 班级育人 / 资源库 / 设置 / 会议记录
```

旧代码里仍可能有 `ClassTab`、`ConfirmTab` 函数，但已经**不在 TABS 里**；不要因为看到函数就重新注册。
`TABS` 在 `client.js` 顶部，页面注册用 `page(Component)` 和 `sidebar.panellist`。

### 备课页当前行为

- 左列纵向：学制、年级、学科、课题、课时、教材、课型。
- 课程包不是备课参数；下方独立「课程包历史」下拉。
- 右列：生成按钮 + 进度。
- 课程文件逐文件确认；未确认不能下载。
- 预览是 PDF 页面转 PNG，每页右上角勾选修改范围；无打印/保存。
- 修改任务提交后自动轮询文件列表，新文件自动重新加载预览。
- 文件列表自动刷新，课程包列表自动刷新；不要加回「刷新」按钮。
- 关键函数：`LessonTab` 内的 `confirmFile`、`openPreview`、`regenerate`。
  **`confirmFile` 必须留在 LessonTab，`objectOptions` 必须留在 HomeworkSetsCard；放错会导致整页空白。**

### 作业页当前行为

- 表单纵向：班级、作业对象、学科、范围、补充范围、题量、难度。
- 「作业对象」= 全班统一 / 分层上游 / 分层中游 / 分层下游 / 班级学生姓名；可输入搜索。
- 班级下拉用自定义 `Combo`，要列出账号所有班级，不能退回 datalist。
- 作业历史是下拉，不是长列表。
- 已删除「同步家长映射」「刷新列表」按钮。
- 预览用 Word 页面图片，参考备课页。
- 作业中心「自建作业中心（演示）」目前只是 UI 演示，不是真实学生端。

### 其他页面

- 通知中心：左边学校通知（来源可能仍是占位），右边待办。
- 班级育人：班级选择、学生、观察记录、跟进卡、六维报告、班级课表、家长沟通。
- 资源库：全局搜索 + 学科/出版社/年级筛选；链接可点；不提供下载/封面。
- 设置：基本只剩工作区；家长通知配置已隐藏，不要重新展开。
- 会议记录：自动同步录音、会议类型、摘要分点勾选、待办自动进待办。

## 6. 关键链路

### 登录

`launch.mjs` 的 `uiSignIn()` 起 `127.0.0.1:8812` 登录页：

- 账号/口令提交到中心 `/api/auth/login`
- 成功后写 token 文件并启动 DSH
- 登录页支持「记住密码 / 自动登录」（localStorage，仅本机）
- 自动化可用 `EDU_TOKEN` 跳过登录

### 页面调用

```text
client.js fetch('/edu/api/...')
  → bridge 白名单匹配
  → workbench /api/...
  → SQLite
```

新增一个页面 API 必须同时改：

1. workbench 路由
2. `bridge/index.js`
3. `client.js`
4. 跑 `node scripts/check-contract.mjs`

### 模型

- 中心 `services/center/app/domain/llm_gateway.py` 转发到学校配置的上游。
- 教师端不持有密钥。
- 家长沟通由 `services/workbench/app/domain/teaching/parent_communication.py` 调中心 `/api/llm/v1/messages`，加载 `parent-communication` 技能。
- `x-edu-data-class: controlled/restricted` 会被中心拒绝；不要把受控教材内容发上去。

### 文件预览

- `lesson_prep/preview_pdf.py`：libreoffice-kit 转 PDF，PyMuPDF 转页面 PNG。
- 备课：`/lesson-plans/{plan}/files/{file}/pages` + `/pages/{n}`
- 作业：`/homework/sets/{set}/preview-pages` + `/preview-pages/{n}`
- 前端只显示图片，所以没有 PDF 打印/保存工具栏。

## 7. 运行、构建、测试

### 直接跑（开发）

```powershell
cd services\workbench
$env:EDU_CENTER_URL = "http://47.103.32.230:8800"
..\center\.venv\Scripts\python -m uvicorn app.asgi:app --port 8811
```

中心用户 `teacher01 / edu-teacher-2026`（开发种子；生产不要用）。
中心管理 `http://47.103.32.230:8800/admin`，种子 `admin01 / edu-admin-2026`。

### 构建教师包

```powershell
cd E:\MSfuture\edu-harness
powershell -NoProfile -ExecutionPolicy Bypass -File teacher\packaging\build-teacher.ps1
# → dist\teacher\
```

构建前必须停：

- `edu-shell.exe`
- 运行 `start.cmd` 的 `cmd.exe`
- 占用 `dist\teacher` 的 node/python
- 8811/8812/9222 端口

常见报错：

```text
The process cannot access the file '...dist\teacher' because it is being used by another process.
```

解决：`taskkill /IM edu-shell.exe /T /F`，结束 `cmd /c start.cmd`，再构建。
构建后如果直接运行 `dist\teacher\start.cmd`，要确认 `EDU_CENTER_URL` 指向 `http://47.103.32.230:8800`，
并设置本机 Python（构建脚本可能覆盖 `start.cmd`）。

### 测试

```powershell
cd services\workbench
..\center\.venv\Scripts\python -m pytest -o addopts="" -q

cd ..\..
node scripts\check-contract.mjs
node scripts\check-client-bundle.mjs
node scripts\check-skills.mjs
node scripts\render_check.cjs
```

当前基线：workbench 78 passed；contract 约 77 页面调用 / 111 条规则；skills 7/7。

### 实际连工作台调试

```powershell
taskkill /IM edu-shell.exe /T /F
$env:EDU_TOKEN = "<teacher token>"
$env:WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS = "--remote-debugging-port=9222 --remote-allow-origins=*"
Start-Process cmd.exe -ArgumentList '/c','start.cmd' -WorkingDirectory 'E:\MSfuture\edu-harness\dist\teacher'
# 等 20s，检查 9222
node scripts\cdp_eval.mjs http://127.0.0.1:9222 "document.body.innerText.slice(0,500)"
```

如果 9222 没起来，通常是旧 `edu-shell`/旧 WebView 实例占着单例；全部结束后再启动。
**不要只看 build 通过就认为 UI 可用；要实际点页面、抓 console。**

## 8. 数据与账号

- 本机 DB：`dist\teacher\data\local\edu.db`
- 本机工作区：`dist\teacher\data\workspaces\teacher01`
- 迁移：`services\workbench\app\migrations/*.sql`
- 测试学生：陈子涵，class `af90ea4708794d7ca93b32f14452dc31`，student `4f8acf0d72d44f51b52831092643099a`
- teacher01 班级：七年级（2）班、五年级（1）班
- 录音服务账号：teacher01 / `edu-teacher-2026`，已复制 8 条录音；中心 env `EDU_RECORDING_ACCOUNTS`

微信/钉钉测试应用参数在 `一些内容的记录/`，不要复制到公开文档或提交到仓库。
根 SSH 信息也只在测试账号文件里；不要写进代码。

## 9. 已知坑（优先看）

1. **单文件 `client.js` 用 Python 字符串替换很容易匹配到第一个同名变量。**
   最近两次空白页都是这个原因：
   - `students` 被塞进 LessonTab；
   - `objectOptions` 留在了 LessonTab。
   改之前先定位函数边界，改完跑 `render_check`，并实际打开页面。
2. **不要改无关页面。** 用户明确要求“没指示的部分不要乱改”。
3. **bridge 会拦未登记路径。** 页面 404/网络失败先看白名单。
4. **确认接口/按钮要同时检查两层**：前端函数是否存在（scope），后端路由是否存在。
5. **构建产物旧包会导致“代码改了没效果”。** 改源码后必须重打，或明确用开发服务器。
6. **预览不要退回 iframe。** PDF 工具栏会暴露打印/保存；现在是页面图片。
7. **不要用 `datalist` 做大列表。** WebView 下只显示一个选项；用自定义 `Combo`。
8. **`useEffect` 不要引用未定义变量。** 最近 `range`/`students` 都造成过整页崩溃。
9. **hooks 不要放在条件分支里。**
10. **`dist/` 不提交。**

## 10. 当前未完成 / 下一步

| 任务 | 状态 |
|---|---|
| 自建作业系统 + 学生端 | 教师端已有真实作业创建/确认/发布/文件/提交与批改接口；缺学生端和真实发放闭环。「自建作业中心（演示）」卡片是静态演示，不代表全部作业能力 |
| 通知中心左侧学校通知 | 仍是占位空态，未接教务系统 |
| 资源库精确教材页链接 | 目前是官方入口链接可点击，未做逐书逐页抓取 |
| 40/40/20 报告 | 有班级层级汇总（`layer_summary`），没有学生级完整报告 |
| 钉钉家长私发 | 按用户要求暂不做 |
| 会议摘要类型模板 | 有类型识别和建议模板，未做深度分型生成 |
| 设置 | 只剩工作区；家长配置隐藏 |
| 教师包壳 | `dist/teacher/shell/edu-shell.exe` 已带；缺的是安装器把整个 `dist/teacher` 合入、壳自启 `launch.mjs`、签名/托盘/单实例。不是“dist 里没有壳” |

演示优先级：登录 → 备课生成/确认/下载 → 作业对象/Word 预览 → 班级育人/六维/课表 → 会议自动同步 → 资源库搜索。

## 11. 协作规则

- 先读再改；改完必须给出“改了什么、怎么验证、还有什么没做”。
- 只改用户点名的页面/流程；不要顺手重构其他页面。
- 修改 `client.js` 后至少跑：`node --check`、`render_check`、`check-contract`。
- 修改后端路由后跑 workbench pytest，并确认 bridge 有对应规则。
- 修改技能后跑 `check-skills`。
- 新建迁移必须递增编号，不能改已执行迁移。
- 涉及外发/家长/教材，先看合规文件；教材内容绝不预置或上传。
- 不把密码、token、SSH 私钥写入代码或提交。
- 不要声称“已验证 UI”除非实际打开页面点击过；CDP 连不上就说明没验证。

## 12. 可直接复制给接手 AI 的启动提示

```text
你在 E:\MSfuture\edu-harness 里协作开发教师工作台。
先完整阅读 AI协作对接文档.md，再读 README.md 和 docs/architecture.md。
只改我点名的页面/流程，不要重构其他部分。
修改 packages/client-education/lib/client.js 前先定位函数边界；
改完跑 node --check、render_check、check-contract、workbench pytest，
并尽量用 9222 CDP 实际点页面验证。
构建教师包前先停 edu-shell、start.cmd 的 cmd 和占用 dist 的 node。
```

获取 teacher01 测试令牌（PowerShell）：

```powershell
$body = @{ account = "teacher01"; password = "edu-teacher-2026" } | ConvertTo-Json
$r = Invoke-RestMethod -Method Post -Uri "http://47.103.32.230:8800/api/auth/login" -ContentType "application/json" -Body $body
$env:EDU_TOKEN = $r.token
```

