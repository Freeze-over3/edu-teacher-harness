# 产品接入

这份包是协议与契约，不是可运行的工作台。把它放进 `skills/` 只是第一步；入口、看板、生成期三处没有产品改动，教师仍然看不到问题、也答不上话。

下面按「零开发 → 看板工具 → 生成期」排，先跑通最短闭环。

## 现状（已核对）

| 事实 | 位置 | 影响 |
|---|---|---|
| 备课入口是表单，提交后 `startSession` **不切会话视图** | `packages/client-education/lib/client.js` | 逐问对话在这个入口下教师看不见问题，只看得到轮询 |
| `lessonPrompt` 首句要求加载 `lesson-prep`、`k12-lesson-plan-generator`，并「提交课程包与两份成品」 | 同上 `lessonPrompt` | 与本技能「逐卡阶段不出成品」直接冲突 |
| 提交后 `beginLessonPolling` 每 2.5 秒轮询课程包与文件，12 分钟超时 | 同上 | 生成期有现成进度通道，但只认课程包文件 |
| 人设写死「每次备课交两份成品」 | `bundle/presets/edu.patch.yml` 的 `persona.prefix` | 技能说「先别出成品」，人设在催 |
| 技能目录只把 `name` / `description` 给模型 | `dsh-tool-skill` | `whenToUse` 模型看不到，触发词必须写进 `description` |
| `transcriptView: detailed` 会显示 reasoning 预览与工具行 | `bundle/cordis.patch.yml` | 与本技能「只显示教学判断」冲突，需在看板模式下折叠 |
| `edu_*` 工具全部只声明 `TEXT_OUTPUT` | `packages/composition/tools/index.js` | 没有结构化看板数据可用 |

## 第一步：零开发接入（建议先做）

### 1. 入口

目标形态是「对话 + 看板」一页，不是通用会话页（形态与原型见 `references/05`、`prototype/board-chat.html`）。分两步：

- **过渡**：表单提交后 `runPrompt` 切到会话视图，先把提问跑通；气泡就是消息文本，看板用两行纯文字。明确告诉教师这是临时形态。
- **目标**：新开「共创」页，左对话右看板，事件按 `board.schema.json` 渲染。原型可直接当交互参照。

只保留一个入口。表单 → 后台会话 → 轮询的现有流程，对共创模式不成立。

### 2. 提示词

`lessonPrompt` 改成两段：

```text
先加载 courseware-cocreate 技能，按它的步骤和教师逐项确认；逐卡阶段不要生成 .docx / .pptx，也不要提交课程包。
请为我备一节课：学制=…；年级=…；学科=…；课时=…；教材=…；课型=…；课题=…
```

保留原有的学制、教材版本、沪教版处理；删掉「提交两份成品」「只允许调用一次 edu_save_lesson_plan」这类交付期指令，它们属于汇总之后。

### 3. 提问

用运行时已有的 `ask_user_question`（`presets/edu.patch.yml` 已启用）：

- 一次调用只放一个问题；3 个选项；推荐项放首位但**不预选**；收益/代价写进选项描述。界面里这些选项渲染成气泡内的选项卡，不是弹窗。
- 「自己写」「跳过」用工具原生的 custom / skip，正好对应协议。
- 判断型先不弹选项：先让教师自由说，下一轮再给两个候选。

### 4. 进度

纯文本看板两行即可：

```text
看板 4/9 ████░░░░░ 已答 4 · 已生成 3 · 需复查 1
✅学情 ✅目标 ✅重难点 ▶导入 ⬜探究 ⬜例题 ⬜练习 ⬜评价 ⬜预案
```

需要接界面时读 `schemas/board.schema.json`，不要自己另起一套字段。

### 5. 收尾

汇总确认后沿用现有 `lessonJob` 轮询，但中间插一步「页面清单」：先出 12–20 行页面计划（十几秒），教师确认或改页，再生成文件。

### 6. 需要同步改的两处

- `lesson-prep` 的 `description` / `whenToUse` 去掉「做课件」，或注明「由 courseware-cocreate 汇总后接续」，避免两个技能同时命中。
- 人设加一句例外：「教师选择用 courseware-cocreate 逐项共创时，先完成卡片与页面清单，再生成成品。」

## 第二步：看板工具

新增一个原生工具，参数就是 `board.schema.json`：

```text
edu_courseware_board({ action: "get" | "patch", board_revision, patch })
```

- 每次 patch 成功后 `board_revision` 原子递增；客户端丢弃旧 revision。
- 用 `output.presentationMeta` 带出看板数据，前端按工具名注册 `tool.call.toolview`。
- 看板双视图：课程骨架（默认）、课件页面（汇总后）。页面视图是学生视角，教师备注折叠。
- 生成期复用一个 `artifact` 记录：`queued → running → succeeded`，绑定 `board_revision`；看板再改，旧成品标 `stale`。

## 第三步：生成期

- `slide_plan` → `lesson.json` 直接映射，不从教案重新拆页。
- 分三批渲染：开场与主要活动 → 例题与练习 → 讲评与出口条。
- 每页完成报一页；失败保留已出页面，可重试、可取消。
- `done` 只在「当前 revision 有成功成品」时成立。

## 验收清单

- [ ] 教师能在会话里看到并回答每一个问题（不是轮询页）。
- [ ] 一个问题只出现一次；重复提交不产生第二轮。
- [ ] 答完立刻显示「已收到」，生成失败不显示「已生成」。
- [ ] 改上游卡只影响依赖 + 同约束标签的卡与页面。
- [ ] 汇总页列齐「教师定 / AI 代定 / 跳过 / 需复查」。
- [ ] 页面清单先于文件出现，教师能否决单页。
- [ ] 成品绑定看板版本；看板改动后旧成品标 stale。
- [ ] 与 `lesson-prep` 不重复提问、不重复检索。

## 风险

| 风险 | 处理 |
|---|---|
| `ask_user_question` 阻塞时教师不答 | 只出建议稿，不推进；不要定时自动点 |
| reasoning 流与教学判断同时出现 | 看板模式下折叠 reasoning 与工具行；纯聊天模式在文档里注明差异 |
| 改入口影响现有备课流程 | 保留旧入口一个版本，按会话来源区分，稳定后删 |
| 生成期超时 | 沿用 12 分钟超时，但页面进度可见，超时后可续生成 |
