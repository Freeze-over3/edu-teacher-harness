# One-time: make git run the repository hooks in .githooks.
# The pre-push hook runs the fast static preflight checks before every push.
# Usage: powershell -NoProfile -ExecutionPolicy Bypass -File scripts\install-hooks.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
  git config core.hooksPath .githooks
  if ($LASTEXITCODE -ne 0) { throw 'git config core.hooksPath failed' }
  Write-Host 'git hooks enabled: core.hooksPath = .githooks (pre-push runs the preflight checks)'
} finally { Pop-Location }
