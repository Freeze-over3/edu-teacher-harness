# client-education · 教师端界面插件

侧栏底部的一个只读面板：点「云端」显示待办与未来三天的课表。

## 结构

| 文件 | 作用 |
|---|---|
| `index.js` | Host 半：空实现（插件是浏览器专用的，Host 只需能解析到包） |
| `lib/client.js` | 浏览器半：手写的 DSH 客户端包，注册到 `sidebar.footer.action` |
| `package.json` | `dsh.client.platform = web`，`./client` 指向上面的 bundle |

数据来自 `/edu/api/*`——Host 侧桥接（`packages/composition/bridge`）用教师令牌转发，
**令牌不会进入页面**。面板只读，不提供编辑能力。

## 为什么是手写 bundle

DSH 的客户端包不是普通 ESM，而是：

```js
window.__ModuleLoader__.load({ id: "<包名>", factory: (require) => { ... exports.apply ... } })
```

上游仓库用 tsdown 生成它；本产品只有一个面板，直接手写这个工厂函数即可，
不引入前端构建链。格式与 `@deepseek-ai/dsh-client-ui-*` 的产物一致。

## 校验

```powershell
node scripts\check-client-bundle.mjs
```

用桩 React 执行 factory，断言：模块 id 正确、导出 `apply`/`inject`、注册到
`sidebar.footer.action`（id `edu-cloud`）、样式已注入。

## 约束

- 只读；不缓存权威数据；
- 只依赖 `react` 与既有 slot，不 import 上游 `src`；
- 页面数量上限 3 个——每多一个页面，就多一份升级时的 slot/props 适配成本；
- 主列页面（课表网格、错因排序）不做，理由见 `docs/adr/0005`。
