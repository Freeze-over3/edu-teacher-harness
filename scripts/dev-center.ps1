param(
  [int]$Port = 8800,
  [switch]$NoSeed
)

# 启动校内中心。首次运行会建虚拟环境并安装依赖。
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$center = Join-Path $root 'services\center'
$venv = Join-Path $center '.venv'
$python = Join-Path $venv 'Scripts\python.exe'

if (-not (Test-Path $python)) {
  Write-Host 'Creating virtualenv...'
  python -m venv $venv
  & $python -m pip install --quiet --upgrade pip
  & $python -m pip install --quiet -e "$center[dev]"
}

# 读取 services/center/.env（若存在）；真实环境变量优先。
# 按 UTF8 读并匹配 KEY=VALUE：Windows PowerShell 5.1 会把无 BOM 的 UTF-8 当 ANSI，
# 多字节字符附近会把两行粘在一起。
$envFile = Join-Path $center '.env'
if (Test-Path $envFile) {
  Get-Content $envFile -Encoding UTF8 | ForEach-Object {
    if ($_ -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$') {
      $name = $matches[1]
      $value = $matches[2].Trim()
      if (-not [Environment]::GetEnvironmentVariable($name)) {
        Set-Item -Path "Env:$name" -Value $value
      }
    }
  }
}

if (-not $NoSeed) { $env:EDU_SEED_ON_START = '1' }
if (-not $env:EDU_DATA_DIR) { $env:EDU_DATA_DIR = Join-Path $center 'data' }
$env:EDU_PORT = "$Port"
if (-not $env:EDU_ADMIN_PASSWORD) {
  Write-Host '未设置 EDU_ADMIN_PASSWORD：管理员口令会随机生成并写到 <数据目录>/admin_password.txt'
}

Push-Location $center
try {
  & $python -m uvicorn app.asgi:app --host 127.0.0.1 --port $Port
} finally {
  Pop-Location
}
