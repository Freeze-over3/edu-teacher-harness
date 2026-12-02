# ADR-0003 · DSH 组合层：出版依赖，不 fork

- 状态：已采纳
- 日期：2026-11-10

## 背景

产品界面就是 harness 本身（会话、工具、产物、审批），教师端领域能力以工具与资产进入它。上游 `@deepseek-ai/dsh` 已发布到 npm，且明确声明 public API pre-stable。

## 决策

1. **DSH 作为精确版本的 npm 依赖**，不做 git 克隆、不改上游源码。当前钉 `0.2.2-rc.1`。
2. **分发单位是 bundle，`--patch` 只用于开发**。`packages/composition/bundle` 是 `dsh.bundle` 包，
   装进 profile 后由 `dsh.profile.bundles` 引入；开发期用 `EDU_DEV_PATCH=1` 叠加同一份补丁文件，
   避免"产品组合只存在于某人的命令行参数里"。补丁只做三件事：插入自有行、关闭不需要的上游行、覆盖配置值。
3. **领域能力走 MCP**。`packages/mcp-education` 是 stdio MCP server，读 `EDU_API_URL` 与教师令牌，把云端 REST 暴露成工具。工具是协议边界，不受 DSH 类型变动影响。
4. **界面扩展后置**。第一版只用 harness 自带界面（会话 + 工具 + 产物）；需要业务页时再加 `dsh.client` 插件，且业务页数量控制在 3 个以内——页面数量就是升级时的适配面积。
5. **升级策略**：按季度 + 安全修复插队；每次升级只改 `packages/composition` 的补丁与 `packages/client-education` 的适配；升级前跑冒烟清单（见 `docs/upgrade-checklist.md`）。

## 后果

**收益**：上游升级是一次依赖版本变更；不承担上游仓库的测试、文档与发布义务；产品仓库干净。

**代价**：补丁行 id 与配置字段随上游变动，需要维护；客户端插件受 slot/props 契约影响，属于编译期可见的破坏。

**约束**：不 import 上游 `packages/*/src` 深路径；只用包公开 exports 与文档化配置字段。
