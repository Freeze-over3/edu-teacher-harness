# @edu-harness/bundle-education

教师端 harness 的**分发单位**：一个 `dsh.bundle` 包，装进 profile 后与上游
`dsh-base`、`dsh-web-app` 一起构成产品组合。

开发期可以继续用 `--patch` 覆盖（`EDU_DEV_PATCH=1`），但产品与交付必须走 bundle：
否则"产品组合"只存在于某个人的命令行参数里。

## 内容

| 层 | 作用 |
|---|---|
| `system-prompt` 覆盖 | 教师端人设与产出要求 |
| 5 个上游行关闭 | 会话日志上传、插件清单上传、会话日志开关、产品遥测两份 |
| 官方账号/模型页关闭 | 账号由校内中心签发，模型由中心配置，教师端不出现这两类入口 |
| 自有行插入 | `edu-tools`（原生工具）、`edu-bridge`（页面入口）、`edu-cloud`（客户端页面）、`skill-office`、`edu-guard` |
| 目录选择替换 | shipped 的 `-auto` 换成浏览式后端，页面内选目录 |

## 安装到 profile

```powershell
$env:DSH_HOME = "<repo>/packages/composition/.dsh-home"
node node_modules\@deepseek-ai\dsh\lib\bin.js plugin --profile edu add "file:<repo>/packages/composition/bundle"
```

然后把包名加入 `$DSH_HOME/profiles/edu/package.json` 的 `dsh.profile.bundles`：

```json
{ "dsh": { "profile": { "bundles": ["@deepseek-ai/dsh-base", "@deepseek-ai/dsh-web-app", "@edu-harness/bundle-education"] } } }
```

`dsh plugin` 只负责用 pnpm 安装包，**改 bundles 列表是 profile 的声明**；产品安装流程会在
初始化 profile 时写入这一行。

> 改完 `cordis.patch.yml` 必须重跑一次 `scripts/install-bundle.ps1`：profile 里是 pnpm 拷贝而不是软链，
> 不重装就还是旧补丁（开发时会误以为改动没生效）。

## 升级注意

- `engines.dsh` 与 `peerDependencies` 都钉精确版本：DSH 一升，bundle 必须跟着改版本并重测；
- 上游新增默认开启行时要显式关闭（见 `docs/upgrade-checklist.md` 第 2 节）。
