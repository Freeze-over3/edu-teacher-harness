# ADR-0017 知识库处理交给 DeepTutor（保留归属区与权限分级）

- 状态：提议（P0 待验证）
- 关联：ADR-0015（四库与投稿）、ADR-0016（归属区 × 访问级别）、DeepTutor 1.7.x
- 目标：文件解析、分块、向量、多模态资产由 DeepTutor 负责；身份、归属区、访问级别、授权、审核、审计、模型网关仍由中心负责。

## 1. 不变的边界

1. **权限只认中心**：DeepTutor 不做鉴权，检索结果必须回中心按 `doc_id` 再过滤；
2. **四类归属区不变**：`public / school / class / controlled`，一区一个 DeepTutor 知识库；
3. **访问级别不变**：`public / school / private / controlled / restricted`；教师个人库仍在本机；
4. **许可与出云不变**：`textbook`、`class`、`controlled` 一律 `cloud_allowed=false`；
5. **入库先审核**：原始上传进 staging，管理员/审核人转正后才送入 DeepTutor；
6. **密钥只在中心**：DeepTutor 的 LLM 指中心网关，embedding 指 `services/embedding`。

## 2. 组件与职责

| 组件 | 负责 | 不负责 |
|---|---|---|
| 教师工作台 | 选文件、读本机个人库、展示结果 | 解析、切块、向量 |
| 中心 API | 账号、归属区/级别、投稿审核、grant、审计、出云过滤 | 文件解析、向量计算 |
| 文档存储（新增） | 保存原文件（按许可分区）、计算哈希、版本 | 检索 |
| DeepTutor | 解析 PDF/DOCX/PPTX/图片、切块、embedding、多模态资产、召回 | 鉴权、审核、跨库权限 |
| embedding 服务 | 统一向量模型 | 存储 |

## 3. 分区与元数据契约

每个归属区一个 DeepTutor KB：`edu-public`、`edu-school`、`edu-class`、`edu-controlled`。

入库时随文档写入 metadata（DeepTutor 侧 tag/attribute）：

```
doc_id        中心 kb_documents.id（唯一关联键）
zone          public|school|class|controlled
access_level  public|school|private|controlled|restricted
license       open|school|textbook
status        active（只有转正后才入库）
subject/grade/scene/content_type
owner_teacher_id / version
```

检索返回：

```
chunk_id, doc_id, text, score, page?, bbox?, modalities[]（text/image/table/formula）, asset_ids[]
```

中心立即做第二次过滤：`doc_id ∈ 当前教师可见集合`、`status=active`、未过期、`access_level` 允许；`purpose=generation` 时再剔除 `cloud_allowed=false`。

## 4. 入库流程

```
教师/管理员选文件
  → 中心上传接口存原件（按 zone 分目录，记 sha256、许可凭证）
  → kb_documents 建 staging 记录（review_status=pending）
  → 审核：管理员在控制台转正（可编辑标题/归属区/级别/许可）
  → 转正触发 ingest 任务（outbox，可重试）：
       DeepTutor ingest(file, kb=zone, metadata)
       → 返回 deep_doc_ref、chunk 数、modal 统计
       → 中心写 kb_documents.deep_ref、indexed_at、index_status
  → 失败：index_status=failed + 错误摘要，控制台可见，可重试
```

更新/删除：更新走“重新 ingest 新版本 + 旧版本归档”；删除先撤销检索（status=archived），再异步删 DeepTutor 文档。

## 5. 检索流程

```
中心 /api/kb/retrieve
  → 选 KB（zone）+ metadata filter（status=active）
  → DeepTutor retrieve(query, top_k=K*3)
  → 中心过滤：教师可见 doc_id、有效期、access_level、license
  → 角色标注：constraint/reference/adaptation
  → 生成用途：剔除 cloud_allowed=false
  → 返回（多模态资产给 asset_id，不直接给外链）
```

资产访问：`GET /api/kb/assets/{doc_id}/{asset_id}`，中心校验 grant 后流式返回；**不把 DeepTutor 的 URL 暴露给教师端**，避免绕过权限。

## 6. 迁移步骤（建议排期）

**P0 验证（1–2 天）**
- 在中心服务器部署 DeepTutor，确认 `kb` 模块可用、`serve` 的检索与 ingest 接口；
- 用真实样本验证：PDF（文本层/扫描）、DOCX 表格、PPTX 图片页、图片（教材页）；
- 记录真实响应字段（chunk_id、doc 引用、模态、分页信息），确定 HTTP 还是 CLI+工作区。

**P1 引擎抽象与开关（2–3 天）**
- 定义 `KnowledgeEngine` 接口：`ingest / retrieve / delete / status`；
- 现有内置实现保留为 `builtin`；新增 `deeptutor` 实现，`EDU_KB_ENGINE` 切换；
- 迁移 `kb_documents` 增 `deep_ref`、`engine`、`index_status`；检索结果字段保持兼容。

**P2 通用库试点（2 天）**
- 只把 `public` 区切到 DeepTutor，导入上海内容包 200 条验证检索质量；
- 跑权限回归：教师看不到未授权；生成时教材正文被剔除。

**P3 校本与受控 + 多模态资产（3 天）**
- `school / class / controlled` 切换；资产代理与 grant 校验；
- 受控/班级资产只允许教师端展示，不进入云端 prompt；
- 备份策略：`center.db` 与 DeepTutor 数据目录同一快照。

**P4 收尾（1 天）**
- 内置 chunk 表停止写入，保留只读一段观察期；
- 更新运维文档、健康检查（DeepTutor 不可用时中心明确降级为“仅个人库”）。

## 7. 验收标准

1. 四区权限测试与现在一致：未授权搜不到、授权后可见、撤销后立即失效；
2. 教材正文/班级/受控内容在任何生成请求中都不出现；
3. 扫描版 PDF 与图片页返回可用文字或图意描述，且能追溯到 doc/page/asset；
4. DeepTutor 宕机时中心返回明确降级（个人库可用），不静默空结果；
5. 每次 ingest/retrieve 有审计：谁、哪个区、哪些 doc/chunk、失败原因。

## 8. 风险与对策

| 风险 | 对策 |
|---|---|
| DeepTutor 1.x 接口不稳定 | P0 固化调用层；接口变更只改 adapter |
| 重切块导致 chunk_id 变化 | 中心只依赖 doc_id；引用展示用 doc+页/段落回退 |
| 资产 URL 绕过权限 | 一律走中心代理，短时签名，不给外链 |
| 多模态把学生图片带出云 | class/controlled 资产永不出中心；生成只用文本/图意描述 |
| 备份不一致 | 同一时刻快照两份数据，恢复时一起回滚 |
| 导入失败静默 | `index_status=failed` + 控制台待处理列表 |
## 9. 已确认的部署前提（2026-11-14）

- 教师**个人库保持现状**：本机 SQLite + FTS5，不进中心、不进 DeepTutor；
- DeepTutor 部署在**校内中心服务器**，只用它的知识库能力（解析/切块/向量/资产）；
- 源文件存在**中心本地磁盘**（建议 `/srv/edu-files/<zone>/<doc_id>/`），磁盘不足时再外挂存储；
- 外挂存储只改文件根路径（`EDU_FILES_DIR`），不改 DeepTutor 与中心的接口；
- 备份口径：`center.db` + 源文件目录 + DeepTutor 数据目录三者同一快照。
## 10. P0 验证结果（2026-11-14，中心服务器）

**环境**：DeepTutor 1.7.2 + `deeptutor-knowledge`、`deeptutor-parsing`、`parser-pymupdf4llm`、`parser-liteparse`；本地 embedding 服务（OpenAI 兼容 `/v1/embeddings`，当前 hashing-v1 512 维）；LLM 指 DeepSeek。

**已验证**
- `deeptutor kb create / add / search --format json` 可用；
- 检索响应：`sources[]` 含 `title, content, source, page, chunk_id, score`；
- DOCX：正文与**表格**都能抽出并命中；
- PPTX：文本框文字可命中，图片以 `[图片 N: image-01.png]` 占位；
- 扫描版 PDF：返回 `[Unsearchable PDF page 1]`，**不可检索**；
- 纯图片（PNG）：入库成功但无文字，需 OCR/视觉预处理。

**结论**
- 文本层 PDF/DOCX/PPTX 可直接交给 DeepTutor；
- 扫描件与图片必须补一条“视觉转文字”链路，两个选项：
  A. 安装 `parser-docling`（带 OCR，体积与内存较大）；
  B. **中心侧预处理**：图片/扫描页先用现有 DeepSeek 多模态转 Markdown（含图意说明），再把文本送 DeepTutor（推荐，复用已接的 `edu_read_image` 通路，权限与审计都在中心）。
- embedding 当前用 hashing 只为打通链路，正式上线换句向量模型（同一 `/v1/embeddings` 协议，DeepTutor 侧只需重建索引）。
## 11. 视觉预处理已落地（2026-11-14）

- 中心新增 `POST /api/kb/ingest/vision`：图片 / PPTX/DOCX 内嵌图 / PDF 页 → 多模态识别 → 文本（带“图片 N（模型识别，待核对）”标记），可 `save=true` 落 staging；
- 政策闸门：`public/school` 自动处理；`class/controlled` 与 `license=textbook` 必须 `approved=true`，否则返回 `skipped`，不调用模型、不产生图像文本；
- 云端实测：公开 PNG 自动识别；教材 PNG 未批准返回 skipped；PPTX 提取 1 张图；扫描 PDF 渲染 1 页并识别；识别文本送 DeepTutor `kb add` 后 `kb search` 可命中；
- 仍待做：教师端“一键批准”界面、识别完成→DeepTutor 的自动 outbox、资产（原图）代理。
## 12. 审批与自动入库已打通（2026-11-14）

- `kb_vision_jobs`：敏感图片上传先落 pending，教师端「确认中心 → 图片识别申请」一键批准/拒绝；
- 批准后：视觉识别 → staging 文档（14 天保留期）→ 自动进入 `kb_engine_jobs`；
- `kb_engine_jobs`：文档 → Markdown → `deeptutor kb add edu-<zone>`，成功写 `deep_ref/engine_status=indexed`，失败重试 5 次后标 failed；
- 云端实测：教材图片上传 → pending_approval → 教师批准 → processed → 自动推送到 `edu-public`，DB 显示 `deep_ref=edu-public, engine_status=indexed`，队列清空；
- 四个区 KB（edu-public / edu-school / edu-class / edu-controlled）已在中心服务器创建。
## 13. 转正与检索切换（2026-11-14）

- `POST /api/kb/documents/{id}/promote`：staging → active，写审核人与审计；管理控制台新增“暂存资料（待转正）”表，一键转正；
- `EDU_KB_ENGINE=deeptutor` 时检索走 `DeepTutorBackend`：一区一库 `cb search --format json`，按文档 id 回查中心元数据，再做可见性/状态/许可过滤；
- 历史数据回填：按归属区导出 `<doc_id>.md` 后 `kb add --docs-dir`，已回填 public 200 篇、controlled 2 篇；
- 云端实测：检索 `embedder=deeptutor`，生成用途只返回 public（受控被过滤）。
## 14. 换 BGE 并对比检索质量（2026-11-14）

- embedding 服务改为 fastembed + `BAAI/bge-small-zh-v1.5`（512 维，ONNX，无 torch）；看护脚本会在 8813 掉线时自动拉起；
- DeepTutor 四个 KB 用新 embedding 重建：`edu-public` 200 篇、`edu-controlled` 2 篇、`edu-school`/`edu-class` 各 1 篇占位；
- 同一组 20 条查询（知识点文字 → 命中文档）对比：

| 指标 | hashing-v1 | bge-small-zh-v1.5 |
|---|---|---|
| hit@1 | 0.60 | **1.00** |
| hit@3 | 1.00 | **1.00** |
| MRR | 0.80 | **1.00** |

- 说明：查询与标题接近，属于偏容易的集合；真实语义问法（同义改写、跨学科提问）差距会更大，后续应补一套人工标注的困难集；
- 检索延迟：DeepTutor 每区独立索引，初版串行约 19s；改为分区并行 + 跳过无正式资料的区后，单次约 5s。
## 15. 检索改走 HTTP 薄封装（2026-11-14）

- 新增 `services/deeptutor_shim`：用 DeepTutor 自己的 `RAGService` 暴露 `POST /search {kb, query, top_k}`，只检索不生成，权限/状态/许可过滤仍在中心；
- 中心 `DeepTutorBackend` 优先走 `EDU_DEEPTUTOR_API_URL`（默认 `http://127.0.0.1:8831`），未配置时回退 CLI；
- 实测单次检索 **0.26–0.36 秒**（CLI 约 5 秒，初版串行约 19 秒）；
- 看护脚本同时拉起 embedding（8813）与 shim（8831）。