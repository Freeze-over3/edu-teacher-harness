# 教师工作台 2.0 对接文档

> 适用源码：`E:\MSfuture\edu-harness-src\edu-harness`
> 来源：同事提供的 `edu-harness-src.zip`
> 文档日期：2026-12-02

## 1. 项目定位

教师工作台是“DSH 执行循环 + 教师本机服务 + 校内中心”的三层产品：

```text
教师电脑
  DSH / Web 界面（3080）
  本机 workbench（127.0.0.1:8811）
  本机 SQLite 与工作区

学校服务器 / NAS
  校内中心（127.0.0.1:8800，对外经反向代理）
  账号、知识库、模型网关、审计、事件
```

教师端只访问本机服务，不直接持有模型密钥；学生明细和教师工作数据默认留在本机。

## 2. 仓库与边界

当前 2.0 使用独立仓库：

```text
E:\MSfuture\edu-harness-src\edu-harness
```

已初始化 Git，基线提交：

```text
教师工作台 2.0 源码基线
```

注意：

- 这是源码仓库，不包含 `node_modules`、`.venv`、`dist`、正式 `data`
- 原 `E:\MSfuture\edu-harness` 是另一份仓库/演示产物，不要混用
- 源码包内中文文档文件名存在 ZIP 编码乱码，不影响 Python/JS 代码构建

## 3. 目录职责

| 目录 | 职责 |
|---|---|
| `packages/client-education` | 教师端全部页面、侧栏、React UI |
| `packages/composition` | DSH 启动器、bundle、桥接、原生教育工具、Skills |
| `services/workbench` | 本机 FastAPI + SQLite：备课、作业、班级、学情、成绩、会议、待办 |
| `services/center` | 校内中心 FastAPI + SQLite：账号、知识库、模型网关、审计、事件 |
| `services/embedding` | 中心侧 embedding 服务 |
| `center/deploy` | 中心 systemd 安装/升级/备份脚本 |
| `teacher/packaging` | 教师包构建脚本 |
| `scripts` | 契约、Skills、桥接、页面检查脚本 |
| `docs` | 架构、运维、ADR、评审记录 |

## 4. 构建与启动

### 4.1 前置条件

- Node.js >= 24.9
- Python >= 3.11
- Windows 10/11 64 位（教师端）
- 校内中心可访问

### 4.2 构建教师包

```powershell
cd E:\MSfuture\edu-harness-src\edu-harness
powershell -NoProfile -ExecutionPolicy Bypass `
  -File teacher\packaging\build-teacher.ps1 `
  -CenterUrl "http://47.103.32.230:8800"
```

产物：

```text
dist/teacher
```

当前构建结果：

```text
约 745.9 MB
70,432 个文件
```

### 4.3 启动

```text
dist\teacher\start.cmd
```

当前 2.0 源码没有可用的桌面壳：

```text
apps/desktop/src-tauri/target/release/edu-harness-shell.exe
```

构建脚本会提示跳过壳，`start.cmd` 退回浏览器模式。需要桌面窗口时，要补桌面壳构建或接入现有 `edu-shell.exe`。

### 4.4 端口

| 端口 | 用途 |
|---|---|
| `8811` | 本机 workbench |
| `8812` | 登录页 |
| `3080` | DSH Web |
| `8800` | 校内中心 |
| `8847` | 学生作业/量表本地门户 |
| `8890` | 中心 embedding 服务 |

## 5. 本轮重点模块

### 5.1 成绩统计 / 成绩诊断

确定性统计层：

```text
services/workbench/app/domain/teaching/score_statistics.py
```

职责：

- 试卷头、题目、知识点、学生总分、逐题得分
- 平均分、中位数、最高/最低分
- 及格率、优秀率、低分率
- 分数段分布
- 难度、区分度、Cronbach α
- 班级/年级排名分布
- 知识点掌握度
- 学生失分题与知识点强弱
- 供学情分析 D1/D3 复用的知识点掌握度、年级排名百分位

统计层只做确定性算术，不调用模型；报告措辞由 `score-diagnosis` Skill 生成。

主要接口：

```text
POST /api/analysis/exam-papers
GET  /api/analysis/exam-papers?class_id=<id>
GET  /api/analysis/exam-papers/{paper_id}/stats
GET  /api/analysis/exam-papers/{paper_id}/students/{student_id}/stats
```

相关迁移：

```text
services/workbench/app/migrations/0027_exam_diagnosis.sql
```

前端入口：

```text
成绩诊断
```

### 5.2 学情分析

核心：

```text
services/workbench/app/domain/teaching/six_dimension.py
```

主要变化：

- D1 知识掌握复用考试知识点掌握度
- D3 学业表现与趋势复用年级排名百分位
- D5 有完整标准化量表（各构念 α≥0.7）时计算量表分，仅作教师参考
- 无量表时 D5 不出分，只输出可观察行为事实，不把行为事实折算成量表分
- D6 改为风险等级，不再输出 0–100 分
- 缺数据标 `None` 或“不计算”，不填默认分
- 背景变量不参与打分

相关接口：

```text
GET /api/analysis/classes/{class_id}/six-dimension
GET /api/analysis/students/{student_id}/six-dimension
```

### 5.3 学生自陈量表

题目库与计分：

```text
services/workbench/app/domain/teaching/survey_defs.py
```

支持：

- 4 个构念：自我效能、适应性归因、成长型思维、学业焦虑
- 小学低段图形 5 档、高段文字 5 档
- 反向题计分
- Cronbach α
- 教师发起轮次，生成学生端链接

接口：

```text
POST /api/analysis/survey-rounds
GET  /api/analysis/survey-rounds?class_id=<id>
GET  /survey/{token}
POST /survey/{token}
```

迁移：

```text
services/workbench/app/migrations/0028_student_survey.sql
```

## 6. 页面与桥接

教师端页面通过：

```text
packages/composition/bridge/index.js
```

转发到本机：

```text
/edu/api/*  ->  127.0.0.1:8811/api/*
```

页面不能直接访问本机服务，必须走桥接白名单。

当前已知问题：

```text
scripts/check-contract.mjs 失败
桥接白名单缺少：
PUT    /api/lesson-plans/.../notes
DELETE /api/lesson-plans/...
```

需要在 `packages/composition/bridge/index.js` 补齐，否则对应课程包文件操作会被拦截。

## 7. 数据与迁移

本机数据：

```text
dist/teacher/data/local/edu.db
dist/teacher/data/workspaces/teacher01
```

本轮新增迁移：

```text
0027_exam_diagnosis.sql
0028_student_survey.sql
```

升级已有数据时：

1. 备份 `edu.db`
2. 启动 workbench，自动执行迁移
3. 检查 `schema_migrations`
4. 验证成绩诊断和量表页面

## 8. Skills

### 8.1 产品 Skills（9 个）

```text
class-education
homework-review
k12-lesson-plan-generator
k12-student-analysis
lesson-prep
meeting-notes
parent-communication
score-diagnosis
shanghai-primary-courseware
```

加载方式：

```text
skill-filesystem
providerName: edu-skills
customSkillDirs: $EDU_SKILLS_DIR
```

### 8.2 内置 Office Skills（7 个）

```text
office
office-docx
office-pptx
office-xlsx
office-render
office-export-pdf
office-recalculate
```

### 8.3 已知 Skill 问题

```text
node scripts/check-skills.mjs

✗ k12-student-analysis：frontmatter 缺少 whenToUse
```

`_shared/caliber-spec.md` 是口径参考文件，不是独立 Skill。

## 9. 合规相关状态

### 9.1 已实现

- 班级育人只存班级、姓名、学号、座位号
- 标签/排名类文本服务端拒绝
- 成绩排名标注教师端诊断专用
- 家长沟通 Skill 要求不出现分数、等级、排名
- 六维报告带合规红线
- 学生自陈与教师观察分离
- 缺数据不编造、不填默认分
- 未成年人数据默认本机保存，中心不存学生明细

### 9.2 尚未闭环

当前 `six_dimension.py`：

```python
{"key": "consent", "label": "监护人授权", "ok": False}
```

意味着：

- “监护人授权”闸门永远不通过
- 没有授权记录表
- 没有授权/撤回流程
- 学生量表页面直接填姓名、学号并作答，没有监护人同意步骤
- 没有授权审计和对应测试

结论：

> 已有数据最小化和内部红线，但不能据此宣称已经满足教育部及个人信息保护法规的完整系统要求。正式验收前必须补齐监护人授权闭环。

## 10. 验证结果

### 10.1 构建

```text
成功，dist/teacher 约 745.9 MB / 70,432 文件
```

### 10.2 测试

```text
workbench：159 项通过
center 授权测试：4 项通过
```

测试环境备注：

- 本次使用 `fastapi==0.115.6`、`starlette==0.41.3`；最新版 FastAPI 已无 `fastapi.testclient`
- 运行完整 workbench 测试需要 `zxing-cpp`、`opencv-python-headless`
- 测试学生门户时需设置不冲突的 `EDU_HOMEWORK_LOCAL_PORT`
- `services/center` 运行测试需要额外安装 `cryptography`，但当前 `pyproject.toml` 未声明该依赖

### 10.3 检查

```text
check-client-bundle.mjs：通过
check-contract.mjs：失败（桥接白名单缺 2 个课程包接口）
check-skills.mjs：失败（k12-student-analysis 缺 whenToUse）
```

## 11. 已知问题清单

| 优先级 | 问题 | 影响 |
|---|---|---|
| P1 | 监护人授权未实现 | 合规验收不通过 |
| P1 | 桥接白名单缺课程包文件接口 | 备课页部分操作用不了 |
| P1 | 无桌面壳 | 目前只能浏览器启动 |
| P2 | `check-skills` 缺 whenToUse | 技能可能未完整暴露 |
| P2 | 中心检索发送 `corpora: null` | 中心返回 422，校内资料搜索失败 |
| P2 | `cryptography` 未列入 center 依赖 | 新环境启动/测试可能失败 |
| P3 | 源码包中文文档文件名乱码 | 影响文档可读性，不影响代码 |

### 中心检索 422 说明

2.0 仍然发送：

```json
{"corpora": null}
```

中心当前要求 `corpora` 是列表。现场临时兼容方式是：`corpora` 为空时不传该字段，或传 `[]`。

## 12. 中心部署路径

标准部署默认：

```text
程序与 venv：/opt/edu-center
数据目录：  /var/lib/edu-center
环境变量：  /opt/edu-center/.env
服务工作目录：/opt/edu-center/services/center
```

systemd：

```text
/etc/systemd/system/edu-center.service
/etc/systemd/system/edu-embedding.service
```

旧版运维文档的路径：

```text
/opt/edu-harness/services/center
/srv/edu-center
```

容器部署：

```text
程序：/app
数据：/data
```

中心默认端口：

```text
8800
```

## 13. 接手后建议顺序

1. 修复桥接白名单缺的两个课程包接口
2. 补 `k12-student-analysis` 的 `whenToUse`
3. 修正中心检索 `corpora` 兼容，恢复资料中心搜索
4. 补监护人授权与撤回授权闭环，并把 consent gate 从硬编码改为真实状态
5. 把 `cryptography` 写入 center 依赖，锁定测试用 FastAPI/Starlette 版本
6. 补桌面壳或接入现有 `edu-shell.exe`
7. 修复源码中文文档文件名编码
8. 重新跑 `check-client-bundle`、`check-contract`、`check-skills`、workbench 全量测试

## 14. 快速验证命令

```powershell
# 构建
powershell -NoProfile -ExecutionPolicy Bypass `
  -File teacher\packaging\build-teacher.ps1 `
  -CenterUrl "http://47.103.32.230:8800"

# 页面/桥接/Skill 检查
node scripts\check-client-bundle.mjs
node scripts\check-contract.mjs
node scripts\check-skills.mjs

# workbench 测试
cd services\workbench
$env:EDU_HOMEWORK_LOCAL_PORT = "18847"
..\..\dist\teacher\data\python\Scripts\python.exe -m pytest tests -q
```

## 15. 当前预览

已构建并运行过 2.0 界面，当前本机可用的预览入口：

```text
http://127.0.0.1:3080/
http://127.0.0.1:8811/api/health
```

界面截图：

```text
E:\MSfuture\edu-harness-src\edu-harness\tmp\2.0-main.png
E:\MSfuture\edu-harness-src\edu-harness\tmp\2.0-diag.png
E:\MSfuture\edu-harness-src\edu-harness\tmp\2.0-homework.png
```

---

如后续修改了核心接口、迁移、Skill 或合规逻辑，请同步更新本文档。
