# 教师工作台桌面壳（Tauri）

只做窗口：加载 DSH 的 Web 工作区，不实现第二套 UI、不做审批、不碰数据（ADR-0013 D2）。
业务页面、工具、审批与数据全部在 DSH 与本机服务里。

## 结构

```
apps/desktop/
  package.json          # 只声明 @tauri-apps/cli（打包/开发命令）
  web/index.html        # 占位前端（实际加载外部 URL）
  src-tauri/
    Cargo.toml
    build.rs
    tauri.conf.json      # productName / identifier / 无内嵌前端资源
    capabilities/default.json
    src/main.rs          # 读 EDU_WEB_URL，建窗口
```

## 运行

```powershell
# 1) 先按 teacher/README.md 的流程启动 DSH（会打印工作台地址）
node packages/composition/launch.mjs --no-open
# 2) 再启动桌面壳，地址用启动器打印的那个
$env:EDU_WEB_URL = "http://127.0.0.1:3080/?token=..."
cd apps\desktop
npm install          # 只需一次，装 @tauri-apps/cli
npm run dev
```

不设 `EDU_WEB_URL` 时默认 `http://127.0.0.1:3080/`（开发期端口）。

## 构建（Windows 安装包）

```powershell
cd apps\desktop
npm install
npm run build        # 产物在 src-tauri\target\release\bundle\
```

依赖：

- Rust 工具链（`rustup` + MSVC target）；本仓库开发机已验证 `rustc 1.99.1`；
- Visual Studio Build Tools 的 C++ 生成工具（提供 `link.exe`）；
- WebView2 运行时（Windows 11 自带；Win10 需装 Evergreen Runtime）；
- 打包 Windows 安装器需要 Tauri 的 NSIS/WiX（`npm run build` 会自动下载）。

## 尚未做

- 壳没有自己拉起 DSH：目前由 `start.cmd` / 启动器先跑，再开壳。下一步是在 `setup()` 里
  用 `std::process::Command` 启动 `node packages/composition/launch.mjs --no-open`，
  读它的 stdout 拿到带 token 的 URL 再导航；退出时结束子进程。
- 托盘、单实例、自动更新未接（Tauri 插件）；
- 安装包内还没把 `dist/teacher` 作为资源合进去；`npm run build` 已能产出 NSIS 安装包（`src-tauri/target/release/bundle/nsis/`）。
