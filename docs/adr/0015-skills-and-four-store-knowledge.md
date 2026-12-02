# ADR-0015 · 采用 Skill 集与四库知识模型（DeepTutor 式）

- 状态：已采纳
- 日期：2026-11-12
- 依据：[ADR-0013](0013-fused-architecture.md)（融合架构）、[ADR-0014](0014-workbench-and-center-implementation.md)（本机服务）
- 参考：明思未来 v4.4 设计稿（Skill 集、DeepTutor 知识库、跨库权限合成）

## 背景

上一轮把执行循环、数据落位、审批单点定了下来，但教学能力还散在三处：能力包提示词、
本机服务接口、工具描述。教师（和模型）看不到"这件事该按什么步骤做"的统一说明，
同一件事在会话、页面、工具里各有一套隐含流程。

知识侧也只有"公共/校本 + 个人"，没有受控库与按人授权的路径，学校把试卷、内部评审
材料放上来时只能整库关闭。

## 决策

### D1 教学能力用 Skill 表达，能力包只决定开关

四个产品技能：`lesson-prep`（备课）、`homework-review`（作业讲评）、`class-education`
（班级育人）、`meeting-notes`（会议记录）。每个技能是一份 `SKILL.md`（DSH 的
`skill-filesystem` 直接发现），写清：适用场景、输入、步骤（工具与参数）、产出、
权限与出云、确认要求、失败处理。

- 技能是**指令**，不是第二个执行循环：所有实际动作仍由 DSH 的工具调用完成（ADR-0013 D1）；
- 能力包（中心配置）决定教师端能用哪些工具；技能只引用工具名，不复制规则；
- 技能随产品分发（`packages/composition/skills`），学校不改技能，只能开关工具集。

### D2 会议记录是"异步任务型技能"的本地等价物

v4.4 把会议整理做成异步任务型 Skill。本产品不引入第二个任务运行时：会议记录就是
一次普通会话里的技能调用——模型整理纪要 → `edu_save_meeting_minutes` 写到本机 →
页面可查。没有守护进程、没有后台队列，也不需要"任务状态机"。

### D3 知识库按四库组织，受控库按人授权

| 库 | 位置 | 谁能检索 | 权限档 |
|---|---|---|---|
| 通用 `public` | 中心 | 全校 | `public` |
| 校本 `school` | 中心 | 全校 | `school` |
| 受控 `controlled` | 中心 | 管理员 + 被授权教师 | `controlled` |
| 教师自有 `private` | 本机 | 本人 | `private` |

受控库的资料默认不进教师检索结果；管理员用 `kb_grants` 按人授权（可带过期时间），
撤销即时生效。教师端看到的是四类结果合在一起的列表，权限档由 `most_restrictive`
合成：只要命中受控库一句，整段答案按 `controlled` 处理，不出云。

### D4 检索留一个后端接缝，而不是把 DeepTutor 焊进来

DeepTutor 1.7.2 的发布包是 CLI/Agent 形态，没有稳定的对外检索 HTTP 接口；直接焊进来
会把中心的部署复杂度抬到"再维护一套 AI 运行时"。因此：

- 默认用内置检索（向量 + 关键词）；
- 配 `EDU_KNOWLEDGE_URL` 时整体交给外部 RAG（DeepTutor/LightRAG/WeKnora 都可以，
  只要按 `app/domain/knowledge/backend.py` 的契约映射）；
- 外部实现自己负责按 `teacher_id`/`is_admin` 过滤受控库；
- 外部不可用返回 502，**不静默回退**——回退会让"受控库"边界悄悄消失。

## 代价

- 技能是 Markdown，改提示词等于改产品文案，需要走评审（比改配置重，比改代码轻）；
- 四库模型让检索路径变长：一次教师检索可能同时碰本机、中心、外部 RAG 三处；
- 外部 RAG 接缝需要学校自己写一层映射（约 50 行），不是开箱即用；
- 会议记录只有"整理 + 存"，没有录音转写与实时协作（交接包里的录音卡能力不纳入）。

## 验收

1. `node scripts/check-skills.mjs` 通过：四个技能、frontmatter 完整、引用工具都存在；
2. `--dump-config` 里 `skill-filesystem` 带 `customSkillDirs`，指向 `packages/composition/skills`；
3. 中心：受控库未授权时教师检索不到，授权后能检到且 `permission=controlled`，过期/撤销后再次隐藏；
4. 本机：会议记录可建、可查、可改、可删，审计里有 `meeting.*`；
5. 外部 RAG：配 `EDU_KNOWLEDGE_URL` 时检索走外部；外部故障返回 502 而不是空结果。
