# Local preflight: run the same fast checks CI runs, before you commit or push.
# Usage: powershell -NoProfile -ExecutionPolicy Bypass -File scripts\preflight.ps1 [-WithTests]
#   -WithTests  also run the workbench and center pytest suites (needs services\workbench\.venv).
param([switch]$WithTests)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$failed = @()
function Step([string]$name, [scriptblock]$action) {
  Write-Host ('== ' + $name)
  $global:LASTEXITCODE = 0
  try { & $action } catch { $failed += $name; Write-Host ('FAILED: ' + $_) ; return }
  if ($LASTEXITCODE -ne 0) { $failed += $name; Write-Host ('FAILED (exit ' + $LASTEXITCODE + ')') }
}
if (-not (Get-Command node -ErrorAction SilentlyContinue)) { Write-Host 'node not found on PATH'; exit 1 }
Push-Location $root
try {
  Step 'node --check client.js' { node --check packages\client-education\lib\client.js }
  Step 'check-skills' { node scripts\check-skills.mjs }
  Step 'check-client-bundle' { node scripts\check-client-bundle.mjs }
  Step 'check-contract' { node scripts\check-contract.mjs }
  if ($WithTests) {
    $wbPy = Join-Path $root 'services\workbench\.venv\Scripts\python.exe'
    if (Test-Path -LiteralPath $wbPy) {
      Step 'workbench pytest' { Push-Location (Join-Path $root 'services\workbench'); try { & $wbPy -m pytest -q } finally { Pop-Location } }
      Step 'center pytest' { Push-Location (Join-Path $root 'services\center'); try { & $wbPy -m pytest -q } finally { Pop-Location } }
    } else {
      Write-Host 'SKIP pytest: services\workbench\.venv not found'
    }
  }
} finally { Pop-Location }
if ($failed.Count -gt 0) { Write-Host ('PREFLIGHT FAILED: ' + ($failed -join ', ')); exit 1 }
Write-Host 'PREFLIGHT OK'
