# 交接文档（HANDOFF）

> 本文件是给「高级性能优化专家 + 前端/全栈工程师」接手前的交接说明，一句话讲清
> 这个包是什么、本轮改了什么、怎么跑、以及下一步该重点优化什么。

## 1. 这是什么

教师工作台（edu-harness）产品代码，教师电脑上跑本机数据服务与工作区，学校服务器（NAS）
上跑校内中心，DeepSeek Harness（DSH）作为唯一执行循环。教师不接触模型密钥，
公共资料出校、私有资料不出门。

核心组件：

| 组件 | 目录 | 说明 |
|---|---|---|
| 校内中心 | `services/center` | FastAPI + SQLite，账号/令牌、知识库检索、模型网关、审计、事件 |
| 本机服务 | `services/workbench` | FastAPI + SQLite，课程包、作业、班级、学生、确认中心、本机审计 |
| Embedding | `services/embedding` | 哈希 / 句向量 |
| 组合层 | `packages/composition` | DSH bundle 补丁、启动器、桥接、原生工具、守卫、技能 |
| 教师端界面 | `packages/client-education` | 9 个教学页面 + 侧栏 |
| 桌面壳 | `apps/desktop` | Tauri 占位，尚未开始 |
| 交付脚本 | `teacher/`、`center/` | 教师包 / 中心包构建与部署 |

## 2. 本轮（上线前深度审查）已修复的问题

按审查维度（逻辑正确性 / 业务语义 / 边界异常 / 并发安全 / 事务一致性 / 幂等性）逐条修复，
关键改动如下：

### 幂等性
- `services/workbench/app/domain/teaching/homework_set.py`
  - `save_set` 支持 `idempotency_key`，用确定性 `uuid.uuid5` 生成主键，`ON CONFLICT(id) DO NOTHING`，重放返回已有记录。
  - `confirm_set` 采用乐观锁（`UPDATE ... WHERE status != 'confirmed'` + rowcount 校验），防止并发重复确认。
- `services/workbench/app/domain/teaching/class_edu.py`
  - `create_student` / `add_note` / `create_card` 同样支持 `idempotency_key` + UUIDv5 + `ON CONFLICT`。
- `services/workbench/app/domain/teaching/routes.py`
  - `StudentIn` / `NoteIn` / `CardIn` 新增 `idempotency_key` 字段并透传。

### 并发安全与事务一致性
- `services/workbench/app/domain/teaching/homework_grading.py`
  - `grade_set` 重构为三阶段：客观题本地规则评分 → 主观题走 LLM 调用（`ThreadPoolExecutor`，`max_workers≤4`）→ 顺序排序后写库，避免并发写 SQLite 的锁竞争与结果乱序。

### 限流与持久化
- `services/center/app/migrations/0020_llm_rate_limit.sql`（新增）
  - 新增 `llm_rate_hits (teacher_id TEXT, ts REAL)` 持久化表 + `(teacher_id, ts)` 索引。
- `services/center/app/domain/llm_gateway.py`
  - 将内存滑动窗口限流替换为基于 SQLite 的 `_rate_allow`（DELETE 过期 → COUNT → INSERT，RLock 下原子执行），重启后不丢计数。

### 授权语义（受控知识库）
- `services/center/app/domain/knowledge/access_requests.py`
  - `zone=controlled` 的文档必须管理员审批（否则 `403` + `admin_approval_required`），`zone=class` / `textbook` 仍可自助审批。
  - 授权对象修正为请求人本人（`requester_id`），而非审批人。
  - 用 `zone or corpus` 区分 class 与 controlled（corpus 里两者都存成 "controlled"）。
- `services/center/tests/test_access_requests.py`
  - 同步更新：受控自助审批 → 403、管理员审批 → 200，新增 class 区域自助审批用例。

> 完整改动清单可通过 `edu-harness-merged.zip`（修复合并版）与原 `edu-harness.zip` 对比得出。

## 3. 怎么跑

详见仓库根 `README.md` 的「快速开始」。三句话版：

```powershell
# 1) 校内中心
cd services\center
python -m venv .venv && .\.venv\Scripts\pip install -e ".[dev]"
$env:EDU_DATA_DIR = "E:\edu-center-data"; $env:EDU_SCHOOL_NAME = "示例中学"
$env:EDU_ADMIN_PASSWORD = "<至少12位>"
.\.venv\Scripts\python -m uvicorn app.asgi:app --port 8800

# 2) 本机服务
cd services\workbench
$env:EDU_CENTER_URL = "http://127.0.0.1:8800"; $env:EDU_WORKSPACE_ROOT = "E:\teacher-workspace"
..\center\.venv\Scripts\python -m uvicorn app.asgi:app --port 8811

# 3) 教师端 harness
cd packages\composition
npm install
node launch.mjs
```

打包 / 部署入口见 `PACKAGING.md`：
- 教师包：`teacher/packaging/build-teacher.ps1` → `dist/teacher/`
- 中心包：`center/packaging/build-center.sh` → `dist/center-<version>.tar.gz`
- 中心容器化：`infra/docker/compose.yaml` + `services/center/Dockerfile`

## 4. 下一步优化方向（给接手工程师）

### A. 性能优化
1. **SQLite 读写与并发**：当前中心/本机都是单连接 + RLock 串行写，读多写少场景可评估
   `WAL` 模式 + 读写分离（读走多连接、写走单连接），降低锁竞争。
2. **主观题评分并发**：`homework_grading` 的 `ThreadPoolExecutor(max_workers≤4)` 是保守值，
   可结合中心 LLM 网关限流阈值压测调优；注意回调写库仍保持顺序。
3. **限流表膨胀**：`llm_rate_hits` 随请求增长，需评估定时清理 / 真空（VACUUM）策略。
4. **Embedding**：`services/embedding` 目前哈希/句向量，检索召回与延迟可进一步优化。
5. **前端资源**：`packages/client-education` 9 个页面的首屏与 bundle 体积、DSH 运行时冷启动。

### B. 前端 / 全栈
1. **桌面壳未实现**：`apps/desktop`（Tauri）目前是占位，窗口/托盘/单实例/自动更新待开发。
2. **9 个教学页面**：交互、状态管理、与 `services/workbench` API 的联调完善。
3. **组合层**：`packages/composition` 的 bundle 补丁 / 桥接 / 守卫需随 DSH 版本持续对齐
   （版本一致性约束见 `PACKAGING.md`，禁止只升 DSH 不升产品版本）。

### C. 上线部署
1. **中心**：`center/deploy` 的 systemd 单元、备份/升级脚本、`.env` 样例按现场 NAS 落地。
2. **教师**：`teacher/packaging/build-teacher.ps1` 产物的静默安装与自动更新链路。
3. **容器化**：`infra/docker` 补齐健康检查、日志、数据卷持久化与密钥注入。
4. **密钥治理**：模型密钥只存在于中心，上线前确认密钥不出校、审计链路可用。

## 5. 注意事项

- 本精简包**不含** `node_modules` / `.venv` / `dist` / `data` / `__pycache__` 等可再生重物，
  首次运行需按 README 安装依赖。
- `services/vision` 在原始产物中只有编译后的 `.pyc`，无源码，已从精简包排除，无源码可恢复。
- 数据落位 / 审批单点 / 失败降级见 `docs/architecture.md` 与 `docs/adr/`。
