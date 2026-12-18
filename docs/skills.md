# 产品技能（Skill 集）

> 一页说明：技能是什么、四个产品技能各自解决什么、怎么在组合层挂载、怎么新增，以及它和能力包、工具的关系。

## 技能是什么

技能（skill）是给模型看的**操作说明**，不是第二个执行循环。一个技能就是一个目录：

```
packages/composition/skills/<name>/SKILL.md
```

`SKILL.md` 以 YAML frontmatter 开头，正文写清这件事该按什么步骤做：

```markdown
---
name: courseware-cocreate
description: 一句话说明这个技能做什么、什么时候用。
whenToUse: 教师说什么话、给出什么材料时应该加载它。
---

# 标题

## 适用场景
...
```

DSH 的 `skill-filesystem` 从若干根目录扫描技能，只扫一层：目录形式 `<root>/<name>/SKILL.md`，
或平坦文件 `<root>/<name>.md`。DSH 要求 `name`（kebab-case）与 `description` 必填；
本产品另要求写 `whenToUse`（`scripts/check-skills.mjs` 会检查），让模型更容易判断何时加载。
模型在需要时用 `skill` 工具加载正文，正文不常驻上下文。

技能只写「怎么做」，不复制工具规则，也不直接读写数据。真正的动作由 `edu_*` 原生工具
和 Office 技能（`office-docx` / `office-pptx`）完成。

## 四个产品技能

| 技能 | 解决什么 | 关键工具 | 产出 |
|---|---|---|---|
| `courseware-cocreate` | 备课共创：九卡逐节共创 → 看板与页面清单 → 由备课共创页面生成教案与课件 | `edu_search_knowledge`、`edu_lesson_plan_spec`、`edu_save_lesson_plan`、`edu_attach_lesson_file`、`edu_confirm_lesson_plan` | 课程包（id/version）、`.docx` 教案、`.pptx` 课件、引用清单 |
| `homework-review` | 作业批改后的讲评：按样本口径登记作业与共性错因，生成讲评稿，教师核对两项后确认 | `edu_create_homework`、`edu_record_error`、`edu_generate_review`、`edu_confirm_review` | 作业记录、共性错因清单、讲评稿（带样本范围） |
| `class-education` | 班级育人的最小记录面：名册、具体观察、三段式跟进卡与推进 | `edu_list_students`、`edu_add_student`、`edu_add_observation`、`edu_create_followup_card`、`edu_review_followup_card` | 名册变更、观察记录、跟进卡与复查结论 |
| `meeting-notes` | 把会议纪要整理成结构化记录并保存，支持查询；敏感个案不回填公共库 | `edu_save_meeting_minutes`、`edu_list_meetings`、`edu_get_meeting` | 会议记录（标题/时间/参会人/纪要/待办） |

| `primary-html-courseware` | 课件生成（外部技能包）：页面清单 / 教案 → 单文件 HTML 上课课件 + 一键导出 PPTX（10 套风格、每次独立生成离线主题背景插画 `--bg-svg`、离线放映引擎、构建与质检脚本） | 技能自带 `scripts/build_deck.py`、`qa_deck.py`、`export_pptx.py`（不是 `edu_*` 原生工具） | `.html` 课件、`.pptx` |
备课共创的课件交接默认交给 `primary-html-courseware`（见 `courseware-cocreate/SKILL.md` 第 9 节）；教师明确要「上海课例式 PPTX」时改交 `shanghai-primary-courseware`。它不写 `edu_*` 工具规则，只给模型操作步骤和自带脚本。
四份技能都要求：不编造来源或事实；引用检索结果要带 `chunk_id` 或 `doc_id`/标题；
检索命中 `restricted` / `controlled` 或 `outbound_class=controlled` 时，不把原文发给云端模型；
外发/分发类动作先走 `edu_request_confirmation`。

## 在组合层挂载

技能目录通过 bundle 的 `skill-filesystem` 行挂载，分两步：

1. **启动器注入目录。** `packages/composition/launch.mjs` 用 `here` 解析出
   `packages/composition/skills` 的绝对路径，写进环境变量 `EDU_SKILLS_DIR`：

   ```js
   const skillsDir = join(here, 'skills')
   // ...
   EDU_SKILLS_DIR: skillsDir,
   ```

2. **组合层读取目录。** `packages/composition/bundle/cordis.patch.yml` 给
   `skill-filesystem` 行加配置：

   ```yaml
   - id: skill-filesystem
     disabled: false
     config:
       providerName: edu-skills
       includeDefaultRoots: false
       customSkillDirs: !!js 'process.env.EDU_SKILLS_DIR ? [process.env.EDU_SKILLS_DIR] : []'
   ```

   未设置 `EDU_SKILLS_DIR` 时 `customSkillDirs` 是空数组，不会挂一个空串目录。
   `providerName` 单独取名是因为各教学 preset 自带一个名为 `filesystem` 的
   `skill-filesystem`，同名会按「最近一层优先」遮住产品技能；用不同的提供方名，
   两层结果会合并，产品技能对所有 preset 可见。`includeDefaultRoots: false`
   让这一行只负责产品技能目录，项目技能与用户技能仍由 preset 那一行扫描。

改完补丁后要确认 profile 里安装的 bundle 已同步（`pnpm` / `install-bundle.ps1` 装进 profile 的是安装副本或硬链接，
不是指向仓库的软链；不刷新时 `--dump-config` 可能仍读到旧补丁），再核对：

```powershell
node packages\composition\launch.mjs --dump-config
```

输出里应能看到 `skill-filesystem` 行的 `customSkillDirs` 含 `EDU_SKILLS_DIR`，退出码为 0。

## 新增一个技能

1. 建目录：`packages/composition/skills/<kebab-case-name>/SKILL.md`。
2. 写 frontmatter：`name`（与目录同名、kebab-case）、`description`、`whenToUse`。
3. 正文至少包含七个小节：`## 适用场景`、`## 输入`、`## 步骤`、`## 产出`、
   `## 权限与出云`、`## 确认`、`## 失败处理`。
4. 在 `scripts/check-skills.mjs` 的 `SKILLS` 数组里加上目录名；如果技能要引用尚未
   注册的工具，确认它确实在并行迁移中，再决定是否加入 `PENDING_TOOLS`。
5. 跑校验：

   ```powershell
   node scripts\check-skills.mjs
   node packages\composition\launch.mjs --dump-config
   ```

   校验会检查：目录与文件存在、frontmatter 完整、name 合法且与目录一致、
   七个小节齐全、正文提到的每个 `edu_*` 工具都在
   `packages/composition/tools/index.js` 的 `name: '...'` 清单里。
   不存在的工具会报错并以非 0 退出。
6. 如果新增的是产品级技能，更新本页的四个技能表格与 `docs/status.md`（如需要）。

## 与能力包、工具的关系

- **能力包（中心配置）** 决定教师端能用哪些工具，以及哪些是 `required` 不可关。
  技能不决定开关，只引用工具名；工具被关掉时，技能应明确报「工具不可用」，而不是绕过。
- **原生工具**（`packages/composition/tools/index.js`）是唯一执行面：读写本机服务、
  落审计、走确认中心。技能里的每个动作都要落到一个具体工具与参数上。
- **Office 技能**（`office-docx` / `office-pptx`）负责生成 `.docx` / `.pptx`；
  `edu_attach_lesson_file` 只登记教师工作区里的成品，文件不上传云端。
- **检索与权限**：`edu_search_knowledge` 的每条命中带 `permission`，响应带
  `composed_permission` 与 `outbound_class`。技能负责在正文里落实「受控内容不出云」，
  这是提示词层的边界，工具层只提供事实。

## 校验与排错

| 现象 | 处理 |
|---|---|
| 技能没出现在会话目录 | 先看 `--dump-config` 是否有 `skill-filesystem` 的 `customSkillDirs`；再确认 `EDU_SKILLS_DIR` 指向的目录存在、`SKILL.md` frontmatter 合法 |
| `check-skills.mjs` 报缺少小节 | 按七个小节的标题逐字补齐（含 `## ` 前缀） |
| 报「引用了不存在的工具」 | 在 `tools/index.js` 里找 `name: 'edu_...'`；没有就改技能文案，或等工具落地 |
| 同名技能被遮蔽 | 检查 `providerName`；不要用 preset 已占用的 `filesystem` |
| 改了补丁但没生效 | profile 里是安装副本，重新安装 bundle 或刷新该文件后再 `--dump-config` |

## 备课链路：2026-12-12 起接入 `lesson-plan-coach` / `courseware-coach`

初中语文教案标准流程 · 标准包（v2.3.0）的两个技能已装为产品技能：

| 技能 | 用途 | 接到哪里 |
|---|---|---|
| `lesson-plan-coach` | 教案：分轮问答、13 类课型、正式教案十一模块 | 备课共创各节初稿的 system 提示（`_lesson_draft_system`）：完整加载 `SKILL.md` 与 `references/*.md` 全部参考文件，不做字数截断（2026-12-16 起） |
| `primary-lesson-plan-coach` | 教案（小学学段）：1–6 年级低/中/高年级差异、12 类小学课型与学科适配，产出表格版 Word 教案 | 备课共创初稿与问答：按备课参数（年级/班级）自动切换——一年级~六年级走本技能，其余学段走 `lesson-plan-coach`（`_lesson_skill_name()` / `_lesson_draft_system()`）；完整加载 `SKILL.md` 与 `references/*.md` 全部 14 个参考文件；小学技能目录缺失时自动回退 `lesson-plan-coach` |
| `courseware-coach` | 课件：判断层六项必答集、逐页脚本、.pptx 规格 | 暂只登记，未接运行链路（我们产出单文件 HTML） |
| `primary-html-courseware` | 课件：小学 HTML 课件版式、互动、风格包与质检脚本 | 备课共创课件生成：`_courseware_system()` 完整加载 `SKILL.md`、`references/*.md` 与范例节选；`_build_courseware()` 依次运行 `build_deck.py` → `qa_deck.py` → `qa_render.py`（不合格带原因重试），`_export_courseware_pptx()` 出 PPTX；`EDU_COURSEWARE_SKILL=legacy` 回退旧提示，`EDU_COURSEWARE_RENDER_QA=off` 可关浏览器质检 |

学段自动选择（2026-12-17 起）：`_create_lesson` 由年级（或班级名）判定 `stage`——一~二年级 `primary_low`、三~四年级 `primary_mid`、五~六年级 `primary_high`、七八九年级 `junior`、高中 `senior`（未注明默认 `junior`），并把 `stage` 与 `lesson_skill` 写入备课 meta。小学走独立的小学课型（`PRIMARY_COURSE_TYPES`：拼音、识字写字、字词积累、古诗词、文言文启蒙、阅读、习作与写话、口语交际、整本书阅读、综合性学习、单元复习、试卷讲评）及对应底线与关键词，问答提示附学段要求；`GET /api/lesson-cocreate/options?grade=` 同步返回 `course_types`、`stage`、`lesson_skill`（不传 `grade` 保持原初中列表）。

### 回滚开关（改环境变量后重启本机服务）

- 教案退回旧行为：`EDU_LESSON_SKILL=legacy` —— 初稿只用内置通用提示，不读技能文件。
- 课件退回旧行为：`EDU_COURSEWARE_SKILL=legacy` —— 只用内置 `COURSEWARE_SYSTEM`，不注入 references 校验清单。
- 课件只留单文件 HTML、不导 PPT：`EDU_COURSEWARE_PPTX=off` —— 默认会调技能自带的 `scripts/export_pptx.py` 同步导出 `.pptx`，并把它作为最终展示/下载文件（HTML 仍保留在 `html_path`）。
- 三个开关互不影响；不设即为新行为。技能目录本身可整目录删除，删除后自动退回旧行为。
