param(
  [string]$CenterUrl = 'http://127.0.0.1:8800',
  [string]$Account = 'teacher01',
  [string]$Password = '123456',
  # Only open the desktop shell; assume the host is already running.
  [switch]$ShellOnly,
  # Skip re-pointing the packaged profile at the work tree.
  [switch]$SkipRelink
)

$ErrorActionPreference = 'Stop'

# Start the teacher workstation in its desktop (shelled) form:
#   dist\teacher\shell\edu-shell.exe  +  the DSH host it navigates to.
# The shell does not host anything itself: it reads <package>\data\web-url.txt
# and navigates there. So when the host is already running, launching the shell
# is enough -- no rebuild, no reinstall.

$root = Split-Path -Parent $PSScriptRoot
$pkg = Join-Path $root 'dist\teacher'
$profile = Join-Path $pkg 'data\dsh-home\profiles\edu'
$urlFile = Join-Path $pkg 'data\web-url.txt'

if (-not (Test-Path -LiteralPath $pkg)) {
  throw 'dist\teacher not found. Run: powershell -NoProfile -File teacher\packaging\build-teacher.ps1'
}

# 0) Keep dist\teacher runtime files in sync with the work tree source before launch.
Write-Host 'Syncing dist\teacher with work tree source...'
& node (Join-Path $root 'scripts\sync-dist.mjs')
if ($LASTEXITCODE -ne 0) { throw 'Failed to sync dist\teacher with source.' }

function Test-Port([int]$port) {
  $client = New-Object System.Net.Sockets.TcpClient
  try { $client.Connect('127.0.0.1', $port); return $true } catch { return $false } finally { $client.Close() }
}

# 1) Re-point the packaged profile at the work tree so edits show up on refresh.
if (-not $SkipRelink -and (Test-Path -LiteralPath $profile)) {
  foreach ($stale in @('node_modules\.modules.yaml', 'node_modules\.pnpm-workspace-state-v1.json', 'pnpm-lock.yaml')) {
    $p = Join-Path $profile $stale
    if (Test-Path -LiteralPath $p) { Remove-Item -LiteralPath $p -Force -ErrorAction SilentlyContinue }
  }
  $manifest = Join-Path $profile 'package.json'
  if (Test-Path -LiteralPath $manifest) {
    $json = Get-Content -LiteralPath $manifest -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($name in @($json.dependencies.PSObject.Properties.Name)) {
      $value = $json.dependencies.$name
      if ($value -like 'file:*packages*') {
        $json.dependencies.$name = $value -replace '^file:', 'link:'
      }
    }
    # UTF-8 without BOM: Node (and pnpm) reject a leading BOM in package.json.
    $text = $json | ConvertTo-Json -Depth 10
    [System.IO.File]::WriteAllText($manifest, $text, (New-Object System.Text.UTF8Encoding($false)))
    $env:DSH_HOME = Join-Path $pkg 'data\dsh-home'
    $env:PATH = (Join-Path $root '.tools') + ';' + $env:PATH
    Push-Location $profile
    try {
      & (Join-Path $root '.tools\pnpm.cmd') install 2>&1 | Out-Null
      if ($LASTEXITCODE -ne 0) { Write-Warning 'pnpm install failed in the packaged profile; continuing.' }
    } finally { Pop-Location }
  }
}

# 2) The workbench needs a Python interpreter inside the package.
$pyDir = Join-Path $pkg 'data\python'
if (-not (Test-Path -LiteralPath (Join-Path $pyDir 'Scripts\python.exe'))) {
  $source = Join-Path $root 'services\workbench\.venv'
  if (Test-Path -LiteralPath $source) {
    if (Test-Path -LiteralPath $pyDir) { Remove-Item -LiteralPath $pyDir -Recurse -Force }
    New-Item -ItemType Junction -Path $pyDir -Target $source | Out-Null
    Write-Host 'Linked the packaged Python env to the work tree venv.'
  }
}

# 3) Start the host if it is not running yet.
if (-not (Test-Port 3080)) {
  if ($ShellOnly) { throw 'The host is not running on 3080. Run without -ShellOnly.' }
  $body = @{ account = $Account; password = $Password; client = 'shell' } | ConvertTo-Json
  $token = (Invoke-RestMethod -Uri ($CenterUrl.TrimEnd('/') + '/api/auth/login') -Method Post -Body $body -ContentType 'application/json' -TimeoutSec 20).token
  $env:EDU_CENTER_URL = $CenterUrl
  $env:EDU_TOKEN = $token
  $env:EDU_LOCAL_PORT = '8811'
  $env:EDU_UI_PORT = '8812'
  if (Test-Path -LiteralPath $urlFile) { Remove-Item -LiteralPath $urlFile -Force }
  $hostProc = Start-Process -FilePath 'node' -ArgumentList 'packages\composition\launch.mjs' -WorkingDirectory $pkg -WindowStyle Hidden -PassThru
  for ($i = 0; $i -lt 60; $i++) {
    if (Test-Path -LiteralPath $urlFile) { break }
    Start-Sleep -Milliseconds 500
  }
  if (-not (Test-Path -LiteralPath $urlFile)) { throw 'The host did not report a web URL.' }
}

# 4) Open the desktop shell.
$shell = Join-Path $pkg 'shell\edu-shell.exe'
if (-not (Test-Path -LiteralPath $shell)) { throw 'shell\edu-shell.exe not found in the package.' }
Start-Process -FilePath $shell -WorkingDirectory $pkg

Write-Host ('Teacher workstation (desktop form) is up: ' + (Get-Content -LiteralPath $urlFile -Raw).Trim())
