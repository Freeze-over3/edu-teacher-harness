# ADR-0005 · 客户端界面：只读面板，不做主列页面

- 状态：已被 [ADR-0009](0009-module-pages.md) 取代（主列页面已实现；本文件保留当时的调研结论）
- 日期：2026-11-10

## 更新（已实现的部分）

- **Host 桥接**：`packages/composition/bridge` 注册 `/edu` 前缀路由，用 Host 进程里的
  教师令牌转发白名单内的 GET 请求；令牌不出 Host，响应不缓存，跨站请求 403，非 GET 405。
- **客户端面板**：`packages/client-education/lib/client.js` 注册到 `sidebar.footer.action`，
  点开显示"待办"与"我的课"，数据来自 `/edu/api/workflow/todos` 与 `/edu/api/org/my-week`。
- **验证过**：桥接的同源/方法/白名单边界、`/edu/api/auth/me` 与 `/edu/api/lesson-plans` 的透传、
  客户端行出现在 Web 启动图谱（`plugins/??...@edu-harness/plugin-education-ui/client.js`）、
  手写 bundle 的模块格式与 slot 注册（`scripts/check-client-bundle.mjs`）。
- **未验证**：真实浏览器里的渲染效果——本轮没有浏览器自动化环境，需要人工打开确认。

主列页面（课表网格、错因排序等）仍不做，理由见下。

## 背景

产品目标是"主界面就是 harness"。为了验证这一点，原本计划做一个客户端插件
（`packages/client-education`）展示"我的课/待办"。调研了上游 0.2.2-rc.1 的客户端扩展面后，
结论是这个页面不是"写个组件"的工程量，它缺两样前置条件。

## 调研结论（有代码依据）

1. **数据通道缺失**：教师的云端令牌只存在于 MCP 子进程的环境变量里（bundle 的 `mcp-education` 行注入）。
   浏览器与客户端插件拿不到令牌；直接调云端会跨源，且令牌不应下发给页面。
   可行方案是 Host 侧注册一个代理路由（`ctx.webServer.register({ kind: 'prefix', path: '/edu/api', handler })`），
   由子进程或 Host 持有令牌转发。这条链路要新增一个 Host 插件并保证 Origin 校验。
2. **页面挂载点不是任意页面**：`sidebar.panellist` 的每个 id 必须对应一个 `MainPanelId`，
   即主列面板；新增主面板要改 `ui-layout` 的面板注册，而不是在侧栏塞一个列表项。
   `settings.general.item` 的形状绑定 `configForms`（配置表单服务），我们的数据不是宿主配置；
   `sidebar.footer.action` 与 `sidebar.brand.*` 能放元素，但只能承载一个按钮/文字，不适合展示列表。

## 决策

- **侧栏只读面板**：已实现（见上）。数据经 Host 桥接，令牌不下发；面板只读，不承担编辑。
- **主列页面**：不做。`sidebar.panellist` 的每个 id 必须对应一个 `MainPanelId`，新增主面板要改
  `ui-layout` 的面板注册；在出现"必须在界面上完成"的高频操作之前，不值得为此引入第二套前端构建。
- 教师端入口仍是会话（MCP 工具）+ 侧栏面板 + 管理控制台 `/admin`。

## 后果

**收益**：界面扩展停在"一个只读面板"的规模，升级时只需适配一个 slot；不引入第二套前端构建与第二套鉴权。

**代价**：课表网格、错因排序这类结构化操作仍只能在对话里完成；面板样式依赖宿主的设计变量。

**反转条件**：出现"必须在界面上完成"的高频操作（如 40 条错因排序）时，按以下顺序补齐：
1. 复用现有桥接，扩展只读白名单（先确认不泄露跨教师数据）；
2. 客户端插件继续注册既有 slot，做列表与筛选；
3. 需要主列面板时再评估 `ui-layout` 的面板注册。
