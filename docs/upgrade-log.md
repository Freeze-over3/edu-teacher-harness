# DSH 升级记录

每次升级 DSH 都在这里留一行：日期、旧版本 → 新版本、补丁改动、验证结论。

| 日期 | 版本 | 补丁改动 | 结论 |
|---|---|---|---|
| 2026-11-10 | — → 0.2.2-rc.1 | 首次建立组合层：`mcp-education` 行、5 个上游行关闭、`system-prompt` 人设 | `--dump-config` 通过，无未知行警告 |
| 2026-11-10 | 0.2.2-rc.1 | 补丁封装为 `@edu-harness/bundle-education` 并装入 profile（`dsh.profile.bundles`） | `--dump-config` 显示 "patched by @edu-harness/bundle-education"，无 `--patch`、无警告 |
| 2026-11-10 | 0.2.2-rc.1 | 同版本内的产品层改动：插入 `skill-office` 与 `edu-guard`（带必需行清单）、`edu-guard` 兜底 `llm-deepseek/agent-loop/tool-executor-native/sandbox`；教学 preset 人设加 Office 交付要求 | `--dump-config` 仍无警告；`--patch` 关闭 `edu-bridge` 启动后守卫 `re-enabled` 且桥接可用；云端 110 用例通过 |

**同版本内的兼容性说明**（不属于 DSH 升级）：

- `DSH_HOME` 从 `packages/composition/.dsh-home` 迁到 `<产品>/data/dsh-home`；旧目录不再使用，需要保留会话时手工搬移；
- 新增迁移 `0010`（能力包 `required`）与 `0011`（教师设置）；服务启动时自动执行。

## 升级时的固定动作

1. 改 `packages/composition/package.json` 的精确版本并 `npm install`；
2. `node launch.mjs --dump-config`；
3. 按 `docs/upgrade-checklist.md` 逐项验证；
4. 在这里追加一行，写清本次补丁新增/失效的行。
