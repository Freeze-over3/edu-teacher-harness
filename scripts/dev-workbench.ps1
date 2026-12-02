param(
  [int]$Port = 8811,
  [string]$CenterUrl = 'http://127.0.0.1:8800',
  [string]$Workspace = ''
)

# 单独启动本机服务（调试用）。产品里由 launch.mjs 拉起，不需要手动跑。
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$workbench = Join-Path $root 'services\workbench'
$python = Join-Path $root 'services\center\.venv\Scripts\python.exe'

if (-not (Test-Path $python)) {
  Write-Host '缺少 services\center\.venv：先跑一次 scripts\dev-center.ps1，或手工建 venv'
  python -m venv (Join-Path $root 'services\center\.venv')
  $python = Join-Path $root 'services\center\.venv\Scripts\python.exe'
  & $python -m pip install --quiet -e "$(Join-Path $root 'services\center')[dev]"
}

$env:EDU_CENTER_URL = $CenterUrl
if ($Workspace) { $env:EDU_WORKSPACE_ROOT = $Workspace }
if (-not $env:EDU_DATA_DIR) { $env:EDU_DATA_DIR = Join-Path $root 'data' }

Push-Location $workbench
try {
  & $python -m uvicorn app.asgi:app --host 127.0.0.1 --port $Port
} finally {
  Pop-Location
}
