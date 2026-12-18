# 教师工作台安装包构建脚本（Windows / PowerShell 7+）
#
# 本文件是 UTF-8 带 BOM：Windows PowerShell 5.1 与 pwsh 7 都能正确解析中文，
# 实测 5.1 可直接运行，不需要 PowerShell 7。
#
# 产物：<仓库根>\dist\teacher\  —— 绿色目录，可直接压缩成 zip 交给教师或 IT。
# 产物布局与 packages\composition\launch.mjs 的假设一致：
#   安装根\
#     packages\composition\   （launch.mjs、bundle、bridge、tools、guard、node_modules）
#     packages\client-education\
#     services\workbench\
#     start.cmd / install-deps.ps1 / VERSION
# launch.mjs 用 composition 目录向上两级定位产品根，因此不能改动这个层级。
#
# node_modules 策略（二选一，这里选“原样拷贝”）：
#   - 原样拷贝 packages\composition\node_modules，保证教师机离线也能启动，且 DSH
#     版本与 package-lock.json 完全一致；代价是产物约 700+ MB。
#   - 备选方案是在构建机上用 `npm ci --omit=dev` 重建 node_modules，可减小体积，
#     但教师机首次安装必须能访问 npm registry。install-deps.ps1 保留了 npm ci 路径，
#     仅在 node_modules 缺失或显式传 -ForceNpm 时使用。
#
# 脚本只做文件操作：不执行 npm install、pip install、docker，也不联网。
# 重复执行会先删除 dist\teacher，再完整重建；任何一步失败都以非 0 退出。

[CmdletBinding()]
param(
    [string]$CenterUrl = 'http://47.103.32.230:8800',
    [switch]$SyncOnly
)

$ErrorActionPreference = 'Stop'

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$teacherDir = Split-Path -Parent $scriptDir
$root = Split-Path -Parent $teacherDir
$distRoot = Join-Path $root 'dist'
$dist = Join-Path $distRoot 'teacher'

function Write-Step {
    param([string]$Message)
    Write-Host ''
    Write-Host "==> $Message" -ForegroundColor Cyan
}

function Fail {
    param([string]$Message)
    throw $Message
}

function Assert-Path {
    param([string]$Path, [string]$Label)
    if (-not (Test-Path -LiteralPath $Path)) {
        Fail "缺少$Label：$Path"
    }
}

function Write-Utf8NoBom {
    param([string]$Path, [string]$Content)
    $encoding = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($Path, $Content, $encoding)
}

# 生成的 .ps1 必须带 BOM：教师机默认是 Windows PowerShell 5.1，它把无 BOM 的 UTF-8
# 按系统 ANSI（简体中文是 GBK）解码，中文提示会变乱码甚至语法错误。带 BOM 后 5.1 与
# PowerShell 7 都能正确读取。
function Write-Utf8Bom {
    param([string]$Path, [string]$Content)
    $encoding = New-Object System.Text.UTF8Encoding($true)
    [System.IO.File]::WriteAllText($Path, $Content, $encoding)
}

# robocopy 的 0-7 都是成功（1=复制了文件，2=有额外文件，3=两者都有）。
function Invoke-Robocopy {
    param(
        [string]$Source,
        [string]$Destination,
        [string[]]$ExcludeDirs = @(),
        [string[]]$ExcludeFiles = @()
    )
    $arguments = @(
        $Source,
        $Destination,
        '/E',
        '/COPY:DAT',
        '/DCOPY:DAT',
        '/R:2',
        '/W:2',
        '/NFL',
        '/NDL',
        '/NJH',
        '/NJS',
        '/NP'
    )
    foreach ($dir in $ExcludeDirs) {
        $arguments += '/XD'
        $arguments += $dir
    }
    foreach ($file in $ExcludeFiles) {
        $arguments += '/XF'
        $arguments += $file
    }
    & robocopy @arguments | Out-Null
    $code = $LASTEXITCODE
    if ($code -ge 8) {
        Fail "复制失败（robocopy 退出码 $code）：$Source -> $Destination"
    }
    # 不让 robocopy 的成功码污染后续原生命令的 $LASTEXITCODE。
    $global:LASTEXITCODE = 0
}

# 清掉 Python 测试/字节码缓存；只处理缓存目录，不动业务数据。
function Remove-CacheArtifacts {
    param([string]$Path)
    Get-ChildItem -LiteralPath $Path -Recurse -Force -Directory -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -eq '__pycache__' -or $_.Name -eq '.pytest_cache' } |
        Sort-Object { $_.FullName.Length } -Descending |
        ForEach-Object {
            Remove-Item -LiteralPath $_.FullName -Recurse -Force -ErrorAction SilentlyContinue
        }
    Get-ChildItem -LiteralPath $Path -Recurse -Force -File -Filter '*.pyc' -ErrorAction SilentlyContinue |
        ForEach-Object {
            Remove-Item -LiteralPath $_.FullName -Force -ErrorAction SilentlyContinue
        }
}

function New-StartCmd {
    param([string]$Path)
    # 注意：.cmd 必须用 CRLF；内容为 UTF-8（无 BOM），开头 chcp 65001 切到 UTF-8。
    $lines = @(
        '@echo off',
        'chcp 65001 >nul',
        'setlocal',
        'title 明思未来',
        'cd /d "%~dp0"',
        '',
        'rem ============================================================',
        'rem 校内中心地址：默认是团队测试中心；学校部署时改成学校地址（不要带结尾斜杠）。',
        "rem 构建时也可以用 -CenterUrl 覆盖，或事先设置系统环境变量 EDU_CENTER_URL。",
        'rem ============================================================',
        ('if not defined EDU_CENTER_URL set "EDU_CENTER_URL=' + $CenterUrl.TrimEnd('/') + '"'),
        '',
        'rem 12 小时内复用令牌，避免每次启动都输口令；公用电脑请删掉这一行。',
        'if not defined EDU_REMEMBER set "EDU_REMEMBER=1"',
        '',
        'rem 本机服务端口（只监听 127.0.0.1）。',
        'if not defined EDU_LOCAL_PORT set "EDU_LOCAL_PORT=8811"',
        '',
        'rem 保证 Python 与 Node 输出 UTF-8，中文路径不乱码。',
        'set "PYTHONUTF8=1"',
        'set "PYTHONIOENCODING=utf-8"',
        '',
        'where node >nul 2>nul',
        'if errorlevel 1 (',
        '  echo [错误] 未找到 Node.js，请先安装 Node 24.9 或更高版本。',
        '  pause',
        '  exit /b 1',
        ')',
        '',
        'if not exist "packages\composition\launch.mjs" (',
        '  echo [错误] 安装目录不完整：缺少 packages\composition\launch.mjs',
        '  pause',
        '  exit /b 1',
        ')',
        '',
        'if not exist "packages\composition\node_modules\@deepseek-ai\dsh\lib\bin.js" (',
        '  echo [错误] 未找到 DSH 运行时。请先运行 install-deps.ps1，或重新解压完整安装包。',
        '  pause',
        '  exit /b 1',
        ')',
        '',
        'if not defined EDU_UI set "EDU_UI=1"
if not defined EDU_LOGIN_URL set "EDU_LOGIN_URL=http://127.0.0.1:8812/"
if exist "shell\教师工作台.exe" start "" "shell\教师工作台.exe"',
    'node "packages\composition\launch.mjs" %*',
        'set "EXIT_CODE=%ERRORLEVEL%"',
        '',
        'if not "%EXIT_CODE%"=="0" (',
        '  echo.',
        '  echo [错误] 启动器退出，代码 %EXIT_CODE%。请查看上方输出。',
        '  pause',
        ')',
        'exit /b %EXIT_CODE%'
    )
    Write-Utf8NoBom -Path $Path -Content (($lines -join "`r`n") + "`r`n")
}

function New-InstallDepsPs1 {
    param([string]$Path)
    # 单引号 here-string：里面的 $ 与反引号原样写入生成脚本。
    $content = @'
# 教师工作台依赖安装脚本（由 teacher/packaging/build-teacher.ps1 生成）。
#
# 需要 PowerShell 7（pwsh）：本文件是 UTF-8 无 BOM，Windows PowerShell 5.1 会按
# 系统 ANSI 代码页解析中文，可能乱码甚至语法错误。
#
# 做三件事：
#   1. 检查 Node 版本；node_modules 缺失或传 -ForceNpm 时执行 npm ci；
#   2. 在 <安装根>\data\python 建 venv（与 launch.mjs 使用同一个位置和 .ready 标记）；
#   3. 安装本机服务依赖与 python-docx / python-pptx（Office 技能需要）。
#
# 离线安装：
#   - node_modules 已随包附带，正常情况下不会联网；
#   - Python 依赖可事先用 pip download 下载到 wheel 目录，再执行
#     .\install-deps.ps1 -WheelDir D:\offline-wheels
#   - 指定解释器：.\install-deps.ps1 -BasePython C:\Python311\python.exe
#
# 本脚本只安装依赖，不启动服务、不改系统设置。所有失败都会抛出并以非 0 退出。

[CmdletBinding()]
param(
    [string]$WheelDir = '',
    [string]$BasePython = '',
    [switch]$ForceNpm
)

$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$composition = Join-Path $root 'packages\composition'
$dataDir = Join-Path $root 'data'
$venvDir = Join-Path $dataDir 'python'
$venvPython = Join-Path $venvDir 'Scripts\python.exe'

function Fail {
    param([string]$Message)
    throw $Message
}

if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    Fail '未找到 Node.js。请安装 Node 24.9 或更高版本，并确保 node 在 PATH 中。'
}

$nodeVersionText = (& node --version).Trim()
$nodeVersion = [version]($nodeVersionText.TrimStart('v'))
if ($nodeVersion -lt [version]'24.9.0') {
    Fail "Node.js 版本过低：$nodeVersionText；需要 24.9 或更高版本。"
}
Write-Host "Node.js：$nodeVersionText"

$dshBin = Join-Path $composition 'node_modules\@deepseek-ai\dsh\lib\bin.js'
if ($ForceNpm -or -not (Test-Path -LiteralPath $dshBin)) {
    if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
        Fail '未找到 npm，无法执行 npm ci。'
    }
    Write-Host '正在重建 node_modules（npm ci --omit=dev，需要网络或可用的 npm 镜像）...'
    Push-Location $composition
    try {
        & npm ci --omit=dev --no-audit --no-fund
        if ($LASTEXITCODE -ne 0) {
            Fail 'npm ci 失败。离线环境请保留安装包自带的 node_modules，不要使用 -ForceNpm。'
        }
    }
    finally {
        Pop-Location
    }
}
else {
    Write-Host 'node_modules 已随安装包附带（含 @deepseek-ai/dsh），跳过 npm ci。'
}

# 选一个 >= 3.11 的 Python。优先参数，其次 EDU_BASE_PYTHON，最后 PATH 里的 python/python3/py -3。
$candidates = @()
if ($BasePython) {
    $candidates += [pscustomobject]@{ Exe = $BasePython; Args = @() }
}
elseif ($env:EDU_BASE_PYTHON) {
    $candidates += [pscustomobject]@{ Exe = $env:EDU_BASE_PYTHON; Args = @() }
}
else {
    foreach ($name in @('python', 'python3')) {
        $command = Get-Command $name -ErrorAction SilentlyContinue
        if ($command) {
            $candidates += [pscustomobject]@{ Exe = $command.Source; Args = @() }
        }
    }
    $pyLauncher = Get-Command py -ErrorAction SilentlyContinue
    if ($pyLauncher) {
        $candidates += [pscustomobject]@{ Exe = $pyLauncher.Source; Args = @('-3') }
    }
}

$python = $null
foreach ($candidate in $candidates) {
    $probeArgs = @($candidate.Args) + @(
        '-c',
        'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)'
    )
    & $candidate.Exe @probeArgs 2>$null
    if ($LASTEXITCODE -eq 0) {
        $python = $candidate
        break
    }
}

if (-not $python) {
    Fail '未找到 Python 3.11+。请安装 Python 3.11 或更高版本，或用 -BasePython 指定解释器路径。'
}

$versionArgs = @($python.Args) + @('-c', 'import sys; print(sys.version.split()[0])')
$pythonVersion = (& $python.Exe @versionArgs).Trim()
Write-Host "Python：$($python.Exe) $pythonVersion"

if (-not (Test-Path -LiteralPath $venvPython)) {
    Write-Host "创建 Python venv：$venvDir"
    New-Item -ItemType Directory -Force -Path $dataDir | Out-Null
    $venvArgs = @($python.Args) + @('-m', 'venv', $venvDir)
    & $python.Exe @venvArgs
    if ($LASTEXITCODE -ne 0) {
        Fail "创建 venv 失败：$venvDir。请确认 Python 带有 venv 模块。"
    }
}
else {
    Write-Host "复用已有 Python venv：$venvDir"
}

$pip = Join-Path $venvDir 'Scripts\pip.exe'
if (-not (Test-Path -LiteralPath $pip)) {
    Fail "venv 不完整（缺少 pip）：$pip。请删除 $venvDir 后重试。"
}

# 与 services/workbench/pyproject.toml 的依赖一致；本机服务以工作目录方式启动，
# 因此这里只装依赖，不做 pip install -e services\workbench（避免引入构建后端依赖）。
$packages = @(
    'fastapi>=0.115',
    'uvicorn>=0.30',
    'httpx>=0.27',
    'tzdata>=2024.1',
    'python-docx>=1.1',
    'python-pptx>=0.6.23',
    'pymupdf>=1.24',
    'openpyxl>=3.1',
    'qrcode[pil]>=7.4',
    'Pillow>=10.1'
)

$pipArgs = @('install', '--disable-pip-version-check')
if ($WheelDir) {
    if (-not (Test-Path -LiteralPath $WheelDir)) {
        Fail "wheel 目录不存在：$WheelDir"
    }
    $resolvedWheelDir = (Resolve-Path -LiteralPath $WheelDir).Path
    Write-Host "离线模式：只从 $resolvedWheelDir 安装"
    $pipArgs += @('--no-index', '--find-links', $resolvedWheelDir)
}
else {
    Write-Host '从当前 pip 配置的索引安装（离线环境请使用 -WheelDir）...'
}
$pipArgs += $packages

Write-Host '安装 Python 依赖：fastapi / uvicorn / httpx / tzdata / python-docx / python-pptx / pymupdf / openpyxl / qrcode / Pillow'
& $pip @pipArgs
if ($LASTEXITCODE -ne 0) {
    Fail 'pip 安装失败。离线环境请用 -WheelDir 指向与目标机同系统、同 Python 版本下载的 wheels。'
}

$probe = Start-Process -FilePath $venvPython -ArgumentList '-c "import fastapi, uvicorn, httpx, docx, pptx, fitz, openpyxl, qrcode, PIL.Image"' -Wait -PassThru -WindowStyle Hidden
if ($probe.ExitCode -ne 0) {
    Fail '依赖自检失败：无法导入 fastapi/uvicorn/httpx/docx/pptx/fitz/openpyxl/qrcode/PIL.Image。'
}

# 与 launch.mjs 的约定：存在 .ready 就跳过自动重建/安装。
$encoding = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText((Join-Path $venvDir '.ready'), (Get-Date).ToString('o'), $encoding)

Write-Host ''
Write-Host '依赖安装完成。'
Write-Host "Python：$venvPython"
Write-Host '下一步：'
Write-Host '  1. 如学校使用独立校内中心，编辑 start.cmd 改 EDU_CENTER_URL；'
Write-Host '  2. 双击 start.cmd，用学校账号登录。'
'@
    Write-Utf8Bom -Path $Path -Content $content
}

function New-VersionFile {
    param([string]$Path)
    $compositionPkg = Get-Content -LiteralPath (Join-Path $composition 'package.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $bundlePkg = Get-Content -LiteralPath (Join-Path $bundleDir 'package.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $clientPkg = Get-Content -LiteralPath (Join-Path $clientDir 'package.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $dshVersion = $compositionPkg.dependencies.'@deepseek-ai/dsh'
    if (-not $dshVersion) {
        Fail 'packages\composition\package.json 里没有 dependencies."@deepseek-ai/dsh"。'
    }
    # ADR-0013 D9：壳 / 产品 bundle 同一个产品版本；DSH 运行时钉在精确版本上，
    # 三者一起发布，不允许只升其中一个。这里做一次构建期一致性检查。
    if ($bundlePkg.version -ne $compositionPkg.version) {
        Fail "版本不一致：composition=$($compositionPkg.version)，bundle=$($bundlePkg.version)。请按 ADR-0013 D9 同步后再打包。"
    }
    if ($bundlePkg.engines.dsh -ne $dshVersion) {
        Fail "DSH 版本不一致：composition 依赖 $dshVersion，bundle.engines.dsh 为 $($bundlePkg.engines.dsh)。"
    }
    $lines = @(
        'product=教师工作台（Edu Harness）',
        "version=$($compositionPkg.version)",
        "dsh=$dshVersion",
        "bundle=$($bundlePkg.version)",
        "client=$($clientPkg.version)",
        "node_min=$($compositionPkg.engines.node.TrimStart('>='))",
        "built_at=$((Get-Date).ToString('yyyy-MM-ddTHH:mm:ssK'))",
        'layout=teacher-1'
    )
    Write-Utf8NoBom -Path $Path -Content (($lines -join "`n") + "`n")
}

if ($SyncOnly) {
    Write-Step '同步源代码到 dist\teacher'
    if (-not (Test-Path -LiteralPath $dist)) {
        Fail 'dist\teacher 不存在，请先执行完整打包：powershell -NoProfile -File teacher\packaging\build-teacher.ps1'
    }
    & node (Join-Path $root 'scripts\sync-dist.mjs')
    if ($LASTEXITCODE -ne 0) { Fail '同步 dist\teacher 失败。' }
    Write-Host '同步完成。' -ForegroundColor Green
    exit 0
}

try {
    Write-Step '检查构建输入'
    $composition = Join-Path $root 'packages\composition'
    $bundleDir = Join-Path $composition 'bundle'
    $clientDir = Join-Path $root 'packages\client-education'
    $workbenchDir = Join-Path $root 'services\workbench'

    Assert-Path $composition '组合层目录 packages\composition'
    Assert-Path (Join-Path $composition 'launch.mjs') '启动器 launch.mjs'
    Assert-Path (Join-Path $composition 'package.json') '组合层 package.json'
    Assert-Path (Join-Path $composition 'package-lock.json') '组合层 package-lock.json'
    Assert-Path $bundleDir '产品 bundle 目录 packages\composition\bundle'
    Assert-Path $clientDir '教师端界面包 packages\client-education'
    Assert-Path $workbenchDir '本机服务 services\workbench'

    $dshBin = Join-Path $composition 'node_modules\@deepseek-ai\dsh\lib\bin.js'
    if (-not (Test-Path -LiteralPath $dshBin)) {
        Fail "缺少 DSH 运行时：$dshBin。请先在 packages\composition 执行 npm ci（构建机需要，教师机不需要）。"
    }

    Write-Step '应用依赖补丁（侧栏宽度，幂等）'
    & node (Join-Path $root 'scripts\patch-branding.mjs')
if ($LASTEXITCODE -ne 0) { Fail 'scripts\patch-branding.mjs 失败' }
& node (Join-Path $root 'scripts\patch-ui-layout.mjs')
    if ($LASTEXITCODE -ne 0) {
        Fail 'scripts\patch-ui-layout.mjs 失败：请核对 dsh-client-ui-layout 版本是否变化。'
    }

    Write-Step '清理旧产物'
    # 教师数据备份：只保 sessions/storages/workspaces/local，不保 profile（插件要随包更新）。
    $dataBackup = Join-Path $distRoot 'teacher-data-backup'
    # 只有本次确实拿到了可用的教师数据库才重建备份；上次构建失败留下的备份要保留，避免把数据清空。
    $liveDb = Join-Path (Join-Path $dist 'data') 'local\edu.db'
    if ((Test-Path -LiteralPath $liveDb) -and ((Get-Item -LiteralPath $liveDb).Length -gt 0)) {
        if (Test-Path -LiteralPath $dataBackup) { Remove-Item -LiteralPath $dataBackup -Recurse -Force }
    }
    foreach ($name in @('sessions', 'storages', 'workspaces', 'local', 'documents')) {
        $source = Join-Path $dist (Join-Path 'data' $name)
        if (Test-Path -LiteralPath $source) {
            New-Item -ItemType Directory -Force -Path $dataBackup | Out-Null
            Invoke-Robocopy -Source $source -Destination (Join-Path $dataBackup $name)
        }
    }
    if ((Split-Path -Leaf $dist) -ne 'teacher') {
        Fail "拒绝清理非 teacher 目录：$dist"
    }
    if (Test-Path -LiteralPath $dist) {
        Remove-Item -LiteralPath $dist -Recurse -Force
    }
    New-Item -ItemType Directory -Force -Path $dist | Out-Null
    New-Item -ItemType Directory -Force -Path (Join-Path $dist 'packages') | Out-Null
    New-Item -ItemType Directory -Force -Path (Join-Path $dist 'services') | Out-Null

    Write-Step '复制组合层（含随包 node_modules）'
    $skillsSource = Join-Path $composition 'skills'
    $excludeDirs = @()
    if (Test-Path -LiteralPath $skillsSource) {
        # 技能目录单独复制，便于在日志里明确统计；从组合层整树复制中排除，避免复制两次。
        $excludeDirs += $skillsSource
    }
    Invoke-Robocopy -Source $composition -Destination (Join-Path $dist 'packages\composition') `
        -ExcludeDirs $excludeDirs `
        -ExcludeFiles @('.teacher-token', 'dump.err.txt', 'dump.out.txt')

    Write-Step '复制教师端界面包'
    Invoke-Robocopy -Source $clientDir -Destination (Join-Path $dist 'packages\client-education') `
        -ExcludeDirs @((Join-Path $clientDir 'node_modules')) `
        -ExcludeFiles @('.teacher-token')

    Write-Step '复制本机服务（排除 .venv / __pycache__ / data）'
    Invoke-Robocopy -Source $workbenchDir -Destination (Join-Path $dist 'services\workbench') `
        -ExcludeDirs @(
            (Join-Path $workbenchDir '.venv'),
            (Join-Path $workbenchDir '__pycache__'),
            (Join-Path $workbenchDir '.pytest_cache'),
            (Join-Path $workbenchDir 'data')
        )
    Remove-CacheArtifacts -Path (Join-Path $dist 'services\workbench')

    Write-Step '复制技能目录'
    if (Test-Path -LiteralPath $skillsSource) {
        $skillsDest = Join-Path $dist 'packages\composition\skills'
        Copy-Item -LiteralPath $skillsSource -Destination $skillsDest -Recurse -Force
        $skillFiles = Get-ChildItem -LiteralPath $skillsDest -Recurse -File -Force
        Write-Host "已复制 skills：$($skillFiles.Count) 个文件"
    }
    else {
        Write-Warning 'packages\composition\skills 不存在，已跳过。Office 技能来自 DSH 依赖 @deepseek-ai/dsh-skill-office，不受影响。'
    }

    Write-Step '复制作业设计规则与本地小题库'
    $homeworkRulesSource = Join-Path $root '题库\homework-design'
    if (Test-Path -LiteralPath $homeworkRulesSource) {
        $homeworkRulesDest = Join-Path $dist '题库\homework-design'
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $homeworkRulesDest) | Out-Null
        Copy-Item -LiteralPath $homeworkRulesSource -Destination $homeworkRulesDest -Recurse -Force
        $ruleFiles = Get-ChildItem -LiteralPath $homeworkRulesDest -Recurse -File -Force
        Write-Host "已复制作业设计规则：$($ruleFiles.Count) 个文件"
    }
    else {
        Write-Warning '题库\homework-design 不存在，作业设计规则与本地小题库将缺失。'
    }

    Write-Step '同步预置 profile'
    $profileSource = Join-Path $root 'data\dsh-home\profiles'
    $profileDest = Join-Path $dist 'data\dsh-home\profiles'
    if (Test-Path -LiteralPath $profileSource) {
        # 排除开发会话与日志；node_modules 里的产品插件随后用仓库最新源码覆盖。
        $null = robocopy $profileSource $profileDest /E /XD sessions logs /XF *.log /NFL /NDL /NJH /NJS /NP
        $plugins = Join-Path $profileDest 'edu\node_modules\@edu-harness'
        if (Test-Path -LiteralPath $plugins) {
            $pluginMap = @(
                @{ Source = 'packages\composition\bridge'; Target = 'plugin-bridge' },
                @{ Source = 'packages\composition\tools'; Target = 'plugin-tools' },
                @{ Source = 'packages\client-education'; Target = 'plugin-education-ui' }
            )
            foreach ($entry in $pluginMap) {
                $sourceDir = Join-Path $root $entry.Source
                $targetDir = Join-Path $plugins $entry.Target
                if (Test-Path -LiteralPath $targetDir) { Remove-Item -LiteralPath $targetDir -Recurse -Force }
                Copy-Item -LiteralPath $sourceDir -Destination $targetDir -Recurse -Force
            }
        }
        Write-Host "已同步预置 profile：$profileDest"
        Write-Step '安装内置启动动画插件'
        & node (Join-Path $root 'scripts\install-startup-plugin.mjs') (Join-Path $profileDest 'edu')
        if ($LASTEXITCODE -ne 0) {
            Fail '安装内置启动动画插件失败。'
        }
    }
    else {
        Write-Warning 'data\dsh-home 不存在，跳过预置 profile（首次启动仍需安装 bundle）。'
    }

    Write-Step '复制桌面壳'
    $shellExe = Join-Path $root 'apps\desktop\src-tauri\target\release\edu-harness-shell.exe'
    if (Test-Path -LiteralPath $shellExe) {
        $shellDir = Join-Path $dist 'shell'
        New-Item -ItemType Directory -Path $shellDir -Force | Out-Null
        Copy-Item -LiteralPath $shellExe -Destination (Join-Path $shellDir 'edu-shell.exe') -Force
        Write-Host "已复制桌面壳：$shellExe"
    }
    else {
        Write-Warning '桌面壳未构建（apps\desktop\src-tauri\target\release\edu-harness-shell.exe 不存在），已跳过；start.cmd 会退回浏览器打开。'
    }

    Write-Step '生成启动脚本与依赖安装脚本'
    New-StartCmd -Path (Join-Path $dist 'start.cmd')
    # 用 ASCII 模板覆盖生成脚本，避免批处理里的中文在 65001 代码页下被拆行。
    Copy-Item -LiteralPath (Join-Path $root 'teacher\packaging\start.cmd') -Destination (Join-Path $dist 'start.cmd') -Force
    $startCmd = Join-Path $dist 'start.cmd'
    $startText = [System.IO.File]::ReadAllText($startCmd, [System.Text.Encoding]::UTF8)
    $startText = $startText -replace 'set "EDU_CENTER_URL=[^"]*"', ('set "EDU_CENTER_URL=' + $CenterUrl.TrimEnd('/') + '"')
    [System.IO.File]::WriteAllText($startCmd, $startText, (New-Object System.Text.UTF8Encoding($false)))
    New-InstallDepsPs1 -Path (Join-Path $dist 'install-deps.ps1')

    Write-Step '生成 VERSION'
    New-VersionFile -Path (Join-Path $dist 'VERSION')

    if (Test-Path -LiteralPath $dataBackup) {
        foreach ($name in @('sessions', 'storages', 'workspaces', 'local', 'documents')) {
            $source = Join-Path $dataBackup $name
            if (Test-Path -LiteralPath $source) {
                Invoke-Robocopy -Source $source -Destination (Join-Path (Join-Path $dist 'data') $name)
            }
        }
        Remove-Item -LiteralPath $dataBackup -Recurse -Force
        Write-Host '已恢复教师历史数据（sessions/storages/workspaces/local）'
    }

    Write-Step '校验产物'
    $required = @(
        'VERSION',
        'start.cmd',
        'install-deps.ps1',
        'packages\composition\launch.mjs',
        'packages\composition\node_modules\@deepseek-ai\dsh\lib\bin.js',
        'packages\client-education\package.json',
        'services\workbench\app\asgi.py',
        '题库\homework-design\SKILL.md',
        '题库\homework-design\assets\免费小题库.json'
    )
    foreach ($relative in $required) {
        $path = Join-Path $dist $relative
        if (-not (Test-Path -LiteralPath $path)) {
            Fail "产物缺少文件：$relative"
        }
    }

    Write-Step '校验 dist\teacher 与源码同步'
    & node (Join-Path $root 'scripts\sync-dist.mjs') --check
    if ($LASTEXITCODE -ne 0) { Fail 'dist\teacher 与源码不一致，请检查同步结果。' }

    # 教师端不开放创造模式：移除上游 cordis Agent 预设层。
$cordisPreset = Join-Path $dist 'packages\composition\node_modules\@deepseek-ai\dsh-web-app\presets\cordis.patch.yml'
if (Test-Path -LiteralPath $cordisPreset) { [IO.File]::WriteAllText($cordisPreset, "[]`n", (New-Object System.Text.UTF8Encoding($false))) }

$files = Get-ChildItem -LiteralPath $dist -Recurse -File -Force
    $bytes = ($files | Measure-Object -Property Length -Sum).Sum
    if (-not $bytes) { $bytes = 0 }

    Write-Host ''
    Write-Host '构建完成。' -ForegroundColor Green
    Write-Host "产物：$dist"
    Write-Host ("大小：{0:N1} MB（{1:N0} 个文件）" -f ($bytes / 1MB), $files.Count)
    Write-Host '用法：把 dist\teacher 整个目录压缩分发；教师机上先运行 install-deps.ps1，再运行 start.cmd。'
    exit 0
}
catch {
    Write-Host ''
    Write-Host "构建失败：$($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
