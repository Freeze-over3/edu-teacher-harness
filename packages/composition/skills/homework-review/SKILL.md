---
name: homework-review
description: 作业批改后的讲评：按样本口径登记作业与共性错因，生成讲评稿草稿，教师核对两项后确认；任何外发或分发动作先走确认中心，不得直接发送。
whenToUse: 教师批完作业要做讲评、需要统计共性错因、或说「生成讲评稿」「这节课讲作业」时。
---

# 作业讲评（homework-review）

从「翻看了几份」到「讲评稿确认」的一条链路。讲评稿只按共性错因排序、按知识点归并补练建议，
不生成题目、不调模型；所有写操作落本机，外发必须先经确认中心。

## 适用场景

- 作业批改后，需要整理「哪几题、多少人、错在什么原因上」。
- 需要一份可照着讲的讲评稿草稿，并明确标注「全班统计 / 非全班统计」。
- 需要把讲评稿发到班级群或教研组（先确认，后发送）。
- 不适用：单份作业的个性化批改；学生个人成绩分析；备课（用 `courseware-cocreate`）。

## 输入

| 字段 | 必填 | 说明 |
|---|---|---|
| `title` | 是 | 作业标题，如「第三单元练习」 |
| `subject` | 建议 | 学科 |
| `class_id` | 可选 | 关联班级；不确定时用 `edu_list_classes` 查 |
| `sample_total` | 是 | 全班份数 |
| `sample_count` | 是 | 实际翻看的份数 |
| 错因项 | 至少 1 条 | `no` 题号、`knowledge_point` 知识点、`error_type` 错因类型、`count` 份数、`note` 可选 |

口径规则：

- `sample_count` 不能超过 `sample_total`；填了 `sample_count` 就必须填 `sample_total`。
- 只有 `sample_count >= sample_total` 才算「全班统计」，否则是「非全班统计」；两个数字都没填是「未填样本」，不能生成讲评稿。
- 错因份数 `count` 是「有多少份错在同一类原因上」，**不得超过翻看的份数**；只记聚合，不记个体成绩与姓名。

## 步骤

1. **确认作业与样本。** 先问清「全班多少份、实际翻看了多少份」。需要时调用 `edu_list_classes` 拿 `class_id`。

2. **建作业。** 调用 `edu_create_homework`：
   - `title`、`subject`、`class_id`、`sample_total`、`sample_count`。
   返回作业 `id`、`sample_label`（全班统计 / 非全班统计 / 未填样本）与 `scope_limited`。
   记下这个 `id`，后续错因与讲评都挂在它上面。

3. **逐条记共性错因。** 对每个错误类型调用一次 `edu_record_error`：
   - `assignment_id`：第 2 步返回的 id；
   - `no`：题号，如「3」「3(2)」；
   - `knowledge_point`：知识点；
   - `error_type`：推荐用「概念混淆 / 计算失误 / 漏写单位 / 拆分错误 / 审题不清 / 表述不清 / 方法不会 / 作图不规范」；
   - `count`：该错因的份数，不得超过 `sample_count`；
   - `note`：教师补充，可空。
   份数超样本会被以 `count_exceeds_sample` 拒绝——回去核对，**不要改小数字凑数**。

4. **生成讲评草稿。** 调用 `edu_generate_review`，参数 `{ assignment_id }`。
   返回 `review.steps`（按错误份数从多到少排序）、`review.practice`（按知识点归并的 A/B 补练建议）、
   `review.sample_scope` 与 `review.sample_label`。讲评稿是快照：再生成会重置为 `draft`，已确认的稿子要先确认再改。
   引用课标、教材或校内资料时，先用 `edu_search_knowledge` 检索，引用要带 `chunk_id` 与出处；**不编造**原文或数据。

5. **教师核对。** 把讲评稿给教师看，逐项核对：
   - `error_cause_accurate`：错因记录与实际情况是否相符；
   - `practice_fit`：补练的难度与题量是否合适。

6. **确认讲评稿。** 教师确认后调用 `edu_confirm_review`：
   - `assignment_id`、`manual_checks: ["error_cause_accurate", "practice_fit"]`、`note`。
   确认后作业状态变 `done`，相关待办自动关闭。**两项必须由教师本人勾选**，模型不得代勾。

7. **需要外发时。** 把讲评稿发班级群、发教研组或导出分发，先调用 `edu_request_confirmation`（见「确认」）。
   本产品当前没有真实分发通道，确认通过也只代表「可以发」，不要声称已经发送。

## 产出

- 一条作业记录：`assignment_id`、样本口径（`sample_total` / `sample_count` / `sample_label`）。
- 一份共性错因清单：题号、知识点、错因类型、份数。
- 一份讲评稿：`steps`、`practice`、`sample_scope`，状态 `draft` / `confirmed`。
- 需要外发时，一张确认中心的确认单。

## 权限与出云

- 讲评稿只含聚合事实，不含学生姓名与个体成绩；**不要把班级名册、单人得分或可定位到个人的描述发给云端模型**。
- 样本口径必须随讲评稿一起出现；不要把「非全班统计」说成「全班统计」。
- 引用检索结果时注明 `permission` 与出处：`restricted` / `controlled` 或 `outbound_class=controlled` 的资料**不得发给云端模型**，也不得写进讲评稿正文；`private` 个人资料只在本机使用。
- 引用要带 `chunk_id`（中心命中）或 `doc_id` / 标题（个人命中）；**不编造**来源、课标条目或题目答案。

## 确认

- `edu_confirm_review` 属于确认中心动作：两项人工核对必须齐全，缺一项会被以 `checks_incomplete` 拒绝。
- 外发 / 分发 / 导出讲评稿或作业，先调用 `edu_request_confirmation`：
  - `kind`：`homework_assign` 或 `external_send`；
  - `risk`：`high`；
  - `title` / `summary`：写清发什么、发给谁；
  - `rationale`：高风险必填，说明为什么必须外发。
  确认中心逐条通过后才可继续；在此之前不得调用任何发送类动作。

## 失败处理

- **缺令牌 / 401**：提示教师重新登录，不要循环重试。
- **`sample_missing`（未填样本）**：回到第 2 步补齐 `sample_total` 与 `sample_count`，不要用 0 占位蒙混。
- **`items_empty`（还没有错因）**：先按题录 1–2 条共性问题，再生成讲评稿。
- **`count_exceeds_sample` / `count_exceeds_total` / `total_missing`**：核对份数口径，改对再提交；**不得伪造数字**。
- **`review_confirmed`（已确认）**：要改先重新生成草稿（会回到 `draft`），再让教师重新核对确认。
- **`checks_incomplete`**：补齐两项人工核对；不要替教师勾选。
- **引用对不上原文**：删除该引用或换有出处的材料，**不编造**。
- **确认中心未通过**：停止外发，把确认状态告诉教师；不要绕过确认中心。
## 检索与证据角色（v5 知识库）

检索时先按模块传 `module`（lesson/homework/class-edu/meeting），中心只召回该模块允许的归属区。
结果带 `evidence_role`：

- `constraint`（课标/制度）：必须遵守，不能被人个案例覆盖；
- `reference`（校本/个人案例）：可参考，不是规则；
- `adaptation`（班级学情）：只用于差异化，不带无关学生信息。

引用顺序按 constraint → reference → adaptation；`cloud_allowed=false` 的片段（教材正文、班级/学生、受控）不得进入云端 prompt。