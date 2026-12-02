# 教师工作台打包后续：从绿色目录到安装器

本文件说明 `build-teacher.ps1` 产出 `dist/teacher/` 之后，如何接上 Windows 安装器、
代码签名与自动更新。**当前仓库没有 Rust 工具链，也没有安装器工程**；这里给的是推荐路径和
必须提前定下来的约束，不是已经实现的代码。

## 现状

```
teacher/packaging/build-teacher.ps1   →   dist/teacher/（绿色目录，可 zip 分发）
```

绿色目录已经能交付：解压 → `install-deps.ps1` → `start.cmd`。它没有开始菜单项、
没有卸载器、没有签名、没有自动更新。下一步是在不改业务代码的前提下，把它包进安装器。

## 选型

| 方案 | 需要什么 | 适合 | 代价 |
|---|---|---|---|
| **Inno Setup**（推荐先做） | 只需 Windows + Inno；不需要 Rust | 绿色目录直接封装、按用户安装、卸载保留数据 | 界面/升级逻辑要自己写；没有内置增量更新 |
| **NSIS** | `makensis` | 需要更细的安装页、按机器安装、企业分发 | 脚本维护成本高；中文编码要显式处理 |
| **Tauri**（目标形态） | Rust 工具链（`rustup`、`cargo`）、WebView2 | 窗口、托盘、单实例、自动更新、壳层登录 | 壳与运行时版本必须一起发；更新签名密钥要管起来 |

建议顺序：**先 Inno 出可签名的安装包**（本阶段就能做），等 Tauri 壳开始实现后，再把
Inno 的 `[Files]` 内容作为 Tauri 的 `resources` 迁过去。不要同时维护两套自动更新。

## Inno Setup 路径

`dist/teacher` 里所有文件原样收进 `{app}`；数据目录保持在 `{app}\data`（按用户安装时
`{localappdata}\EduHarness` 可写）。关键约束：

```iss
; 仅示意，不是完整工程；真实 AppId 用 GUID，发布后不能改。
#define AppVersion "0.1.0"  ; 发布脚本从 dist\teacher\VERSION 读取后注入，避免手改两处
[Setup]
AppId={{8E4E2B7A-...-...}}
AppName=教师工作台
AppVersion=0.1.0
DefaultDirName={localappdata}\EduHarness
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputBaseFilename=edu-harness-teacher-0.1.0
Compression=lzma2
SolidCompression=yes
SignTool=signtool

[Files]
Source: "dist\teacher\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
; 用户数据不打包，也不在卸载时删除
[UninstallDelete]
; 不要写 Type: filesandordirs; Name: "{app}\data"

[Run]
Filename: "{app}\start.cmd"; Description: "启动教师工作台"; Flags: postinstall nowait skipifsilent
```

要点：

- `AppId` 一旦发布不能改，否则升级会变成“另装一个”；
- `PrivilegesRequired=lowest` + `{localappdata}` 避免管理员权限，也避免数据写不进
  `Program Files`；
- `install-deps.ps1` 需要网络或离线 wheels，**不要**在 `[Run]` 里默认静默执行；
  让 IT 在部署脚本里先跑，或首次启动时提示；
- 卸载默认删 `{app}`，必须显式保护 `{app}\data`；
- 安装前检测 `start.cmd` / `node.exe` 是否在运行，避免覆盖正在使用的文件。

## NSIS 路径

适合需要“按机器安装 / 统一部署”的学校：

- `RequestExecutionLevel user`（按用户）或 `admin`（按机器）；
- 用 `File /r "dist\teacher\*.*"` 收文件；
- 卸载段只删程序文件，保留 `$INSTDIR\data`；
- 中文界面需要 `Unicode true`，脚本文件用 UTF-8（NSIS 3 支持）；
- 升级用同一个 `InstallDir` 与注册表卸载键；安装前 `nsExec` 检查进程；
- 同样要接 Authenticode 签名。

## Tauri 路径

Tauri 只做窗口、托盘、单实例、更新分发，**不放业务逻辑**（与 `docs/architecture.md` 一致）。

1. 安装 Rust：`rustup default stable`，确认 `cargo --version`；
2. `src-tauri/tauri.conf.json` 的 `bundle.resources` 指向 `dist/teacher` 的内容；
3. Node 运行时二选一：
   - 要求教师机预装 Node 24（与当前依赖前提一致）；
   - 或把 `node.exe` 作为 sidecar 一起打包（体积增大，升级时随壳更新）。
4. 壳启动时设置 `EDU_CENTER_URL`、`EDU_TOKEN` 等环境变量，再拉起
   `node packages/composition/launch.mjs`；不要复制启动器逻辑；
5. 单实例与托盘用 Tauri 插件实现；关闭窗口时决定“最小化到托盘”还是“退出并收掉本机服务”；
6. 更新用 Tauri Updater（NSIS/MSI 目标），**不要**再叠一层 Inno 自动更新。

版本约束（ADR-0013 D9）：

- 壳版本 = 产品版本 = `@edu-harness/bundle-education` 版本（当前 `0.1.0`）；
- DSH 运行时钉在精确版本（当前 `0.2.2-rc.1`），与壳、bundle 在同一次发布中绑定；
- 不允许只升壳、只升 DSH 或只升 bundle；`build-teacher.ps1` 会校验
  composition 与 bundle 的版本及 `engines.dsh` 一致，不一致直接失败。

## 代码签名

- 用 **Authenticode** 证书（OV 或 EV）签安装器和主程序；EV 证书对 SmartScreen 信誉更友好；
- 签名必须带时间戳（`/tr` + `/td sha256`），否则证书过期后旧安装包失效；
- `signtool sign /fd sha256 /tr http://timestamp.digicert.com /td sha256 <file>`；
- 需要签的对象：安装器、Tauri 主 exe；如果 sidecar 自带 `node.exe`，也一起签；
- 证书私钥只放在构建机的证书存储或 CI secret 中，**不进仓库、不进产物**；
- 发布前用 `Get-AuthenticodeSignature` 验证 `Status=Valid`。

## 升级与回滚

- 安装器必须能识别旧版本并原地升级；升级前检查进程、备份 `data\local` 与工作区；
- 数据库迁移在启动时自动执行，**旧版本不保证能读新库**；回滚要连同升级前的数据备份一起回滚；
- 保留上一个安装包与对应版本的 `VERSION`，出问题能退回；
- 自动更新只下载“完整安装包”，不做增量补丁（SQLite 与 node_modules 不适合二进制 diff）；
- 更新源只走学校内网/私有源，不接公网 CDN。

## 发布前检查清单

- [ ] 干净 Windows 10/11 虚拟机，非管理员账号，解压 → 安装 → 首次登录成功；
- [ ] 离线环境（无外网）用 `-WheelDir` 安装 Python 依赖，能启动本机服务；
- [ ] `VERSION` 里的产品版本、DSH 版本、bundle 版本与实际依赖一致；
- [ ] 安装器签名有效，SmartScreen 不报未知发布者；
- [ ] 卸载后 `data\` 仍在；覆盖安装不会删教师数据；
- [ ] 升级失败时能按文档回滚，且备份可恢复；
- [ ] 不把 `dist/`、证书、令牌、`data/` 带进 git。

## 编码与脚本约定

- `build-teacher.ps1` 与生成的 `install-deps.ps1` 都是 **UTF-8 带 BOM**，Windows PowerShell 5.1 与 PowerShell 7 都能直接执行；
- 生成的 `start.cmd` 用 CRLF + `chcp 65001`，中文路径与输出不乱码；
- Inno 的 `.iss` 与 NSIS 的 `.nsi` 也建议 UTF-8；NSIS 需 `Unicode true`。
