# ADR-0007 · 账号由学校签发，模型由学校统一配置

- 状态：已采纳
- 日期：2026-11-10

## 背景

目标产品虽然以 DSH 为底层，但不是"DeepSeek Harness 的发行版"：教师不该看到 DeepSeek 账号登录，
也不该各自持有模型密钥。账号由学校云服务签发；模型能力由学校统一配置、统一计费。

## 决策

1. **关闭上游账号与模型设置面**：`deepseek-account`、`llm-deepseek-account`、`ui-settings-account`、
   `ui-settings-models` 在组合层关闭；教师无法登录官方账号，也看不到模型配置页。
2. **账号只有一处**：学校云服务的 `/api/auth` 签发教师令牌；harness 通过启动环境拿到令牌
   （`EDU_TOKEN`），用于 MCP 工具与模型网关。
3. **模型走学校网关**：`llm-deepseek` 行的 `baseURL` 指向云端 `/api/llm`，`apiKeyEnv` 用 `EDU_TOKEN`；
   云端校验教师令牌后，用 `EDU_LLM_API_KEY` 与 `EDU_LLM_BASE_URL` 转发到学校选定的上游。
   教师机器上没有任何模型密钥。
4. **找不到学校配置时明确失败**：网关返回 503 `llm_not_configured`，而不是回落到官方账号或环境里的
   其它密钥。

## 后果

**收益**：账号与计费都在学校侧；换模型、换供应商、限流只改服务端；教师客户端零密钥。

**代价**：学校必须提供上游地址与密钥；离线或网关不可用时模型不可用（本地文件与会话仍在）。
上游协议必须是 Messages 兼容（`/v1/messages`），这是 DSH 当前传输格式的约束。

**反转条件**：若学校只提供 OpenAI 兼容端点，需要在网关里做协议转换，或改用 DSH 的 pi-ai 适配器。
