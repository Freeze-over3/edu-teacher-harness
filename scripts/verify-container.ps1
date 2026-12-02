# Verify the container image: build, run with a throwaway volume, exercise the API.
# ASCII-only output so Windows PowerShell 5.1 can run it without encoding surprises.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$cloud = Join-Path $root 'services\cloud'
$image = 'edu-harness-cloud:verify'
$name = 'edu-cloud-verify'
$port = 18810
$base = "http://127.0.0.1:$port"

Write-Host 'Building image...'
& docker build -t $image $cloud
if ($LASTEXITCODE -ne 0) { throw 'docker build failed' }

& docker rm -f $name 2>$null | Out-Null
Write-Host 'Starting container...'
& docker run -d --name $name -p "${port}:8810" `
  -e EDU_SEED_ON_START=1 -e EDU_SECRET_KEY=container-verify -e EDU_DATA_DIR=/data `
  $image | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'docker run failed' }

try {
  $deadline = (Get-Date).AddSeconds(60)
  $ready = $false
  while ((Get-Date) -lt $deadline) {
    try {
      $health = Invoke-RestMethod "$base/api/health" -TimeoutSec 3
      if ($health.ok) { $ready = $true; break }
    } catch { Start-Sleep -Seconds 2 }
  }
  if (-not $ready) { throw 'container did not become healthy' }

  $login = Invoke-RestMethod -Method Post "$base/api/auth/login" -ContentType 'application/json' `
    -Body '{"account":"teacher01","password":"edu-teacher-2026","client":"container-verify"}'
  $headers = @{ Authorization = "Bearer $($login.token)" }

  $body = '{"document":{"meta":{"grade":"Grade 3","subject":"Math","lesson_title":"Container smoke","duration_total":40},' +
          '"blocks":[{"type":"objective","text":"verify container"},{"type":"activity","name":"demo","duration_min":10},' +
          '{"type":"check","method":"ask","criteria":"ok"}]}}'
  $saved = Invoke-RestMethod -Method Post "$base/api/lesson-plans" -Headers $headers `
    -ContentType 'application/json' -Body $body
  if (-not $saved.asset.id) { throw 'lesson plan was not stored' }

  $listed = Invoke-RestMethod "$base/api/lesson-plans" -Headers $headers
  if ($listed.items.Count -lt 1) { throw 'stored lesson plan not listed' }

  Write-Host "OK: container healthy, login and lesson plan commit verified (asset $($saved.asset.id))."
}
finally {
  & docker rm -f $name 2>$null | Out-Null
}
