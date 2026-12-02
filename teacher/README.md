# 教师工作台交付块（teacher/）

这一块负责**教师电脑上的那一半**：把 DSH 运行时、产品组合层、本机数据服务、页面插件和
Python 依赖打成一个可分发的 Windows 目录，交给教师或学校 IT 安装。

中心服务器不在这里，见 [`center/`](../center/README.md)；两边怎么拼在一起见
[`PACKAGING.md`](../PACKAGING.md)。

## 这块包含什么

| 路径 | 内容 |
|---|---|
| `packaging/build-teacher.ps1` | 构建脚本：产出 `dist/teacher/` 绿色目录 |
| `packaging/README.md` | 后续接 Tauri / NSIS / Inno 的路径、签名与升级注意 |
| `README.md` | 本文件：安装包内容、教师机布局、依赖与离线安装 |

构建产物 `dist/teacher/` 里是：

| 内容 | 来源 | 作用 |
|---|---|---|
| DSH 运行时 + 组合层 | `packages/composition/`（含 `node_modules`） | 启动器、bundle 补丁、桥接、原生工具、启动守卫 |
| 8 个教学页 + 侧栏 | `packages/client-education/` | 教师看到的界面（本机服务数据的同源入口） |
| 本机数据服务 | `services/workbench/` | 127.0.0.1:8811，课程包、作业、班级、个人库、确认中心、本机审计 |
| 技能目录 | `packages/composition/skills/`（存在才复制） | 学校自定义技能；不存在时跳过并提示，Office 技能来自 DSH 依赖，不受影响 |
| `start.cmd` | 构建脚本生成 | 设置 `EDU_CENTER_URL` 等变量后调用 `node packages\composition\launch.mjs` |
| `install-deps.ps1` | 构建脚本生成 | `npm ci`（按需）+ 建 Python venv + 装本机服务依赖与 python-docx/python-pptx |
| `VERSION` | 构建脚本生成 | 产品版本、钉住的 DSH 版本、bundle/client 版本、构建时间 |

**不含**：模型密钥、教师令牌、任何账号口令、`data/`（教师数据在首次运行时生成）。
安装包里也没有 Tauri 壳；当前版本用控制台 + 浏览器打开 DSH 工作区，壳的方案见
[`packaging/README.md`](packaging/README.md)。

## 一条命令构建

前置条件（构建机）：

- Windows 10/11 x64；
- **Node.js 24.9+**（`packages/composition` 的 `engines.node`）；
- **PowerShell 5.1 或 7**——构建脚本与生成的 `.ps1` 都带 UTF-8 BOM，5.1 与 7 都能正确读取中文；

- 仓库里已经执行过 `npm ci` / `npm install`，即 `packages/composition/node_modules` 存在。

在仓库根执行：

```powershell
powershell -NoProfile -File teacher/packaging/build-teacher.ps1
```

产物：

```
dist/teacher/          约 700–800 MB（随包 node_modules 占大头）
```

脚本会先删除 `dist/teacher/`，再完整重建；任何一步失败都以非 0 退出，并在结尾打印
产物路径、文件数与大小。`dist/` 是构建产物，**不要 `git add`**；根 `.gitignore`
已忽略 `dist/`，发布前仍请确认产物没有混进提交。

### node_modules 策略

构建脚本选择**原样拷贝** `packages/composition/node_modules`，理由是教师机常常没有外网、
也未必有可用的 npm 镜像；原样拷贝能保证 DSH 运行时与 `package-lock.json` 完全一致，离线也能启动。
代价是产物大。若要瘦身，可在构建机上先 `npm ci --omit=dev` 重建再打包；
`install-deps.ps1` 仍保留 `npm ci` 路径，只在 `node_modules` 缺失或显式传 `-ForceNpm` 时执行。
两种方案的取舍已写在 `build-teacher.ps1` 头部注释里。

## 装到教师机上长什么样

推荐装到**当前用户可写**的位置，例如 `%LOCALAPPDATA%\EduHarness`，不要装进
`C:\Program Files`（本机数据写在安装目录的 `data\` 下，Program Files 默认不可写）。

```
EduHarness\
├─ start.cmd                 双击启动（可改里面的 EDU_CENTER_URL）
├─ install-deps.ps1          首次安装依赖
├─ VERSION
├─ packages\
│  ├─ composition\
│  │  ├─ launch.mjs          启动器：登录 → 拉起本机服务 → 启动 DSH
│  │  ├─ bundle\             产品 bundle（人设、关闭的上游行、自有行）
│  │  ├─ bridge\             页面 /edu/api → 本机服务
│  │  ├─ tools\              原生教育工具
│  │  ├─ guard\              启动守卫
│  │  └─ node_modules\       含 @deepseek-ai/dsh 与全部运行时依赖
│  └─ client-education\      8 个教学页与侧栏
├─ services\
│  └─ workbench\             本机数据服务（FastAPI + SQLite）
└─ data\                     首次启动后生成，教师业务数据都在这里
   ├─ dsh-home\              DSH profile、会话、缓存
   ├─ python\                Python venv（install-deps.ps1 建）
   ├─ local\                 本机业务库 edu.db 与文件副本
   └─ workspaces\<账号>\     教师工作区：教案、课件等成品
```

`launch.mjs` 用 `packages/composition` 向上两级定位“产品根”，所以安装目录必须保留
`packages\composition` 与 `services\workbench` 这个层级，不能只复制 `launch.mjs` 一个文件。

数据只落在一个目录（`<安装根>\data`），备份、迁移、卸载都只面对它；
`EDU_DATA_DIR` 只用于“数据要放在别处”的特殊部署。

## 依赖前提（教师机）

| 依赖 | 要求 | 说明 |
|---|---|---|
| Windows | 10/11 x64 | 目前只交付 Windows |
| Node.js | 24.9+ | DSH 运行时；`start.cmd` 会先检查 |
| Python | 3.11+，带 `venv` | 本机服务与 Office 技能；`install-deps.ps1` 会检查 |
| PowerShell | 5.1 或 7 | 仅安装依赖时需要；日常启动用 `start.cmd`，不经过 PowerShell |
| 校内中心 | 可达的 `EDU_CENTER_URL` | 教师账号由中心签发，无注册 |
| 磁盘 | 约 1.5 GB 可用 | 程序约 0.8 GB + 数据与工作区 |
| 端口 | 本机 8811 空闲 | 只监听 127.0.0.1，不对局域网开放 |

不需要管理员权限，不需要预先安装 .NET / Visual C++ 运行库（Node 与 Python 安装包自带所需运行时）。

## 首次安装

1. 把 `dist\teacher\` 解压到目标目录（例如 `%LOCALAPPDATA%\EduHarness`）。
2. 安装 Python 依赖（联网或带离线 wheels）：

   ```powershell
   cd "$env:LOCALAPPDATA\EduHarness"
   powershell -NoProfile -File .\install-deps.ps1
   # 离线：powershell -NoProfile -File .\install-deps.ps1 -WheelDir D:\offline-wheels
   # 指定解释器：加 -BasePython C:\Python311\python.exe
   ```

3. 改 `start.cmd` 里的中心地址（或事先设置系统环境变量 `EDU_CENTER_URL`）：

   ```bat
   if not defined EDU_CENTER_URL set "EDU_CENTER_URL=http://192.168.1.10:8800"
   ```

4. 双击 `start.cmd`，按提示输入学校账号与口令。启动器依次：登录中心 → 拉起本机服务
   → 缓存令牌与身份 → 首次同步配置与事件 → 打开 DSH 工作台。
5. 首次启动会创建 `data\dsh-home\profiles\edu`、`data\python`、`data\local` 与工作区目录。

`EDU_REMEMBER=1`（`start.cmd` 默认）会在 12 小时内复用令牌；公用电脑请删掉这一行。
自动化场景可用 `EDU_TOKEN`，不要把它写进脚本或仓库。

> 首次启动只创建 profile（来源是 DSH 自带的 `web` 模板）。把
> `@edu-harness/bundle-education`、`bridge`、`tools`、`guard`、`client-education`
> 装入 profile 仍沿用仓库的 `scripts/install-bundle.ps1` 流程（需要 pnpm/网络）。
> 这是当前绿色包的已知边界，见下文“已知限制”。

## 离线安装怎么办

- **Node 侧**：安装包已带完整 `node_modules`，无需联网；不要用 `-ForceNpm`。
- **Python 侧**：在一台与教师机**同系统、同 Python 版本**的联网机器上预下载 wheels，
  把目录一起拷过去：

  ```powershell
  python -m pip download -d offline-wheels `
    "fastapi>=0.115" "uvicorn>=0.30" "httpx>=0.27" "tzdata>=2024.1" `
    "python-docx>=1.1" "python-pptx>=0.6"
  ```

  然后执行 `.\install-deps.ps1 -WheelDir <offline-wheels 的绝对路径>`。
- **中心**：教师机仍需能访问校内中心（校内网或 VPN）才能登录；断网时本机数据可用，
  但公共库与模型生成会明确提示不可用。
- **Python 安装包**：教师机需要先有 Python 3.11+；也可用绿色版 Python 并通过
  `-BasePython` 指到它的 `python.exe`。

## 编码说明

构建脚本 `build-teacher.ps1` 与生成的 `install-deps.ps1` 都保存为 **UTF-8 带 BOM**：
Windows PowerShell 5.1 会把无 BOM 的 UTF-8 当成系统 ANSI 代码页（简体中文系统是 GBK），
中文提示会变乱码甚至解析失败；带 BOM 后 5.1 与 PowerShell 7 都能正确读取。

- 构建机与教师机都可以直接用系统自带的 `powershell`（5.1），不需要额外装 PowerShell 7；
- 日常启动不依赖 PowerShell，`start.cmd` 直接调用 Node；
- `start.cmd` 与 `VERSION` 保持无 BOM：前者靠 `chcp 65001` 切 UTF-8，加 BOM 反而会让
  `cmd` 把首行当命令执行；后者只被脚本按 UTF-8 读取。

## 升级与卸载

- **升级**：用新版本 `dist\teacher` 覆盖程序文件（`packages\`、`services\`、脚本、`VERSION`），
  保留 `data\`；先备份 `data\local` 与教师工作区。数据库迁移在下次启动时执行。
- **回滚**：保留上一版程序目录；回滚程序文件后，如果新版本已经迁移过数据库，
  需要用升级前的 `data\local` 备份一起回滚（SQLite 迁移不保证向后兼容）。
- **卸载**：删除安装目录即可。系统不远程擦除教师数据（ADR-0013 D8）；
  离职交接按学校书面约定处理。
- 类 Windows 安装器（Inno/NSIS/Tauri）必须把 `data\` 标记为“用户数据，不随卸载删除”。

## 已知限制

- Tauri 壳未实现：当前是控制台 + 浏览器，没有托盘、单实例与自动更新；
- 绿色包不包含预装好的 DSH profile：首次启动创建 profile 后，还需按
  `scripts/install-bundle.ps1` 的流程把产品 bundle 与页面包装入 profile（需要 pnpm/网络）；
- 没有代码签名与 Windows 安装器，SmartScreen 可能提示未知发布者；
- 换机不自动恢复课程包与作业：本机库是唯一副本（ADR-0013 D8）。

安装器与签名的下一步见 [`packaging/README.md`](packaging/README.md)。
