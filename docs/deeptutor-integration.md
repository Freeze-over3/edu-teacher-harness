# DeepTutor 接入方案（待确认）

状态：**方案已确认，索引同步已实现**；检索适配等 DeepTutor 部署后接（见文末进度）。

## 已确认的决定

- **部署形态：DeepTutor CLI + 工作区**，不跑它的 Web API。理由：PyPI 发布物不含
  `deeptutor.api`（仓库版才有），部署 web 后端要 clone + 前端构建；CLI 是稳定面
  （`kb search --format json`），同机部署无需网络与认证，运维面最小。
- **文档级同步**：每篇文档导出为 `<corpus>/<document_id>.md`（+ 同名 `.json` 元数据），
  再执行一条"该库重建"命令（`EDU_DEEPTUTOR_REINDEX_CMD`，`{kb}` 占位）。检索结果按
  来源文件名映射回中心文档，权限与授权由中心判定。
- **模型与 embedding 由中心统一**：DeepTutor 的 LLM 走中心模型网关，embedding 指向
  中心 `services/embedding`；DeepTutor 不持有第二套密钥或模型配置。
- **公共库与校本库对教师只读**：教师端只有 `/api/kb/retrieve` 与资料清单；
  入库/修改/删除/重建只对管理员开放（`require_admin`），教师端没有写入口。
- **受控库**：独立 KB 目录与 KB 名（`edu-controlled`），教师默认读不到，管理员按人授权。

## 结论先说

1. **入库与索引同步采用"中心权威目录 + 写时推送 + outbox 重试 + 每个库一个 DeepTutor KB"**。
   不是定时全量同步，也不是让 DeepTutor 扫目录。
2. **不采用 `dsh-deeptutor` 作为中心知识层**。它是装在教师机上的 agent 扩展，
   驱动本机/SSH 上的 DeepTutor CLI，面向"个人学习助手"，没有学校的四库权限、授权与审计。
3. DeepTutor 部署在中心服务器时，由**中心进程通过 HTTP 或 CLI** 调它；
   MCP 只在我们自己写 wrapper 时才出现，收益低于 HTTP，不选。

## 1. 同步方式：中心权威 + 写时推送 + outbox

### 数据流

```
教师/管理员上传
   │
   ▼
中心 kb_documents（权威：标题、正文、语料、权限、授权、审计）
   │  同一事务写入 kb_index_jobs（op=upsert/delete, doc_id, checksum, attempts）
   ▼
后台 worker（单线程，指数退避）
   │  按语料推到对应 DeepTutor KB：
   │    edu-public / edu-school / edu-controlled
   ▼
DeepTutor 返回 external_id（文档/分块 id）
   │  中心记录 kb_documents.external_id + indexed_checksum
   ▼
检索：中心把 query + 允许的语料 + teacher_id 传给 DeepTutor
   → 拿到 chunk + external doc id → 映射回中心文档 → 套权限档/授权 → 审计 → 返回
```

### 为什么这样选

| 备选 | 为什么不选 |
|---|---|
| 定时全量同步（每天一次） | 教师上午上传的资料，下午检索不到；错误只能在第二天暴露 |
| DeepTutor 扫中心导出的目录 | 目录扫描无法表达"删除/改名/权限变化"，也拿不到稳定的映射 id |
| 中心自己建索引、DeepTutor 只做检索 | 两套索引必然漂移；DeepTutor 的检索质量依赖它自己的分块与 embedding |
| 同步阻塞上传请求 | 上传接口被 DeepTutor 的延迟和故障绑住；教师体感差 |

### 关键约定

- **三个 KB 对应三个可检索库**：`edu-public`、`edu-school`、`edu-controlled`。
  受控库单独一个 KB，便于整体收紧与审计；受控库的**授权仍由中心判定**（DeepTutor 不知道 `kb_grants`）。
- **幂等**：中心用 `document_id` 作为 DeepTutor 文档的外部键（或存 external_id 映射）；
  内容 checksum 不变就不重推；重推是覆盖而不是新增。
- **未完成索引的文档不参与检索**：更新时先把 `indexed_checksum` 清空，worker 成功后写回。
  宁可短暂搜不到，也不返回旧正文（旧正文可能已改、已撤权）。
- **重建索引**：管理员点"重建"→ 清空三个 KB 的 jobs → 全量入队；worker 幂等重推。
- **失败可见**：管理控制台显示 pending/failed 计数与最近错误；检索不因 outbox 积压而报错，
  只是新文档暂时搜不到。
- **降级**：DeepTutor 不可用时，`/api/kb/retrieve` 返回 502（与现在的外部 backend 行为一致），
  不回退到内置索引——回退会让"受控库"边界消失。

### 如果 DeepTutor 只支持整库重建（没有单文档 API）

退化成"文件投递 + 触发重建"：中心把每篇文档写成 `<corpus>/<document_id>.md`
（或 DeepTutor 支持的格式）放到它的 raw 目录，再调一次该 KB 的重建命令；
outbox 记录"待投递/待重建"。代价是每次更新触发整库重建，只适合资料量小（几百篇）的学校。
**优先按单文档 API 设计**。

## 2. `dsh-deeptutor` 能不能用？

查过 npm 包 `dsh-deeptutor@0.3.2`（第三方，TecFancy）：

- 它是 **DSH/Claude Code 的 agent 扩展**，把 DeepTutor 的 deep_solve / deep_question /
  学习路径 / **个人知识库检索** / notebook 归档包装成工具；
- 运行前提是**教师机本机有 `deeptutor` CLI**，或者**经免密 SSH 调到服务器上的 CLI**；
- 它没有"学校共享库 + 按人授权 + 审计"的概念；`deeptutor_kb search` 搜的是个人 KB。

所以：

| 用途 | 能否用 dsh-deeptutor |
|---|---|
| 中心的知识检索层（四库 + 受控授权 + 审计） | **不能**：没有权限模型，且必须把 CLI/SSH 凭据放在教师机 |
| 教师会话里的 DeepTutor 学习能力（深度讲解、出题、学习路径） | 可以，但这是**另一个产品决定**：等于把 DeepTutor 的个人能力接进课堂会话，需要单独评估是否向教师开放、以及它和中心知识库的关系 |
| 中心进程调用 DeepTutor | 不建议绕道 MCP：中心是 Python，直接 HTTP/CLI 更简单、可控 |

## 3. 部署形态（随中心服务器）

```
中心服务器
  127.0.0.1:8800   edu-center         账号/知识/网关/审计/事件
  127.0.0.1:8890   embedding 服务
  127.0.0.1:889x   DeepTutor（CLI + 它的服务端/工作区）
```

- 三者都只听 `127.0.0.1`，对外只有反代（TLS）；
- DeepTutor 的知识库存放目录纳入中心备份；
- 升级顺序：先 DeepTutor，再中心（中心的 backend 契约不变）；
- 教师端不感知 DeepTutor：仍然只调中心的 `/api/kb/retrieve`。

## 4. 需要确认的三件事

1. DeepTutor 用哪个版本、哪种部署（CLI + 工作区？有没有可调用的 HTTP 接口？）；
2. 它是否支持"单文档增删改"与"检索返回文档/分块 id + 原文"；如果不支持，就按第 1 节的
   文件投递 + 整库重建方案；
3. 谁来跑 DeepTutor 的模型/embedding 配置（中心统一，还是 DeepTutor 自己一套）。

确认后实现顺序：

1. 中心加 `kb_index_jobs` 迁移 + worker（可在没有 DeepTutor 时先跑通"入队/重试/可见性"）；
2. 写 DeepTutor backend（HTTP 或 CLI），用假服务测契约；
3. 真机联调：入库 → 索引 → 检索 → 授权/撤销 → 审计；
4. 管理控制台加"索引状态/重建"。

## 实现进度（2026-11-12）

- 已实现：`kb_index_jobs` 迁移、写时入队（新增/修改/删除）、worker（导出 + 重建命令 +
  指数退避 + 放弃阈值）、检索过滤（未索引/改过未重推的文档不返回）、管理员
  `GET /api/kb/index-status`、`POST /api/kb/reindex` 兼作全量入队。
- 待接：真实 DeepTutor 的重建命令名与 `kb search` 输出映射；在 DeepTutor 部署到中心后，
  用一台测试库跑通"上传 → 重建 → 检索 → 授权/撤销 → 审计"。
## 教师投稿与审核（已实现）

教师没有直接写知识库的接口；唯一写入口是**投稿**：

```
教师 POST /api/kb/submissions          → kb_submissions（pending，不参与检索）
管理员 GET  /api/kb/submissions?status=pending
管理员 POST /api/kb/submissions/{id}/approve → 以管理员身份入库 + 进索引队列
管理员 POST /api/kb/submissions/{id}/reject  → 必须写原因，内容不入库
教师 GET  /api/kb/submissions/mine      → 看到自己的投稿与审核结果
```

- 待审内容不参与检索：别的教师搜不到，审核人也不能"顺手"把它搜出来；
- 通过时来源自动写「教师投稿：<账号>」，并写审计 `kb.submission_approved`；
- 公共库与校本库都走这条通道，受控库不接受教师投稿。

## 数据量较大时的落位

- 索引与向量归 DeepTutor（它负责分块、embedding、向量库），中心不再存一份向量；
- 中心只保留文档元数据与正文。正文当前在 SQLite；资料量增长到 GB 级时，
  把正文改为对象存储/文件（如 `data/kb/<id>.txt`）＋表里存引用，`kb_submissions` 同理；
- 检索结果分页与 top-k 上限（默认 8，最大 30）保持不变；
- 备份策略：DeepTutor 的知识库目录 + 中心 `center.db` 同一时间点备份。
## 实测到的真实接口（deeptutor 1.7.2 + deeptutor-cli 1.7.2）

在干净 venv 里 `pip install deeptutor==1.7.2 deeptutor-cli==1.7.2` 后实测：

- `deeptutor serve --host --port` **存在**：DeepTutor 提供 API server（HTTP），
  不是只有 CLI；此前"PyPI 包没有 API"的判断需要修正。
- `deeptutor kb` **不存在**：`kb` 是可选模块提供的命令，必须先
  `deeptutor module list` 看模块状态，再按需安装/启用（与 `dsh-deeptutor` 的说明一致）。
- 因此最终接入按以下顺序做：
  1. 中心包部署 DeepTutor 后执行 `deeptutor module list`，确认 `kb` 模块可用；
  2. 用 `deeptutor serve` 起 API，中心用 HTTP backend 调检索（推荐）；
  3. 若该部署只有模块 CLI、没有可用检索 API，再退回 `{kb}` 重建命令 + 文件投递，
     此时把 `EDU_DEEPTUTOR_REINDEX_CMD` 指向模块提供的命令。
- 索引同步代码与配置不随这个选择改变（`EDU_DEEPTUTOR_DIR` / `_REINDEX_CMD`）；
  变的只是 backend 的调用方式。