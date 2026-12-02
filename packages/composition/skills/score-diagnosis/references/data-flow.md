# 成绩诊断模块数据流（L4 → L3 → L2 → L1）

四层集成架构，各层职责单一、可独立验证。

## L4 数据层

迁移文件：`services/workbench/app/migrations/0027_exam_diagnosis.sql`

| 表 | 用途 |
|---|---|
| exam_papers | 试卷头（名称/学科/考试日期/满分/年级人数） |
| exam_paper_questions | 逐题满分 + 知识点标签 |
| exam_scores | 学生总分 + 班级/年级排名 |
| exam_question_scores | 学生逐题得分 |

- 导入端点：`POST /api/analysis/exam-papers`（一次导入试卷头 + 题目 + 学生总分排名 + 逐题得分）。
- 作业模块（模块二）复用 `homework_sets` / `homework_submissions` / `homework_student_errors`，不新增表。

## L3 统计层

`services/workbench/app/domain/teaching/score_statistics.py`（纯确定性算术，不调模型）

| 函数 | 输入 | 输出 |
|---|---|---|
| class_exam_stats | paper_id | 班级考试统计（总览/分布/知识点/分层/需重点关注/质量/排名/趋势） |
| student_exam_stats | paper_id, student_id | 个体考试统计（定位/知识点强弱/失分/趋势） |
| class_homework_stats | class_id, subject | 班级作业统计（提交/正确率/知识点/等级/订正降级） |
| student_homework_stats | class_id, student_id, subject | 个体作业统计 |

## L2 技能层

`packages/composition/skills/score-diagnosis/`：通用角色约束 + 4 个 Prompt（A 班级考试 / B 个体考试 / C 班级作业 / D 个体作业）。

技能层**只成文不算数**：所有数字来自 L3 统计量。

## L1 页面/工具层

| 工具（tools/index.js） | 后端端点（routes.py） | 统计函数 |
|---|---|---|
| edu_list_exam_papers | GET /api/analysis/exam-papers | — |
| edu_exam_class_stats | GET /api/analysis/exam-papers/{paper_id}/stats | class_exam_stats |
| edu_exam_student_stats | GET /api/analysis/exam-papers/{paper_id}/students/{student_id}/stats | student_exam_stats |
| edu_homework_class_stats | GET /api/analysis/homework-stats | class_homework_stats |
| edu_homework_student_stats | GET /api/analysis/homework-stats/students/{student_id} | student_homework_stats |

- 页面：`client.js` 第 6 页签「成绩诊断」（选择班级/试卷 → 看统计 → 触发会话生成报告）。
- 桥接白名单：`bridge/index.js` 需放行上述 GET 端点。

## 数据边界（红线）

1. 排名仅教师端诊断显示，不进家长/学生/评优通道。
2. 学生姓名在统计层不输出（只出 student_id），由技能层用学号/「学生A」脱敏。
3. 缺数据标 null，技能层写「未采集」，不编造。
4. 分层/需重点关注只用「优/良/中/待提升」「需重点关注（距及格/优秀线 ±3 分）」中性措辞（口径见 `_shared/caliber-spec.md`）。
