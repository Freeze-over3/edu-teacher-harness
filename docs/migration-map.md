# 迁移清单：从旧教师端到本产品

旧项目 `E:\MSfuture\多端教育系统` 的领域逻辑按「保留 / 重写 / 丢弃」三档处理。
判断标准只有两条：领域规则是否值得保真；形态是否与 harness 产品匹配。

> 阶段说明：M1–M3 迁移时产品还是「云端 FastAPI」形态，代码落在 `services/cloud`。
> 2026-11-12 按 [ADR-0013](adr/0013-fused-architecture.md) 改成「DSH 内核 + 校内中心 + 本机服务」，
> 原 `services/cloud` 已重构为 `services/center`（账号/检索/网关/审计/事件），
> 教师业务域迁到 `services/workbench`（见 [ADR-0014](adr/0014-workbench-and-center-implementation.md)）。
> 下表的「去向」已按现状更新。

## 身份与骨架

| 旧模块 | 去向 | 处理 |
|---|---|---|
| `core/config.py`、`core/db.py`、`core/security.py` | `services/{center,workbench}/app/core/` | 重写：去掉三级配置合并；口令 PBKDF2（旧项目用了未声明的 argon2） |
| `harness/auth.py` | `services/center/app/domain/auth/` | 重写：可吊销会话、失败不区分原因；去掉云令牌换绑 |
| `schools` / `teachers` | 同上 + `domain/accounts_routes.py` | 单校部署；停用即撤销全部会话 |
| `audit_log` | `services/center/app/domain/audit.py`（中心）+ `services/workbench/app/domain/audit.py`（本机） | 拆双通道：本机全量、中心只收元数据 |
| 旧 `server/tests` 的业务断言 | `services/center/tests`、`services/workbench/tests` | 保留校验拒绝、撤权、口径类断言 |

## 教学业务（现在在本机服务）

| 旧模块 | 去向 | 处理 |
|---|---|---|
| `lesson_prep/spec.py` | `services/workbench/app/domain/lesson_prep/spec.py` | 保留 8 类块闭集与字段白名单，校验文案仍是给教师看的话 |
| `lesson_prep` 版本与确认 | `lesson_prep/service.py` + `lesson_plans` / `lesson_plan_versions` | 重写：去掉资产抽象，版本只增不改，确认需三项人工核对 |
| 课程包成品文件 | `lesson_prep/files.py` + `lesson_files` | 改为本机登记：文件必须落在工作区内，服务端留副本 |
| `workflow` 状态机 | `services/workbench/app/domain/teaching/workflow.py` | 简化：本机只保留待办与去重/免打扰；DSH 会话才是过程真相 |
| `workflow` 待办 | 同上 + `workflow_todos` | 保留部分唯一索引去重、周末/夜间顺延到工作日 7:30、分桶 |
| `org` 班级与课表 | `teaching/org.py` + `org_*` | 保留：班级名归一化判重、课表冲突回告旧值、`force` 覆盖、空学科清格；未移植 `org_assignments`（单教师） |
| `homework` 样本口径 | `teaching/homework.py` + `homework_*` | 保留：样本份数必填且相互校验；未填样本不冒充全班统计 |
| `homework` 共性错因 | 同上 | 保留：份数不得超过翻看份数，错因条数不超样本 |
| `homework` 讲评稿 | 同上 | 保留排序与补练归并；**不再调模型**，生成的是规则草稿（`origin=rule`），润色留在会话里 |
| `class_edu` 名册/观察/跟进卡 | `teaching/class_edu.py` | 保留身份四字段、三段式卡片与状态机留痕 |

## 知识库（重新设计）

| 旧模块 | 去向 | 处理 |
|---|---|---|
| `knowledge` 许可状态、元数据 | `material.license_status` 保留在块模型里 | — |
| 旧「本地文件 + 学校共享资源」检索 | `services/center/app/domain/knowledge/`（公共/校本）+ `services/workbench/app/domain/knowledge.py`（个人） | 重写为「中心向量 + 本机关键词」，合并检索 + 权限合成（ADR-0013 D3） |
| 旧「双库检索一致性」设想 | — | 放弃：公共库与个人库物理分离，靠权限标签合成，不做跨库同构索引 |

## 明确丢弃

| 旧能力 | 原因 |
|---|---|
| 家校沟通稿、学生画像 | ADR-0006：不做面向家长的自动生成 |
| 会议/录音卡、首页概览 | 交接包 v4.4 的异步任务型 Skill 未纳入本产品；无对应真实需求 |
| 云端资产库与「换设备即恢复」 | ADR-0013：改为单设备 + 显式导出（导出未实现） |
| 云端能力包数据库与守卫上报 | 改为「中心配置 + 本机缓存」；守卫事件并入审计 |
| 离职销毁私有数据 | ADR-0013 D8：只撤权，不销毁本机数据 |

## 有意保留的差异

- 课表与班级不带 `source/ext_id/synced_at/raw`（学校主数据接口未接入，接入时用新迁移补）；
- 待办类型裁到 3 类：`lesson_plan.confirm_pending`、`homework.review_pending`、`school.task_assigned`；
- 课程包确认只认三项人工核对（`objective_match`、`answer_correct`、`activity_feasible`），
  不引入模型自评置信度（ADR-0013 D6）。

## DSH 组合

| 时期 | 行 id | 说明 |
|---|---|---|
| 产品 v1 | `edu-tools`、`edu-bridge`、`edu-cloud`（客户端面板）、`edu-guard`、`skill-office` | 组合层的五行；升级 DSH 后行 id 若变，在这里记新旧对照 |
