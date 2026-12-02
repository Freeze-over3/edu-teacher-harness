# 升级检查清单

上游声明 public API pre-stable，升级按「季度 + 安全修复插队」进行，每次升级都跑完这份清单。
目标不是"能启动"，而是"组合层没有静默退化"。

## 1. 版本与依赖

- [ ] `packages/composition/package.json` 的 `@deepseek-ai/dsh` 改成目标精确版本；
- [ ] `npm install` 后确认 `node_modules/@deepseek-ai/dsh/package.json` 版本一致；
- [ ] 记录升级前后的版本号到 `docs/upgrade-log.md`；
- [ ] 壳、DSH、bundle 三个版本号一致（ADR-0013 D9）。

## 2. 组合层仍然成立

- [ ] `node packages/composition/launch.mjs --dump-config` 成功（不带 `--patch`，验证已安装的 bundle）；
- [ ] 输出中出现 `patched by @edu-harness/bundle-education`；
- [ ] 输出里仍有 `edu-tools`、`edu-bridge`、`edu-cloud`、`edu-guard`、`skill-office` 五行；
- [ ] 被关闭的行仍然被关闭：`session-log-deepseek`、`plugin-package-inventory-deepseek`、
      `ui-settings-session-log`、`product-analytics`、`desktop-product-telemetry`、`ui-model-selection`；
- [ ] 启动日志里没有 "patch naming an entry that does not exist" 警告；
- [ ] `llm-deepseek.baseURL` 指向校内中心 `/api/llm`（不是公网）；
- [ ] `node scripts/check-contract.mjs` 通过（页面路径与桥接白名单一致）。
- [ ] `node scripts/patch-ui-layout.mjs` 重跑成功（侧栏宽度补丁：`dsh-client-ui-layout` 的
      `clampWidth(…, 264→132, 420)`、默认 `280→140` 六处常量，以及 dsh-client-ui-sidebar 收起态
      行距 `gap:12px→2px`（与展开态一致，收起仅隐藏标题不改间距）共七项；脚本幂等，DSH 升级后必须重打，
      替换次数不符会报错退出，此时需人工核对上游源码再更新脚本）。

## 3. 两个服务与身份

- [ ] 中心 `/api/health` 返回 `ok`，`embedding` 与 `semantic` 符合当前部署；
- [ ] 本机服务 `/api/health` 返回 `ok`，`workspace_exists` 为真；
- [ ] 教师账号登录中心成功，`/api/config` 返回能力包与模型名；
- [ ] 本机服务 `/api/bootstrap` 的 `offline` 为 `false`，`config_fetched_at` 是刚同步的时间；
- [ ] 中心停用该教师后，下一次需要令牌的调用返回 401，页面能看到原因；
- [ ] `edu_whoami` 返回的教师与登录身份一致；`edu_composition_status` 的所有必需行为 `ok`。

## 4. 端到端（真实一次备课）

- [ ] 备课页点「生成课程包」立即出现「提交中…」，不跳转会话；
- [ ] 检索同时命中个人资料与公共/校本资料，结果标注「我的/公共/学校」；
- [ ] 课程包提交后出现在列表，修订产生 version 2，version 1 内容不变；
- [ ] 不合规课程包返回具体校验原因（`lesson_plan_invalid`），不是 500；
- [ ] 助手用 `office-docx`/`office-pptx` 各产出一份文件、`present` 交付，
      并调用 `edu_attach_lesson_file` 登记；备课页能下载到同样大小的文件；
- [ ] 三项人工核对不齐时确认被拒（`checks_incomplete`），齐了之后状态变 `confirmed`；
- [ ] 确认记录出现在本机审计，且补报到中心后 `/api/audit` 能查到；
- [ ] 管理端推一条事件，本机拉取后在待读列表出现，读后回执回到中心。

## 5. 离线与降级

- [ ] 断外网：检索可用，生成明确失败并给出原因；
- [ ] 断校内网：个人库检索与本地文件仍可用，界面标注「公共库暂不可用」；
- [ ] 本机服务未启动：页面提示"本机服务未响应"（502 `local_unreachable`），不是空白页；
- [ ] 恢复网络后审计自动补报，事件重新拉取。

## 6. 本地文件与工作区

- [ ] 会话能读写教师工作区（启动日志打印的「工作区」路径）；
- [ ] 设置页「选择目录」在页面内完成（浏览式选择器，不是 Host 桌面的原生窗口）；
- [ ] 工作区改成另一个绝对路径后重启，启动日志与 `/edu/-/host` 都显示新路径；
- [ ] 登记工作区外的文件被拒（`outside_workspace`）。

## 7. 记录

- [ ] 把本次补丁 diff（新增/删除的行）贴在升级 PR 描述里；
- [ ] 若某行 id 变了，在 `docs/migration-map.md` 的「DSH 组合」一节记新旧 id；
- [ ] 若接口或配置键变了，更新 `docs/upgrade-log.md` 与对应 README。
