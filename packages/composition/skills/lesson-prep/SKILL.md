---
name: lesson-prep
description: 按年级、学科、课时、教材、课型与课题完成一次备课：先检索公共库、校本库与个人资料并标注出处，再按课程包规范提交，生成 .docx 教案与 .pptx 课件并登记，最后由教师三项核对后确认。
whenToUse: 教师要求「备课」「写教案」「做课件」「这节课怎么上」，或给出年级、学科、课题并希望产出教案与课件文件时。
---

# 备课（lesson-prep）

一次备课的完整链路：查资料 → 取规范 → 提交课程包 → 写两份成品 → 登记 → 交付 → 教师核对确认。
技能只规定步骤；真正的读写由 `edu_*` 工具完成，Office 文件由 `office-docx` / `office-pptx` 技能生成。

## 适用场景

- 日常课、公开课的单课时备课；也适用于单元中的某一课时。
- 教师需要一份可直接打印的 `.docx` 教案，以及一份可直接放映的 `.pptx` 课件。
- 需要在教案中引用教材、课标、校内教研资料，并说清引用出处。
- 不适用：只改一两句文案（直接编辑文件即可）；作业讲评（用 `homework-review`）；班级育人（用 `class-education`）；会议记录（用 `meeting-notes`）。

## 输入

先收集齐下面这些信息。缺失的项要追问，不要替教师猜。

| 字段 | 必填 | 说明 |
|---|---|---|
| `grade` | 是 | 年级，如「八年级」 |
| `subject` | 是 | 学科，如「数学」 |
| `lesson_title` | 是 | 课题，写进课程包 `meta.lesson_title` |
| `duration_total` | 是 | 课时总时长（分钟），如 40 / 45 |
| `lesson_type` | 是 | 日常课 / 公开课；公开课要加时长标注与过渡设计 |
| `textbook_version` | 建议 | 教材版本，如「人教版 2024 版」 |
| `unit` / `lesson_no` | 建议 | 单元与第几课时 |
| `prior_knowledge` / `accessibility` | 可选 | 学情起点、无障碍或分层安排 |
| `class_id` | 可选 | 关联班级；不确定时用 `edu_list_classes` 查 |

学情只接受聚合事实（如「全班 42 人，约三分之一在通分上卡住」）。**不编造学生个人信息**，也不要索取姓名、成绩单或家庭情况。

## 步骤

教案中的学情分析必须加载 `k12-student-analysis` 技能（教案模块模式，知识点导向，与六维量化报告解绑）；需要正式教案/教学设计时，同时加载 `k12-lesson-plan-generator` 技能：按其 references/lesson-plan-template.md 的结构、课型变体与“教学评一致性 + 证据”核对表写内容；本技能负责课程包规范、检索、保存、成品登记与确认，两者不要各写一套。

1. **确认输入。** 把上表整理成一段「备课参数」复述给教师；缺必填项就先问，不要开始生成。

2. **检索资料。** 调用 `edu_search_knowledge`：
   - `query`：用课题 + 关键知识点，例如「八年级数学 分式方程 增根」；
   - `limit`：8（1–20）。
   返回 `items[]`（公共库、校本库、个人库合并）、`center`（中心是否可用）、`composed_permission` 与 `outbound_class`。
   逐条记下 `chunk_id`、`document_id`、`title`、`permission`。个人库命中可能没有 `chunk_id`，用 `doc_id` / `title` 作为出处。
   `center.ok=false` 时明确告诉教师「公共库与校本库暂不可用，本次只用个人资料」，**不得假装检索过公共库**。

3. **取课程包规范。** 调用 `edu_lesson_plan_spec`（无参数），只使用返回的 8 种块类型与白名单字段：
   `objective`、`activity`、`example`、`practice`、`material`、`check`、`fallback`、`note`。
   最小集：至少 1 个 `objective`、1 个 `activity`、1 个 `check`；建议再补 `example`、`practice`、`fallback`。
   所有 `activity.duration_min` 之和要接近 `duration_total`（允许 ±10%）。

4. **组织课程包文档。** 结构为 `{ meta, blocks }`：
   ```json
   {
     "meta": {
       "grade": "八年级",
       "subject": "数学",
       "lesson_title": "分式方程的解法",
       "duration_total": 45,
       "unit": "第三单元",
       "lesson_no": "第 2 课时",
       "textbook_version": "人教版 2024 版"
     },
     "blocks": [
       { "type": "objective", "text": "..." },
       { "type": "activity", "name": "...", "duration_min": 10, "teacher_prompt": "...", "student_task": "..." },
       { "type": "check", "method": "...", "criteria": "..." }
     ]
   }
   ```

5. **提交课程包。** 调用 `edu_save_lesson_plan`，参数 `{ document, title }`。
   返回课程包的 `id`、`version`、`status` 与校验结果。`error` 级问题必须清零；`warn` 级问题要逐条告诉教师（例如素材未标版权、活动时长合计不一致）。
   需要修订时重新调用 `edu_save_lesson_plan`，会生成新版本；已确认的版本不能原地改。

6. **生成两份成品。** 依次使用 `office-docx`、`office-pptx` 与 `shanghai-primary-courseware` 技能：
   - 教案写成 `.docx`，含教学目标、重难点、活动与时长、例题与答案、练习、板书/小结、离线方案；
   - 课件必须加载 `shanghai-primary-courseware`：先按学生最后要完成的任务设计内容稿，再按课堂呈现、连续页、投影版面与教师备注规范导出 `.pptx`；一页一个教学环节，页数与课时匹配，不堆砌文字。
   文件必须写进教师工作区（相对 `EDU_WORKSPACE_ROOT` 的路径），Python 解释器用环境变量 `EDU_PYTHON`。
   成品路径固定为 `$EDU_DOCUMENTS_DIR/lesson/<YYYY-MM-DD>/<文件名>`，日期用生成当天；先读取环境变量 `EDU_DOCUMENTS_DIR` 取得真实目录，未设置时退回工作区 `lesson/<YYYY-MM-DD>/`。不要写到源码目录、工作区根目录或 `output/`。
   建议文件名：`<年级><学科>-<课题>-教案.docx` 与 `<年级><学科>-<课题>-课件.pptx`。

7. **登记成品。** 对两份文件分别调用 `edu_attach_lesson_file`：
   - `plan_id`：第 5 步返回的课程包 id；
   - `path`：相对教师工作区的路径（也接受工作区内的绝对路径）。
   只接受 `.docx` / `.pptx`，单份不超过 20 MB；文件留在本机，不上传云端。

8. **交付。** 调用 `present` 把两份文件交给教师查看。先自己打开核对页数与答案，再交付。

9. **三项核对后确认。** 把核对清单交给教师本人逐项勾选，再由教师确认：
   - `objective_match`：教学目标与课标、学情是否匹配；
   - `answer_correct`：例题与练习的答案是否正确；
   - `activity_feasible`：活动设计与时长是否可执行。
   教师确认后调用 `edu_confirm_lesson_plan`，`manual_checks` 传这三项，`note` 可记核对说明。
   **模型不得代勾**；系统回检发现缺 `.docx` 或 `.pptx` 时会以 `readiness_blocked` 拦住确认。

10. **需要外发时。** 把教案/课件发到班级群、教研组或上传公共库，先调用 `edu_request_confirmation`（见「确认」），不要直接发送。

## 产出

- 一份课程包：`plan_id`、`version`、`status`（draft / confirmed）。
- 两份成品：`.docx` 教案、`.pptx` 课件（均已登记到课程包）。
- 一份引用清单：每条含 `chunk_id`（或 `doc_id`/`title`）、来源标题、`permission`；没有出处的材料不进入教案。
- 一份给教师的核对清单（三项）与确认结果。

## 权限与出云

`edu_search_knowledge` 每条命中都带 `permission`，响应里还有合成后的 `composed_permission` 与 `outbound_class`：

| 取值 | 含义 | 能否进入云端模型请求 |
|---|---|---|
| `public` | 通用库 | 可以，引用要带 `chunk_id` / 出处 |
| `school` | 校本库 | 可以，引用要带 `chunk_id` / 出处 |
| `private` | 教师个人库（仅本机） | 仅在本机使用；不要把原文发到云端 |
| `restricted` | 受限资料 | 不可以 |
| `controlled` | 受控库 | 不可以 |

- `composed_permission` 取命中里最严格的一档；只要命中过 `restricted` / `controlled`，整段回答按受控处理。
- `outbound_class=controlled` 时，**不得把检索原文、片段或可还原的摘要发给云端模型**，也不得写进最终教案；只能提示教师「有受控资料，需在本地查看或向管理员申请授权」。
- 引用一律带出处：中心命中带 `chunk_id`，个人命中带 `doc_id` / 标题。**不编造来源**，检索不到就写「未检索到」，不要虚构教材页码、课标条目或文献。
- 教案里不出现学生姓名、学号等个人信息；学情只写聚合事实。

## 确认

- `edu_confirm_lesson_plan` 必须由教师本人在三项核对后触发，属于确认中心动作；确认只对当前版本生效。
- 分发、外发、归档（发班级群、发教研组、上传公共库等）先调用 `edu_request_confirmation`：
  - `kind`：`external_send` 或 `archive`；
  - `risk`：`high`；
  - `title` / `summary`：写清发什么、发给谁；
  - `rationale`：高风险必填，说明为什么必须发。
  确认中心逐条通过后才可继续；本产品当前没有自动外发通道，不要声称「已发送」。
- `present` 只是把文件交给当前教师查看，不算外发。

## 失败处理

- **缺令牌 / 401 / 403**：提示教师重新登录（启动器负责登录），不要循环重试；不要把令牌写进文件或消息。
- **中心不可用（`center.ok=false`）**：降级为个人资料检索，并在回答里注明「公共库暂不可用」；不得把降级说成完整检索。
- **`edu_lesson_plan_spec` 失败**：停止生成，不要凭记忆写块类型与字段。
- **`edu_save_lesson_plan` 校验失败**：按返回的 `issues` 修文档后重试，不要绕过校验。常见错误码：`meta_missing`、`duration_missing`、`blocks_empty`、`minimum_missing`、`material_license_invalid`。
- **`edu_attach_lesson_file` 失败**：常见原因是文件不在工作区、扩展名不是 `.docx`/`.pptx`、超过 20 MB；改路径或重新生成正确格式，不要伪造登记。
- **确认被 `readiness_blocked` 拦住**：按提示补齐缺失的 `.docx` 或 `.pptx`，再让教师核对确认。
- **引用对不上原文**：删除该引用或换成有出处的材料，**不编造**页码、作者或出处。
- **成品打不开或答案有误**：重新生成并覆盖原文件，再重新登记；不要只改文件名冒充新版本。
## 检索与证据角色（v5 知识库）

检索时先按模块传 `module`（lesson/homework/class-edu/meeting），中心只召回该模块允许的归属区。
结果带 `evidence_role`：

- `constraint`（课标/制度）：必须遵守，不能被人个案例覆盖；
- `reference`（校本/个人案例）：可参考，不是规则；
- `adaptation`（班级学情）：只用于差异化，不带无关学生信息。

引用顺序按 constraint → reference → adaptation；`cloud_allowed=false` 的片段（教材正文、班级/学生、受控）不得进入云端 prompt。