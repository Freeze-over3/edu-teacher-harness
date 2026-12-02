# Verify the image's core steps without Docker: clean install + run + API smoke.
# ASCII-only output for Windows PowerShell 5.1.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$cloud = Join-Path $root 'services\cloud'
$venv = Join-Path $cloud '.venv-cleanroom'
$python = Join-Path $venv 'Scripts\python.exe'
$data = Join-Path $env:TEMP ("edu-cleanroom-" + [guid]::NewGuid().ToString('N').Substring(0, 8))
$port = 18811
$base = "http://127.0.0.1:$port"
$process = $null

try {
  if (Test-Path $venv) { Remove-Item -Recurse -Force $venv }
  Write-Host 'Creating clean virtualenv...'
  python -m venv $venv

  Write-Host 'Installing the package (as the image does)...'
  & $python -m pip install --quiet --upgrade pip
  & $python -m pip install --quiet $cloud
  if ($LASTEXITCODE -ne 0) { throw 'pip install failed' }

  $env:EDU_DATA_DIR = $data
  $env:EDU_PORT = "$port"
  $env:EDU_SEED_ON_START = '1'
  $env:EDU_SECRET_KEY = 'cleanroom-verify'

  Write-Host 'Starting the installed application...'
  $process = Start-Process -FilePath $python `
    -ArgumentList '-m', 'uvicorn', 'app.asgi:app', '--host', '127.0.0.1', '--port', "$port" `
    -PassThru -WindowStyle Hidden

  $deadline = (Get-Date).AddSeconds(60)
  $ready = $false
  while ((Get-Date) -lt $deadline) {
    try {
      $health = Invoke-RestMethod "$base/api/health" -TimeoutSec 3
      if ($health.ok) { $ready = $true; break }
    } catch { Start-Sleep -Milliseconds 800 }
  }
  if (-not $ready) { throw 'application did not become healthy' }

  $login = Invoke-RestMethod -Method Post "$base/api/auth/login" -ContentType 'application/json' `
    -Body '{"account":"teacher01","password":"edu-teacher-2026","client":"cleanroom"}'
  $headers = @{ Authorization = "Bearer $($login.token)" }

  $body = '{"document":{"meta":{"grade":"Grade 4","subject":"Science","lesson_title":"Clean install","duration_total":40},' +
          '"blocks":[{"type":"objective","text":"verify install"},{"type":"activity","name":"demo","duration_min":12},' +
          '{"type":"check","method":"ask","criteria":"ok"}]}}'
  $saved = Invoke-RestMethod -Method Post "$base/api/lesson-plans" -Headers $headers -ContentType 'application/json' -Body $body
  if (-not $saved.asset.id) { throw 'lesson plan was not stored' }

  Write-Host "OK: clean install runs, login and lesson plan commit verified (asset $($saved.asset.id))."
}
finally {
  if ($process -and -not $process.HasExited) { Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue }
  if (Test-Path $data) { Remove-Item -Recurse -Force $data -ErrorAction SilentlyContinue }
  if (Test-Path $venv) { Remove-Item -Recurse -Force $venv -ErrorAction SilentlyContinue }
}
