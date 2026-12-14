param(
  [switch]$Force,

  # Dev link mode: point the five profile plugins back at the repo source
  # (junction), so an edit shows up on refresh without reinstalling.
  # Use the default copy mode for acceptance and release.
  [switch]$Link
)

# Install the product packages into the profile and verify the composition.
# Requires `npm install` in packages\composition (for the dsh runtime).
$root = Split-Path -Parent $PSScriptRoot
$composition = Join-Path $root 'packages\composition'
$dshHome = Join-Path $root 'data\dsh-home'
$bin = Join-Path $composition 'node_modules\@deepseek-ai\dsh\lib\bin.js'

if (-not (Test-Path $bin)) {
  throw "dsh runtime not found: $bin. Run npm install in packages\\composition first."
}

# `dsh plugin` shells out to pnpm; create a local shim via corepack when pnpm is absent.
$tools = Join-Path $root '.tools'
if (-not (Test-Path (Join-Path $tools 'pnpm.cmd'))) {
  New-Item -ItemType Directory -Force $tools | Out-Null
  $shim = "@echo off`r`ncorepack pnpm %*"
  Set-Content -Path (Join-Path $tools 'pnpm.cmd') -Value $shim -Encoding ASCII
}
$env:PATH = "$tools;$env:PATH"
$env:DSH_HOME = $dshHome

# dsh prints informational warnings on stderr ("installed as a plain dependency");
# they are not failures, so native stderr must not abort this script.
$previous = $ErrorActionPreference
$ErrorActionPreference = 'Continue'

# Regenerate the product preset from the pinned upstream standard preset.
& node (Join-Path $root 'scripts\gen-preset.mjs')
if ($LASTEXITCODE -ne 0) { throw 'preset generation failed' }

# Apply pinned-dependency patches (sidebar width constants; idempotent).
& node (Join-Path $root 'scripts\patch-ui-layout.mjs')
if ($LASTEXITCODE -ne 0) { throw 'ui-layout patch failed' }

$packages = @(
  (Join-Path $composition 'bundle'),
  (Join-Path $composition 'bridge'),
  (Join-Path $composition 'tools'),
  (Join-Path $composition 'guard'),
  (Join-Path $root 'packages\client-education')
)

$failed = $null
foreach ($package in $packages) {
  $protocol = if ($Link) { 'link:' } else { 'file:' }
  $spec = $protocol + ($package -replace '\\', '/')
  Write-Host "Installing: $spec"
  $output = & node $bin plugin --profile edu add $spec 2>&1 | Out-String
  if ($LASTEXITCODE -ne 0) { $failed = "$spec`n$output"; break }
  $output.Trim() | Where-Object { $_ } | ForEach-Object { Write-Host "  $_" }
}

$ErrorActionPreference = $previous
if ($failed) { throw "install failed: $failed" }

Write-Host 'Verifying composed configuration...'
$env:EDU_MCP_HOME = Join-Path $root 'packages\mcp-education'
Push-Location $composition
try {
  $dump = & node launch.mjs --dump-config 2>&1 | Out-String
  if ($LASTEXITCODE -ne 0) { throw 'dump-config failed' }
  foreach ($needle in @('bundle-education', 'id: edu-tools', 'id: edu-bridge', 'id: edu-cloud', 'id: edu-guard', 'id: skill-office')) {
    if ($dump -notmatch [regex]::Escape($needle)) { throw "missing from composition: $needle" }
  }
  if ($dump -match 'does not exist') { throw 'composition reported an unknown entry' }
} finally {
  Pop-Location
}

if ($Link) {
  Write-Host 'OK: product packages active, composition clean. (dev link mode: profile points at repo source)'
} else {
  Write-Host 'OK: product packages active, composition clean.'
}
