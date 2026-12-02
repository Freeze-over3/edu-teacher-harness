# mcp-education · 云端能力的工具化层

把云端领域能力暴露为 MCP 工具，供 harness 会话里的模型调用。工具是协议边界：
上游 DSH 的类型与 slot 契约变化不会波及这里。

## 形态

- stdio MCP server，`python -m edu_mcp`；
- 无第三方依赖（只用标准库），启动快，教师机器上不会因为缺包失败；
- 协议 2024-11-05，工具调用结果统一是 JSON 文本。

## 配置（由 harness 的 MCP 客户端注入）

| 环境变量 | 必填 | 说明 |
|---|---|---|
| `EDU_API_URL` | 否 | 云端地址，默认 `http://127.0.0.1:8810` |
| `EDU_TOKEN` | 是 | 教师令牌；与 `EDU_TOKEN_FILE` 二选一 |
| `EDU_TOKEN_FILE` | 否 | 令牌文件路径；适合桌面端写入 short-lived 令牌 |
| `EDU_API_TIMEOUT` | 否 | 单次请求超时秒数，默认 20 |

## 工具

| 工具 | 作用 |
|---|---|
| `edu_whoami` | 当前教师与学校 |
| `edu_lesson_plan_spec` | 课程包结构规范（写课程包前先调） |
| `edu_list_lesson_plans` | 列出已提交的课程包 |
| `edu_get_lesson_plan` | 读取课程包（可指定历史版本） |
| `edu_save_lesson_plan` | 提交新课程包（服务端规范化并校验） |
| `edu_add_lesson_plan_version` | 提交修订版本 |
| `edu_confirm_lesson_plan` | 确认当前版本（校验强审项、留痕、关待办） |
| `edu_list_classes` | 本校班级与我的任课数 |
| `edu_create_class` | 登记班级（名称归一化判重） |
| `edu_my_week` | 我的课（未来几天，跳过周末） |
| `edu_list_todos` | 待办列表（免打扰窗口外不显示） |
| `edu_complete_todo` | 完成待办 |
| `edu_list_homework` | 作业列表（含样本口径） |
| `edu_create_homework` | 登记作业与样本份数 |
| `edu_record_error` | 登记一条共性错因 |
| `edu_generate_review` | 生成讲评稿草稿 |
| `edu_confirm_review` | 确认讲评稿（必审两项） |
| `edu_list_students` | 班级学生名册 |
| `edu_add_student` | 登记学生（仅班级/姓名/学号/座位号） |
| `edu_add_observation` | 记录观察（三类闭集） |
| `edu_create_followup_card` | 建三段式跟进卡 |
| `edu_review_followup_card` | 推进跟进卡状态 |
| `edu_search_knowledge` | 检索学校共享资料与自己上传的资料（备课引用） |
| `edu_list_shared_resources` | 学校共享资源列表 |
| `edu_read_shared_resource` | 读取共享资源文本 |

工具在会话中的名字形如 `mcp__education__edu_save_lesson_plan`。

## 设计约束

- 工具描述写给模型看：说清何时用、参数、返回，不出现 UI 或实现词汇；
- 失败以 `isError` 内容返回，不抛协议错误，模型能看到可执行的原因；
- 单次返回截断到 2 万字符，避免大文档挤占上下文；
- 二进制共享资源返回说明与前 512 字节 base64，不返回乱码；
- 标准流强制 UTF-8：Windows 上以管道启动时默认按本地代码页编解码，不切换会让中文变成乱码。

## 默认工具集

25 个：`edu_whoami`、课程包 7 个、班级与课表 3 个、待办 2 个、作业与讲评 5 个、班级育人 5 个、知识库 1 个、共享资源 2 个。

## 测试

```powershell
python -m pytest
```
