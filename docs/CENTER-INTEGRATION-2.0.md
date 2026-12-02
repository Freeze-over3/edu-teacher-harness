# 校内中心服务对接文档（2.0）

> 服务名称：教师工作台 · 校内中心
> 服务版本：`0.1.0`
> 源码：`services/center`
> 文档日期：2026-12-02
> 接口规范：`GET /api/openapi.json`，调试页：`GET /api/docs`

## 1. 服务定位

校内中心部署在学校服务器或 NAS 上，一台服务器对应一所学校。

中心负责：

- 教师登录、令牌、账号角色
- 公共库 / 校本库 / 受控库的知识检索与授权
- 学校模型密钥托管与模型网关
- 审计、事件、能力包、配置下发
- 作业题库、作业报表、学校侧数据入口
- 企业微信 / 钉钉等渠道能力

中心不负责：

- 教师本机课程包、学生名册、观察记录、成绩明细
- 学生个人数据长期存储
- 教师本机文件

教师本机服务通过 `http://<center>/api/*` 调用中心；浏览器和管理控制台走 `/admin`。

## 2. 接入信息

### 2.1 基础地址

生产环境示例：

```text
http://47.103.32.230:8800
```

正式部署建议由反向代理终止 TLS，对外使用：

```text
https://<学校域名>
```

中心内部默认监听：

```text
127.0.0.1:8800
```

### 2.2 版本与文档

```text
GET /api/health
GET /api/openapi.json
GET /api/docs
```

注意：当前线上中心 OpenAPI 为 `0.1.0`、86 个路径；2.0 源码包含更多新接口，部署 2.0 前需以目标环境的 `/api/openapi.json` 为准。

### 2.3 单校约束

中心数据库只有一所学校：

- 不需要传 `school_id`
- 不存在跨校查询
- 账号和学校信息由中心启动配置决定

## 3. 认证

### 3.1 登录

```http
POST /api/auth/login
Content-Type: application/json

{
  "account": "teacher01",
  "password": "<教师密码>",
  "client": "harness"
}
```

成功响应：

```json
{
  "token": "<access-token>",
  "expires_at": "2026-12-02T23:54:43+00:00",
  "teacher": {
    "id": "...",
    "account": "teacher01",
    "name": "张老师",
    "role": "teacher",
    "profile": {}
  },
  "school": {
    "id": "...",
    "code": "test-school",
    "name": "Test-Middle-School",
    "stage": "primary"
  }
}
```

同时会写入 HttpOnly Cookie：

```text
edu_center_session
```

### 3.2 携带令牌

优先使用 Bearer：

```http
Authorization: Bearer <access-token>
```

也支持浏览器 Cookie。教师端启动器和原生工具使用 Bearer，浏览器使用 Cookie。

### 3.3 当前身份

```http
GET /api/auth/me
GET /api/auth/profile
```

### 3.4 退出

```http
POST /api/auth/logout
Authorization: Bearer <access-token>
```

退出会撤销当前会话并删除 Cookie。

### 3.5 会话规则

- 默认有效期：12 小时，可通过 `EDU_SESSION_HOURS` 配置
- 账号停用、会话撤销、令牌过期均返回 `401 unauthorized`
- 登录失败达到配置阈值会锁定账号
- 单 IP 登录请求有频率限制

## 4. 通用响应与错误

### 4.1 业务错误

中心业务错误统一返回：

```json
{
  "error": {
    "code": "forbidden",
    "message": "无权访问"
  }
}
```

常见状态码：

| HTTP | code | 含义 |
|---|---|---|
| 400 | `bad_request` | 请求参数不合法 |
| 401 | `unauthorized` | 未登录、令牌过期或账号停用 |
| 403 | `forbidden` | 权限不足或受控数据被拒绝 |
| 404 | `not_found` | 资源不存在 |
| 409 | `conflict` | 账号/资源冲突 |
| 413 | `payload_too_large` | 模型请求体超限 |
| 422 | FastAPI 默认 | 请求体字段校验失败，响应为 `detail` 数组 |
| 429 | `rate_limited` / `too_many_attempts` | 请求或登录过于频繁 |
| 503 | `llm_not_configured` / `ingest_not_configured` | 服务端能力未配置 |

### 4.2 422 说明

FastAPI/Pydantic 的参数校验错误不走业务错误封装，例如：

```json
{
  "detail": [
    {
      "type": "list_type",
      "loc": ["body", "corpora"],
      "msg": "Input should be a valid list"
    }
  ]
}
```

已知兼容问题：

```text
POST /api/kb/retrieve 的 corpora 字段必须是数组。
传 corpora: null 会返回 422。
客户端应省略该字段或传 []。
```

### 4.3 限流

- 普通 `/api/*`：默认 240 次/分钟，按令牌或来源 IP 计数
- 模型网关：默认 60 次/分钟，按教师令牌计数
- 登录：按来源 IP 限制
- 超限返回 `429`，带 `Retry-After` 响应头
- `/api/health`、`/api/docs`、`/api/openapi.json`、`/admin` 不参与普通限流

## 5. 启动配置与能力包

### 5.1 读取配置

```http
GET /api/config
Authorization: Bearer <token>
```

响应包含：

```json
{
  "app": "教师工作台中心",
  "version": "0.1.0",
  "school": {},
  "teacher": {},
  "model": {
    "name": "deepseek-chat",
    "configured": true,
    "gateway": "/api/llm"
  },
  "retrieval": {
    "top_k": 8,
    "embedding": "deeptutor",
    "semantic": true
  },
  "audit_retention_days": 365,
  "capabilities": [],
  "pending_events": 0
}
```

教师端应缓存整份配置；中心不可用时使用缓存，并在界面标注“配置来自缓存”。

### 5.2 能力包

```http
GET /api/capabilities
Authorization: Bearer <token>
```

管理员开关：

```http
PUT /api/school/capabilities/{key}
```

必需能力不能关闭；关闭结果以中心为准。

## 6. 知识库检索

### 6.1 检索

```http
POST /api/kb/retrieve
Authorization: Bearer <token>
Content-Type: application/json

{
  "query": "五年级语文《鸟的天堂》教学设计",
  "corpora": ["public", "school"],
  "limit": 8,
  "purpose": "lesson_prep",
  "module": "lesson-prep"
}
```

字段说明：

| 字段 | 必填 | 说明 |
|---|---|---|
| `query` | 是 | 1–200 字 |
| `corpora` | 否 | 数组；可省略或 `[]`；可选 `public` / `school` / `class` / `controlled` |
| `limit` | 否 | 0–30，0 表示服务端默认 |
| `purpose` | 否 | 检索用途，用于审计和策略 |
| `module` | 否 | 调用模块，例如 `lesson-prep` |
| `scope` | 否 | 传 `personal` 时检索教师个人库 |

响应示例：

```json
{
  "items": [
    {
      "chunk_id": "...",
      "document_id": "...",
      "title": "《鸟的天堂》教学设计",
      "excerpt": "……",
      "scope": "school",
      "corpus": "school",
      "permission": "school",
      "score": 0.82
    }
  ],
  "embedder": "deeptutor",
  "hits": 1
}
```

个人库检索：

```json
{
  "query": "我的课堂笔记",
  "scope": "personal",
  "limit": 8
}
```

个人库响应带：

```json
{
  "scope": "personal",
  "items": []
}
```

### 6.2 个人库上传

```http
POST /api/kb/personal/ingest
Authorization: Bearer <token>
Content-Type: application/octet-stream
x-filename: <URL 编码的文件名>

<文件原始字节>
```

### 6.3 文档接口

教师可看标题和出处：

```text
GET /api/kb/documents
GET /api/kb/stats
GET /api/kb/documents/{doc_id}/read
```

管理员可管理正文：

```text
POST   /api/kb/documents
PATCH  /api/kb/documents/{doc_id}
DELETE /api/kb/documents/{doc_id}
POST   /api/kb/uploads
POST   /api/kb/reindex
GET    /api/kb/index-status
```

### 6.4 受控资料授权

```text
POST /api/kb/access-requests
GET  /api/kb/access-requests/mine
POST /api/kb/access-requests/{id}/approve
POST /api/kb/access-requests/{id}/reject
GET  /api/kb/grants
POST /api/kb/grants
DELETE /api/kb/grants/{id}
```

规则：

- `controlled` 文档必须管理员审批
- `class` / `textbook` 可按规则自助审批
- 受控资料不能进入家长/学生通道
- 授权对象是请求教师本人，不是审批人

### 6.5 教师投稿

```text
POST /api/kb/submissions
GET  /api/kb/submissions/mine
GET  /api/kb/submissions/{id}
```

管理员审批：

```text
GET  /api/kb/submissions
POST /api/kb/submissions/{id}/approve
POST /api/kb/submissions/{id}/reject
```

未审核投稿不参与检索。

## 7. 模型网关

### 7.1 调用方式

模型请求不直接访问上游模型，而是走中心：

```http
POST /api/llm/{path}
x-api-key: <教师 access-token>
x-edu-data-class: private
Content-Type: application/json

{
  "model": "任意客户端模型名",
  "messages": [...]
}
```

`path` 是上游模型路径，例如：

```text
/api/llm/v1/messages
/api/llm/v1/chat/completions
```

### 7.2 网关行为

- 中心用 `x-api-key` 校验教师令牌
- 模型名由中心配置决定，客户端传入的模型名会被覆盖
- 客户端不能获得学校模型密钥
- `x-edu-data-class: controlled` 或 `restricted` 直接返回 403
- 请求体默认上限 2 MB
- 超限返回 413
- 上游不可达返回 502
- 未配置模型返回 503 `llm_not_configured`
- 每次调用写审计，只记录路径、模型、状态、字节数，不记录提示词正文

### 7.3 数据分级

允许：

```text
public
private
```

拒绝：

```text
controlled
restricted
```

教师端必须保证学生个人明细、受控资料、未成年人数据不出本机。

## 8. 审计

教师端批量上报本机审计：

```http
POST /api/audit/events
Authorization: Bearer <token>
Content-Type: application/json

{
  "items": [
    {
      "action": "lesson.confirm",
      "subject": "<对象 ID>",
      "detail": {
        "source": "local"
      },
      "occurred_at": "2026-12-02T12:00:00+08:00"
    }
  ]
}
```

响应：

```json
{"recorded": 1}
```

管理员查询：

```http
GET /api/audit?action=<动作>&limit=100
```

管理员手工清理：

```http
POST /api/audit/purge
```

审计默认保留 365 天，由后台每日清理。

## 9. 事件

教师拉取待读事件：

```http
GET /api/events?limit=50
Authorization: Bearer <token>
```

确认已读：

```http
POST /api/events/{event_id}/ack
```

管理员推送学校事件：

```http
POST /api/school/events
Authorization: Bearer <管理员 token>

{
  "kind": "school_notice",
  "title": "年级组例会",
  "body": "本周五召开年级组例会",
  "payload": {},
  "ttl_hours": 72
}
```

学校侧系统推送事件：

```http
POST /api/ingest/events
x-edu-ingest-token: <共享口令>

{
  "kind": "homework_submission",
  "title": "作业提交",
  "body": "",
  "payload": {},
  "ttl_hours": 72
}
```

`ingest` 口令只允许推事件，不能登录、不能读知识库、不能调模型。

## 10. 作业题库与报表

题库：

```text
GET  /api/homework/shared-questions
POST /api/homework/shared-questions
```

报表：

```text
GET  /api/homework/report
GET  /api/homework/report/assignments
POST /api/homework/report/lead
POST /api/homework/report/sync
```

用于中心侧汇总、区级报表和作业数据同步；教师本机仍保存作业明细。

## 11. 学校与教师管理

管理员接口：

```text
GET   /api/school/teachers
POST  /api/school/teachers
POST  /api/school/teachers/import
PATCH /api/school/teachers/{teacher_id}
POST  /api/school/teachers/{teacher_id}/password
POST  /api/school/teachers/{teacher_id}/recording-account
DELETE /api/school/teachers/{teacher_id}/recording-account
POST  /api/school/assignments/import
GET   /api/school/guard-events
```

管理员角色：

```text
school_admin
```

教师角色：

```text
teacher
```

管理员接口返回 403 表示当前账号不是学校管理员。

## 12. 企业微信 / 钉钉渠道

企业微信：

```text
GET  /api/channels/wecom/users
GET  /api/channels/wecom/students
POST /api/channels/wecom/send
POST /api/channels/wecom/send-parent
POST /api/channels/wecom/send-parent-file
POST /api/channels/wecom/dingtalk/group
```

钉钉：

```text
GET  /api/channels/dingtalk/structure
POST /api/channels/dingtalk/group
POST /api/channels/dingtalk/homework
GET  /api/channels/dingtalk/homework/{homework_id}
```

回调：

```text
GET  /wecom/callback
POST /wecom/callback
```

渠道能力依赖中心配置：

```text
EDU_WECOM_*
EDU_DINGTALK_*
```

未配置时会明确报错，不会静默成功。

## 13. 录音与会议

```text
GET /api/meetings/recordings
GET /api/meetings/recordings/{record_id}
```

录音服务地址由中心配置，会议纪要正文仍由教师本机保存。

## 14. 视觉与 OCR

```text
POST /api/vision/ocr
GET  /api/kb/vision-jobs
POST /api/kb/vision-jobs/{job_id}/approve
POST /api/kb/vision-jobs/{job_id}/reject
POST /api/kb/ingest/vision
```

用于图片文字识别、作业/试卷图片入库审核。

## 15. 管理控制台

浏览器页面，不是 JSON API：

```text
GET /admin
GET /admin/login
POST /admin/login
POST /admin/logout
GET /admin/accounts
GET /admin/audit
GET /admin/events
GET /admin/knowledge
GET /admin/capabilities
```

管理控制台使用独立 Cookie 会话，和教师 Bearer API 分开。

## 16. 完整接口目录

以下是 2.0 源码中的 API 路径，实际以目标环境 `/api/openapi.json` 为准。

### 认证与配置

```text
POST /api/auth/login
POST /api/auth/logout
GET  /api/auth/me
GET  /api/auth/profile
GET  /api/config
GET  /api/capabilities
GET  /api/health
```

### 知识库

```text
POST   /api/kb/retrieve
POST   /api/kb/personal/ingest
GET    /api/kb/personal/documents/{document_id}
DELETE /api/kb/personal/documents/{document_id}
GET    /api/kb/stats
GET    /api/kb/documents
POST   /api/kb/documents
GET    /api/kb/documents/{doc_id}
PATCH  /api/kb/documents/{doc_id}
DELETE /api/kb/documents/{doc_id}
GET    /api/kb/documents/{doc_id}/read
POST   /api/kb/documents/{doc_id}/promote
POST   /api/kb/uploads
POST   /api/kb/reindex
GET    /api/kb/index-status
POST   /api/kb/ingest/vision
GET    /api/kb/vision-jobs
POST   /api/kb/vision-jobs/{job_id}/approve
POST   /api/kb/vision-jobs/{job_id}/reject
POST   /api/kb/access-requests
GET    /api/kb/access-requests/mine
POST   /api/kb/access-requests/{request_id}/approve
POST   /api/kb/access-requests/{request_id}/reject
GET    /api/kb/grants
POST   /api/kb/grants
DELETE /api/kb/grants/{grant_id}
POST   /api/kb/submissions
GET    /api/kb/submissions
GET    /api/kb/submissions/mine
GET    /api/kb/submissions/{submission_id}
POST   /api/kb/submissions/{submission_id}/approve
POST   /api/kb/submissions/{submission_id}/reject
GET    /api/kb/textbook/points
POST   /api/kb/textbook/points
GET    /api/kb/zones/class/summary
```

### 模型、审计、事件

```text
POST /api/llm/{path}
POST /api/audit/events
GET  /api/audit
POST /api/audit/purge
GET  /api/events
POST /api/events/{event_id}/ack
POST /api/school/events
GET  /api/school/events
GET  /api/school/guard-events
POST /api/guard/events
POST /api/ingest/events
```

### 作业、学校、渠道、视觉

```text
GET  /api/homework/shared-questions
POST /api/homework/shared-questions
GET  /api/homework/report
GET  /api/homework/report/assignments
POST /api/homework/report/lead
POST /api/homework/report/sync
GET  /api/school/teachers
POST /api/school/teachers
POST /api/school/teachers/import
PATCH /api/school/teachers/{teacher_id}
POST /api/school/teachers/{teacher_id}/password
POST /api/school/teachers/{teacher_id}/recording-account
DELETE /api/school/teachers/{teacher_id}/recording-account
POST /api/school/assignments/import
PUT  /api/school/capabilities/{key}
GET  /api/school/guard-events
GET  /api/channels/wecom/users
GET  /api/channels/wecom/students
POST /api/channels/wecom/send
POST /api/channels/wecom/send-parent
POST /api/channels/wecom/send-parent-file
POST /api/channels/wecom/dingtalk/group
GET  /api/channels/dingtalk/structure
POST /api/channels/dingtalk/group
POST /api/channels/dingtalk/homework
GET  /api/channels/dingtalk/homework/{homework_id}
GET  /api/meetings/recordings
GET  /api/meetings/recordings/{record_id}
POST /api/vision/ocr
GET  /wecom/callback
POST /wecom/callback
```

## 17. 对接流程建议

教师端启动：

```text
1. GET /api/health
2. POST /api/auth/login
3. 保存 token，后续使用 Authorization: Bearer
4. GET /api/config 缓存学校、模型、能力包
5. GET /api/capabilities
6. 检索：POST /api/kb/retrieve
7. 模型：POST /api/llm/{path}，x-api-key 使用教师 token
8. 批量上报本地审计：POST /api/audit/events
9. 拉取事件：GET /api/events
10. 退出：POST /api/auth/logout
```

关键约束：

- 不把学生个人明细、家长联系方式、受控资料发给中心或模型
- 不把学校模型密钥下发到教师端
- `controlled` 数据禁止进入模型网关
- 检索请求不要发送 `corpora: null`
- 中心不可用时使用本地缓存，不要伪造成功

## 18. 部署路径

默认安装：

```text
程序与 venv：/opt/edu-center
数据目录：  /var/lib/edu-center
环境变量：  /opt/edu-center/.env
工作目录：  /opt/edu-center/services/center
```

systemd：

```text
/etc/systemd/system/edu-center.service
/etc/systemd/system/edu-embedding.service
```

数据文件：

```text
/var/lib/edu-center/center.db
/var/lib/edu-center/secret_key
/var/lib/edu-center/admin_password.txt
```

旧版文档路径：

```text
/opt/edu-harness/services/center
/srv/edu-center
```

容器：

```text
程序：/app
数据：/data
```

## 19. 配置项速查

核心环境变量：

```text
EDU_DATA_DIR=/var/lib/edu-center
EDU_PORT=8800
EDU_HOST=127.0.0.1
EDU_SCHOOL_NAME=<学校名>
EDU_SCHOOL_CODE=<学校代码>
EDU_ADMIN_ACCOUNT=admin
EDU_ADMIN_PASSWORD=<至少 12 位>
EDU_COOKIE_SECURE=1
EDU_SESSION_HOURS=12
EDU_LLM_BASE_URL=<模型上游地址>
EDU_LLM_API_KEY=<学校模型密钥>
EDU_LLM_MODEL=<学校固定模型>
EDU_EMBEDDING_URL=<embedding 服务地址>
EDU_INGEST_TOKEN=<外部系统推送口令>
EDU_RATE_LIMIT_PER_MINUTE=240
EDU_LLM_RATE_PER_MINUTE=60
```

完整列表见 `center/deploy/env.example`。

## 20. 已知问题

| 问题 | 说明 |
|---|---|
| `corpora: null` 返回 422 | 客户端省略该字段或传 `[]` |
| 线上与 2.0 源码接口数量不一致 | 线上 OpenAPI 86 路径，2.0 源码更多；部署后再核对 |
| 线上中心是否已部署 2.0 | 需以目标环境 `/api/health` 和 `/api/openapi.json` 为准 |
| 中心 `cryptography` 未在 pyproject 声明 | 依赖企业微信回调时必须显式安装 |
| 多副本部署未支持 | SQLite 单副本，限流为进程内；多副本需反代/Redis 限流 |

## 21. 最小联通验证

```bash
curl -fsS http://<center>/api/health

curl -fsS -X POST http://<center>/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"account":"teacher01","password":"<密码>","client":"harness"}'

curl -fsS http://<center>/api/config \
  -H "Authorization: Bearer <token>"

curl -fsS -X POST http://<center>/api/kb/retrieve \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"query":"鸟的天堂","corpora":["public","school"],"limit":8}'
```

---

对接变更时，请同步检查 `/api/openapi.json`、`center/deploy/env.example` 和本文件。
