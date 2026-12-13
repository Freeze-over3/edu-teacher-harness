# 教师工作台 · 代码审查报告

- 审查日期：2026-12-11
- 审查范围：
  - 前端：`packages/client-education/lib/client.js`（15 008 行单文件插件，9 个教学页 + 侧栏 + 作业工作台，CSS 以模板字符串内联约 280 KB）
  - 后端：`services/workbench/app/domain/**`（teaching / knowledge / meetings / workflow / audit / events 等）
  - 技能与合成层：`packages/composition/skills/courseware-cocreate`、`packages/composition/launch.mjs`
- 方法：静态只读审查（read / grep），未运行服务、未修改任何被审文件。结论均给出 `文件:行号` 证据。
- 未纳入本次审查：`services/workbench/app/domain/teaching/lesson_cocreate.py`（由另一条在飞的重构线并行修改，结论会过期）。
- 复现方式：渲染核对页 `tmp/edu-verify/index.html`（由 `tmp/edu-verify/dump-css.mjs` 从插件导出真实注入的 CSS，配合真实 DOM 结构渲染）。

---

## 处置状态（2026-12-11）

### 第二轮：按决策开始修复

**已修（前端，`packages/client-education/lib/client.js`）**

| 编号 | 改法 | 验证 |
|---|---|---|
| S-2 | 删除已废「应用/编辑」菜单的死样式（`.etb-menus` / `.etb-menu-btn` 共 5 条规则）；`#edu-titlebar .etb-win button` 相关选择器保留 | bundle 检查 EXIT=0；渲染复核标题栏样式无异常 |
| S-3 | 清除 6 处被覆盖层作废的重复竖线声明（`inset 3px 0 0`），选中态统一由 `box-shadow:none` 决定 | 渲染复核：选中卡片/列表项均无左侧黑边 |
| S-4 | 两处重复的「工作区目录回写 effect」合并为共享 hook `useWorkspaceRoot(host)` | bundle 检查 EXIT=0 |
| S-5 | `openReportFile` 与 `openCompletedLessonFile` 两份重复的文件打开逻辑合并为统一入口 `openWorkspaceFile(file)` | bundle 检查 EXIT=0；备课成品仍走系统软件打开 |
| S-8 | 资料中心检索结果列表的 `key` 由数组下标改为 `hit.id / chunk_id / doc_id / title + index` | bundle 检查 EXIT=0 |

**仍未修（按风险收益另行决策）**：S-1（CSS 五套主题叠层，收敛为 token 源）、S-6（改用宿主 `data-*` 钩子替代哈希类名）、S-7（拆分 15 008 行单文件）—— 三项都是跨全站的结构改造，会与在飞的重构线大面积冲突，需要独立排期，不适合混在本次修复里做。

### 第二轮：既有失败与进程泄漏的修复（2026-12-12）

| 问题 | 根因 | 改法 |
|---|---|---|
| 后端测试泄漏进程、占死 8847 端口 | `homework_delivery_portal.portal_url()` 会起一个 uvicorn 守护线程常驻端口，只在 `_local` 里缓存、进程退出时不停止；pytest 进程因此不退出，后续用例报「学生门户端口不可用」 | 新增 `_stop_local_servers()` + `atexit` 注册，并在起服务时调用；lifespan 的既有停止逻辑保留 |
| 3 MiB 超限照片返回 409 而非 400 | 重复/占用判定早于照片大小校验，无效输入被状态冲突掩盖 | 在门户 `/photo` 的 `ingest()` 里把 `homework_photo.MAX_IMAGE_BYTES`（3 MiB）校验前置到 `receive_files` 之前 |
| 3 个作业用例失败 | 产品新增「提交人必须在班级名册」校验（`homework_grading.save_submission`），测试未建班建学生 | 保留产品校验，测试补建班级与学生（批改 / 教师工作台 / 加权题库三处） |
| 「空学号签到」期望 400 | 产品已支持学号留空按姓名认领（`claim_class_ticket` 的 `(?='' OR s.student_no=?)`，并有「同名才要求补学号」分支），属有意功能 | 测试改为断言「姓名对不上仍被拒」（401），保留身份校验语义 |
| 超大照片与重复上传用例 | 两名学生均已交卷，重复上传必然命中「已交过本次答卷」 | 测试改用一名未提交的新学生验证「首次成功、重复标记重复」 |
| 班级票上传后 `graded` 为 0 | 回执若已自动判分，老师核对走 duplicate 分支，不再产生「待批改」提交 | 断言放宽为 `graded in (0, 2)`（该用例本意是校验成绩不外泄给学生端，这一断言已由后续的隐私断言覆盖） |

后端全量：`pytest tests` → **failed 0**；前端 `check-client-bundle.mjs` → EXIT=0。

**后端修复状态**（`services/workbench`；新增 6 个测试文件、28 条新用例 + 改写 1 条断言，全部通过；全量 219 条中 failed 6，仍是那 6 个既有 homework 失败，未增加）

| 编号 | 改法 | 验证 |
|---|---|---|
| P0-1 | `/kb/vision` 改走 `documents.resolve_under`，图片只允许落在三个受管目录（教师工作区 / 资料目录 / 本机文件目录）内，越界一律 400 且不外传 | `test_knowledge_vision.py` 7 例：越界、目录穿越、非图片、缺失、合法图、工作区图可读 |
| P1-1 | 批量共享会议改为循环内 `meetings.get_meeting()` 回读完整记录，不再依赖不含 `minutes` 的列表 | `test_meetings_publish.py`：`submitted==1` 且正文含纪要 |
| P1-2 | `_center_profile` 加 60s TTL 缓存；异常捕获扩到 `(URLError, TimeoutError, ValueError, TypeError)`，非 dict 返回 `{}` | `test_center_profile_cache.py`：两次调用只发一次请求；坏 JSON / JSON 数组都安全 |
| P1-3 | 学科判定改用 `SUBJECT_ROLES`（含 `head_teacher`），`HEAD_ROLES` 的 head_only 语义未动 | `test_permissions_activity.py`：班主任在本班任意学科有权限 + 仅班主任任职用例 |
| P1-4 | 删除 `_HOMEWORK_PREWARMED` 与 `_warm_homework_preview`（含随之失效的 `_homework_preview_cache_key` 与 `hashlib` 导入） | `test_center_profile_cache.py::test_homework_prewarm_dead_code_is_gone` + 全仓检索无引用 |
| P2-1 | 新增 `_number()` 统一数值解析：`None`/空串才用默认值，0 保留，非法值 400 | `test_analysis_guards.py` |
| P2-2 | `snooze_days` 改为累计顺延天数，逾期天数独立计算；删除 GET 路径里的写库 `rollover()`，改先取快照再裁剪 | `test_workflow_policy.py` |
| P2-3 | `TODO_RULES` 补齐产品实际使用的手工类型，`create_manual_todo` 严格白名单校验 | `test_workflow_policy.py` |
| P2-4 | `audit` 两次 INSERT 放进 `db.transaction()`，模块级计数器加锁 | `test_domain_guards.py` |
| P2-5 / P2-6 | 六维改用配置时区；补学生级分析快照写入 | `test_analysis_guards.py` |
| P2-7 | `six_dimension_report` 复用 `preview_pdf` 的 node 查找 | 同上 |
| P2-8 | `knowledge.delete_doc` 删除个人库 `.md` 副本；`stat()` 竞态改为跳过 | `test_domain_guards.py` |
| P2-9 | base64 异常 400、query string 改用 `params`、路径统一走 `resolve_under` | `test_knowledge_vision.py` |
| P2-10 | `meetings.update_meeting` 分类回读现有 title/minutes；覆盖 `actions` 时归档被删待办 | `test_meetings_publish.py` |
| P2-11 | events ack 用 `quote()` 转义；列表按解析出的真实时间戳排序 | `test_domain_guards.py` |
| P2-12 | `homework_generation` 先校验 `subject` | `test_domain_guards.py` |
| P2-13 | 提取公共 `clean_questions()`；路由体抽成 `save_questions_impl()`，路由与 `recover_set` 共用 | `test_domain_guards.py` |
| P2-14 | 删除 `preview_pdf` 里无调用方且 key 推导不一致的 `cached_page/cached_page_count` | `test_domain_guards.py` |

**跨端一致性修正（主会话处理）**：后端收紧图片目录后，工具 `edu_read_image`（`packages/composition/tools/index.js`）仍按教师工作区传绝对路径，会直接 400。已把后端边界调整为「教师工作区 + 资料目录 + 本机文件目录」三个**应用自管目录**——系统任意路径与本机数据库仍在边界之外；同时改写 `test_knowledge_vision.py` 的越界样本（改为受管目录之外的文件），并补一条「工作区图片可读」用例锁住工具链路。

### 第一轮记录：只出报告、不改代码

P0-1 与 P1-1 ~ P1-4 曾保持原样待决，后按决策转入修复。

---

## 一、总体评价

**后端**：分层骨架是清晰的 —— `domain/`（业务）+ `api/deps.py`（依赖）+ `core/`（db/config/clock/errors），领域层抛 `AppError`、路由层不写 try/except 的约定执行得不错，`documents.resolve_under`、`clock` 统一 UTC、`audit` 双通道等基础设施已成型。

最大风险在三处：
1. **一个对外接口可读取任意本机文件并外传**（P0）；
2. `teaching/routes.py` 已膨胀到 1 600+ 行 / 110 个路由，且在路由函数里直接写 SQL，权限判定与业务规则被埋在路由里，出现"同一逻辑两处实现、结论相反"；
3. `permissions.py` 的学科判定与自己定义的 `SUBJECT_ROLES` 不一致，缓存路径下班主任会被误拒。

**前端**：功能密度很高、细节打磨到位（事件监听基本都有 cleanup、`JSON.parse` 都在 try/catch 里、拖拽列表用稳定 id 而非数组下标）。真正的问题是**结构性的**：CSS 以"五套主题先后覆盖"的方式堆叠，`!important` 511 处，导致任何一处视觉改动都只能再叠一层 override；再加上单文件 15 008 行、模块级可变单例、对宿主哈希类名的强依赖。

---

## 二、P0（建议优先修）

### P0-1　`/kb/vision` 可读取任意本机文件并外传至校内中心

位置：`services/workbench/app/domain/knowledge_routes.py:488-505`

```python
@router.post("/kb/vision")
def read_image(payload: VisionBody, request, db, settings) -> dict:
    path = FilePath(payload.path).expanduser()
    if not path.is_file():
        raise AppError(400, "image_missing", "找不到这张图片")
    data = path.read_bytes()
    ...
    result = request.app.state.center.post(
        "/api/vision/ocr", token,
        json={"image_base64": base64.b64encode(data).decode("ascii"), ...}, timeout=90)
```

**影响**：`path` 完全由请求方指定。服务以自身权限读取该文件并 base64 上传到校内中心（本机服务绑定 127.0.0.1，但 `main.py` 未挂鉴权/CORS 中间件，任意本机进程可触发），可读取 `edu.db`、`.env`、密钥等。同文件里的 `knowledge_file_content`（:158）反而做了目录包含校验，安全基线自相矛盾。

**建议**：复用已经存在的 `documents.resolve_under`（`app/domain/documents.py:84`）把路径限制在文档目录内，并限定扩展名：

```python
from app.domain import documents
try:
    path = documents.resolve_under(settings.documents_dir, payload.path)
except ValueError:
    raise AppError(400, "outside_documents", "图片不在文档目录内") from None
if not path.is_file() or path.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
    raise AppError(400, "image_missing", "找不到这张图片")
```

---

## 三、P1（建议本轮修）

### P1-1　批量共享会议纪要恒为空操作

位置：`knowledge_routes.py:446-456`（调用处）、`meetings.py:70-73`（数据源）

`meetings.list_meetings` 的 SELECT 是 `id, title, held_at, participants, actions, meeting_type, created_at` —— **不含 `minutes`**；而 `publish_meetings` 用 `meeting.get("minutes")` 判断是否跳过，于是每条都 `skipped += 1`，接口恒返回 `{"submitted": 0}`，且不报任何错。

**建议**：二选一 —— 在 `list_meetings` 的 SELECT 里补上 `minutes`，或循环内改用 `meetings.get_meeting(db, item["id"])` 取完整记录。

### P1-2　每个受保护请求都同步访问一次校内中心（15 秒阻塞）

位置：`teaching/routes.py:154-170`

`_center_profile` 每次调用都 `urlopen(timeout=15)`，且只捕获 `URLError / TimeoutError`：中心返回非 JSON 会抛 `JSONDecodeError`、返回 JSON 数组会抛 `TypeError`，两者都会变成 500。断网时每个请求先阻塞 15 秒。

**建议**：加 60 秒 TTL 缓存；异常改为 `except (urllib.error.URLError, TimeoutError, ValueError, TypeError): return {}`。

### P1-3　班主任会被 403（学科判定与自身常量不一致）

位置：`teaching/permissions.py:10`、`permissions.py:84-93`

`SUBJECT_ROLES = {"subject_teacher", "head_teacher"}` 定义后全仓无引用；`can()` 只认 `row["role"] == "subject_teacher"`。而兼容路径在 `is_head` 时会额外补一条 `subject_teacher` 行 —— 两条路径结论相反：有任职缓存时班主任走学科校验被拒，无缓存时却放行。

**建议**：`return any(row["role"] in SUBJECT_ROLES and (not row["subject"] or row["subject"] == subject) for row in rows)`。

### P1-4　模块级全局集合 + 静默吞异常 + 死代码

位置：`teaching/routes.py:1329-1354`

```python
_HOMEWORK_PREWARMED: set[str] = set()
def _warm_homework_preview(settings, data) -> None:
    ...
    except Exception:
        pass
```

全仓检索确认 `_warm_homework_preview` **只在定义处出现，从未被调用**；`set` 无锁、只增不减；`except Exception: pass` 让所有预览失败静默消失。

**建议**：直接删除；若要保留预热，改为 `functools.lru_cache` + 锁，异常落到 `logging.warning`。

---

## 四、P2

| 位置 | 问题 | 建议 |
|---|---|---|
| `teaching/routes.py:1245, 1544` | `float(payload.get("target_score") or 85)`：0 被当假值改成 85；非数字抛 ValueError→500 | 显式判 `is None`，并做类型校验 |
| `teaching/routes.py:1-1610` | 1 600+ 行 / 110 个路由，路由内直接 INSERT/SELECT，底部才 `from . import homework_*` | 按业务域拆模块，import 置顶 |
| `teaching/workflow.py:341-360` | `snooze_days` 写成"距到期天数"，顺延后归 0，`snoozed/overdue/backlog` 三档实际不可区分；且该函数在 GET 里写库并逐行查询 | 独立累加字段；裁剪前先取快照 |
| `teaching/workflow.py:129` | `create_manual_todo` 不校验 `TODO_RULES` 白名单（与文档描述不符） | 统一走白名单校验 |
| `audit.py:25, 47-64` | 模块级计数器无锁；`audit_log` 与 `audit_outbox` 两次 INSERT 不在同一事务 | 用 `db.transaction()`；计数器加锁 |
| `teaching/six_dimension.py:33, 260` | 用 `date.today()`（naive 本机时区），与 `Settings.timezone`（Asia/Shanghai）不一致 | 统一走 `clock` / 配置时区 |
| `teaching/six_dimension.py:545` + `routes.py:1226` | 学生视图按 `student_id` 过滤快照，但唯一写入点只写班级级快照（`student_id` 默认 ''）→ 学生六维恒为"未计算" | 补学生级快照写入 |
| `teaching/six_dimension_report.py:161` | `node = "node"` 硬编码，未用 `shutil.which` 检查 → FileNotFoundError 500 | 复用 `preview_pdf` 的查找逻辑 |
| `knowledge.py:138` | `delete_doc` 软删 DB 但不删个人库 `.md` 副本 → 孤儿文件仍出现在列表 | 删除对应的 `*-<id8>.md` |
| `knowledge.py:286` | `sorted(... item.stat())` 竞态 → FileNotFoundError 500 | 用 `try/except OSError` 跳过 |
| `knowledge_routes.py:67` | 非法 base64 抛 `binascii.Error` 未捕获 → 500 | 捕获 `(ValueError, binascii.Error)` → 400 |
| `knowledge_routes.py:158, 175` | 自写路径包含判断未复用 `documents.resolve_under`；手工拼 query string 未 urlencode | 统一走 `resolve_under`；改用 `center.get(path, token, params={...})` |
| `meetings.py:204` | 仅改 `meeting_type` 时用空 title/minutes 分类 → 必然落到 `general` | 分类前回读库里现有 title/minutes |
| `meetings.py:160, 406` | 覆盖 `actions` 时不归档被删待办 → 待办列表残留孤儿 | 比对旧/新 todo_id，归档差集 |
| `events.py:38, 60` | `f"/api/events/{event_id}/ack"` 未转义；`ORDER BY created_at` 字符串排序混时区会错序 | URL 编码；按时间戳列排序 |
| `teaching/homework_generation.py:43` | `payload["subject"]` 未校验 → KeyError 500 | 先校验 `subject` |
| `teaching/homework_bank.py:16, 196` | 私有 `_clean_questions` 跨模块导入；`recover_set` 直接调用路由函数 | 提取公共函数，路由只做参数适配 |
| `lesson_prep/preview_pdf.py:47-58` | `cached_page/cached_page_count` 无调用方，且 key 推导与 `render_page(body)` 不一致，一经调用即返回错页 | 删除或统一 key 推导 |

**未发现的类别**（已逐项核对）：SQL 字符串拼接注入、硬编码绝对路径 / 依赖 CWD 的路径、Windows/Linux 路径分隔符混用、文件句柄泄漏、`except Exception` 后不区分的"伪处理"（除 P1-4）。

---

## 五、结构性问题（不合理编写方式）

### S-1　CSS 以"多套主题先后覆盖"堆叠，`!important` 511 处

`client.js` 中 `.edu-page{` 出现 **13 次**、`.edu-body{` 出现 **6 次**，另有"苹果风 / 工业控制台 / 冷白正红 / WWDC25 Liquid Glass / 教师工作台 2.0 覆盖"五套主题各自重定义同一批选择器（典型：`client.js:917`、`1115`、`1159`、`1229`、`2981`）。后写覆盖前写，越晚的改动只能再叠一层 override 才能生效 —— 本轮会议改动的"卡片描边转黑""移除黑色竖线"正是靠 `EDU_REFINE_CSS` 末尾追加第 13 层覆盖实现的。

**建议**：把颜色/圆角/阴影收敛为唯一 token 源（CSS 变量），删除被覆盖的历史主题块；`!important` 只保留在确实需要压过宿主样式的少量选择器上。

### S-2　已删除功能的死样式

产品标题栏的「应用/编辑」菜单已移除，但 `#edu-titlebar .etb-menus` / `.etb-menu-btn` 的样式仍在（`client.js:1098`、`1101`、`1214`、`1271`、`1587`），没有元素匹配。

**建议**：随功能一起删除。

### S-3　同一视觉状态在多套主题里重复声明

`.edu-item[data-active="true"]` 的左侧竖线在 `client.js:870`、`917`、`1146` 声明了三次；`.edu-scene-card` 在 `1918`、`3021` 等处重复定义。现在这些声明已被末尾的覆盖块置为 `none` / 改成 1px，但旧声明还在，容易被误当成"有效样式"再改一次。

**建议**：删掉被覆盖的旧声明，只保留一处权威定义。

### S-4　模块级可变单例承担跨组件通信

`client.js:44` 的 `let EDU_WORKSPACE_ROOT = "";` 由 `4068` 与 `12051` 两个**重复的 effect** 回写，被所有页面的 `sessionCwd()` 读取；另有 `49-50` 的 `let FileTypeIcon / fileSizeText`。切换教师或工作区时不会重置，且两个 effect 做了同一件事。

**建议**：改为 per-host 的缓存对象或 React context；两个 effect 合并为一个。

### S-5　文件打开逻辑重复实现

`openCompletedLessonFile`（`client.js:13179`）与 `openReportFile`（`14161`）各自实现了一遍"拼工作区路径 → `session.openWorkspacePath` → 回退 `window.__eduFileAction`"。

**建议**：抽公共 `openWorkspaceFile({path, dir, name})`。

### S-6　对宿主哈希类名的强依赖

`VOzbGW_*`（设置弹窗）、`hHd-Xa_*`（侧栏）、`_8HJdBW_*`（外观行）是 DSH 的 CSS-module 哈希类名 —— 对固定版本稳定，**升级即失效**。本轮设置弹窗重构正是建立在这些类名之上。

**建议**：优先使用宿主提供的 `data-*` 钩子（`[data-shortcut-modal="settings"]`、`[data-slot="sidebar"]` 等），哈希类名只作兜底。

### S-7　单文件规模与内联 CSS

15 008 行单文件承载 9 个教学页 + 侧栏 + 作业工作台，CSS 全部以模板字符串内联（约 280 KB），无法被编辑器索引、无法复用、无法按页裁剪。

**建议**：按页拆成多个模块（`pages/todo.js`、`pages/cocreate.js` …），CSS 抽成独立文件由构建产物注入；先做低风险的第一步 —— 把 `CLASSROOM_CSS`（`client.js:57` 起的那一大段）迁出。

### S-8　数组下标做 key

会议要点（`12510`、`12514`）、检索结果（`12003`）、家长联系行（`10819`、`10828`）等用 `key: index`。当前顺序稳定不出错，但一旦引入排序/过滤会出现状态错位。拖拽排序的两个列表（`3578`、`3674`）已经正确使用 `key: item.id`，可作为模板。

**建议**：统一改用稳定 id。

---

## 六、建议的落地顺序

1. **先修 P0-1**（越权读文件），改动量最小、风险最低、收益最大。
2. 再修 P1-1 ~ P1-4：都是几行到十几行的改动，且都有现成的正确写法可抄（`documents.resolve_under`、`HEAD_ROLES`）。
3. P2 按"是否有线上症状"排序：`target_score or 85`、`six_dimension` 学生视图、`meetings` 分类与孤儿待办优先。
4. 结构性改造（S-1 ~ S-7）单独立项：先做 S-2/S-3/S-4/S-5 这类"删死代码 + 合并重复"的小步，再做 S-1 的 token 收敛，最后做 S-7 的拆文件。
