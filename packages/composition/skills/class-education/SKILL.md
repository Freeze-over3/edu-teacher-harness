---
name: class-education
description: 班级育人的最小记录面：维护班级名册，记录学生的具体观察事实，建立并推进三段式跟进卡；只写事实，不写评价标签，不做家长沟通稿。
whenToUse: 教师说要记录某个学生的具体表现、建跟进卡、推进跟进卡，或维护班级名册时。
---

# 班级育人（class-education）

班级育人只做三件事：名册、观察、跟进卡。所有记录落在教师本机，
字段只有班级、姓名、学号、座位号；不存联系方式、成绩、标签与排名，也不提供家校发送通道。

## 适用场景

- 教师观察到某个学生的具体行为，想留一条事实记录。
- 需要建立「观察 → 证据 → 下一步」的三段式跟进卡，并在一段时间后推进状态。
- 新班级需要登记学生名册（只登记身份四字段）。
- 不适用：家长沟通稿、学生画像、成绩分析、班级排名——本产品明确不做（ADR-0006）。
  教师提出这类需求时明确说明边界，不代写、不代发。

## 输入

| 字段 | 必填 | 说明 |
|---|---|---|
| `class_id` | 是 | 班级 id；不确定时用 `edu_list_classes` 查 |
| `student_id` | 视步骤 | 已登记学生的 id；新学生先用 `edu_add_student` |
| `name` | 建学生时必填 | 姓名 |
| `student_no` / `seat_no` | 可选 | 学号、座位号；不收集其他身份信息 |
| `kind` | 观察必填 | 只能是 `observation` / `communication` / `evidence` |
| `detail` | 观察必填 | 具体发生了什么（时间、地点、可观察行为） |
| `observe` / `evidence` / `next_step` | 建卡必填 | 三段式跟进卡的三段，缺一段建不了卡 |
| `state` | 推进必填 | 只能 `acted` 或 `closed`，且要符合状态机 |
| `note` | 推进必填 | 这次复查看到了什么 |

写记录前先问清「哪一天、什么场景、你看到/听到了什么」。

## 步骤

1. **确定班级。** 调用 `edu_list_classes`，按班级名与年级选中 `class_id`；有多个同名班级时向教师确认。

2. **查名册。** 调用 `edu_list_students`，参数 `{ class_id }`。
   - 学生已存在：记下 `student_id`；
   - 学生不存在：调用 `edu_add_student`，参数 `{ class_id, name, student_no, seat_no }`。
     只传这四个字段；不要传联系方式、成绩、照片、家庭情况或任何标签。同一学号重复登记会以 `student_no_exists` 拒绝。

3. **记一条观察。** 调用 `edu_add_observation`：
   - `student_id`、`kind`、`detail` 必填，`title`、`occurred_on` 可选；
   - `detail` 只写具体事实，例如「周三数学课上连续两次主动上台板演，第二次步骤完整」；
   - 不写「差生」「优等生」「后进生」「排名」「倒数」等标签或排名用语，服务端会以 `label_forbidden` 直接拒绝。

4. **建跟进卡。** 调用 `edu_create_followup_card`：
   - `student_id`、`observe`、`evidence`、`next_step` 必填，`due_on` 可选；
   - `observe` 写观察到的现象，`evidence` 写能支撑判断的具体证据，`next_step` 写下一步怎么做；
   - `evidence` 不能与 `observe` 完全相同（`evidence_not_specific`），否则说明证据还不够具体。

5. **推进跟进卡。** 调用 `edu_review_followup_card`：
   - `card_id`、`state`、`note` 必填，`next_due_on` 可选；
   - 状态只能 `watching → acted → closed`，不能跳级或回退；
   - 每次推进都要写 `note`（复查结论），例如「已与本人约定每天交一次订正，三天后复查」。

6. **家长沟通稿：不做。** 本产品没有家校发送通道（ADR-0006）。教师要求代写家长消息、评语或沟通稿时，
   明确说明「本产品不提供家长沟通稿与发送」，可以建议教师线下沟通；**不代写、不代发、不把学生个案发给云端模型**。

7. **需要引用外部资料时。** 例如引用育人案例、校内制度，先用 `edu_search_knowledge` 检索；
   引用要带 `chunk_id` 与出处，**不编造**来源或学生信息。

## 产出

- 名册变更：新增学生的 `student_id` 与身份四字段。
- 观察记录：`kind`、`detail`、发生日期。
- 三段式跟进卡：`observe` / `evidence` / `next_step` / `state` / `due_on`，以及每次推进的复查结论。
- 教师可直接在班级育人页查看的结果（数据在本机）。

## 权限与出云

- 学生姓名、学号、座位号、观察记录、跟进卡属于未成年人数据，只存本机，**不得把名册或个案原文发给云端模型**。
- 需要模型帮助整理时，先脱敏成不含身份的描述（去掉姓名、学号、座位号），只保留可观察事实。
- 引用公共库 / 校本库资料时注明 `permission` 与出处；`restricted` / `controlled` 或 `outbound_class=controlled` 的内容不得发给云端模型。
- 引用要带 `chunk_id`（中心命中）或 `doc_id` / 标题（个人命中）；**不编造**来源、制度条款或学生信息。

## 确认

- 记录观察、建卡、推进卡、登记学生都只写本机，不需要确认中心。
- 任何对外动作——导出名册/观察记录、把个案发给他人、家长沟通——先调用 `edu_request_confirmation`：
  - `kind`：`external_send` 或 `archive`；
  - `risk`：`high`；
  - `title` / `summary`：写清导出什么、给谁；
  - `rationale`：高风险必填，说明为什么必须导出或发送。
  确认中心逐条通过后才可继续。本产品没有家校发送通道，不要承诺「已发给家长」。

## 失败处理

- **缺令牌 / 401**：提示教师重新登录，不要循环重试。
- **`label_forbidden`**：记录里出现了标签或排名用语；改写成具体事实后再提交，不要换个同义词绕过。
- **`evidence_not_specific`**：证据与观察雷同；补上可核对的事实（时间、次数、作品、原话）。
- **`card_transition_not_allowed`**：状态跳级或回退；按 `watching → acted → closed` 逐步推进。
- **`student_no_exists`**：本班已有该学号；用名册里已有的学生，或先核对学号。
- **`text_too_short` / `text_too_long`**：按字段长度要求补全或精简（观察内容至少 2 个字）。
- **找不到学生**：先 `edu_list_students` 查，必要时 `edu_add_student` 补登记；不要凭姓名猜 `student_id`。
- **引用对不上原文**：删除该引用或换有出处的材料，**不编造**。
## 检索与证据角色（v5 知识库）

检索时先按模块传 `module`（lesson/homework/class-edu/meeting），中心只召回该模块允许的归属区。
结果带 `evidence_role`：

- `constraint`（课标/制度）：必须遵守，不能被人个案例覆盖；
- `reference`（校本/个人案例）：可参考，不是规则；
- `adaptation`（班级学情）：只用于差异化，不带无关学生信息。

引用顺序按 constraint → reference → adaptation；`cloud_allowed=false` 的片段（教材正文、班级/学生、受控）不得进入云端 prompt。