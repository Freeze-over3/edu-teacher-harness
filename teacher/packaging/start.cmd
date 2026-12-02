@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

rem Center address (change for school deployment, no trailing slash)
if not defined EDU_CENTER_URL set "EDU_CENTER_URL=http://47.103.32.230:8800"
if not defined DSH_PERMISSION_MODE set "DSH_PERMISSION_MODE=danger-full-access"

if not defined EDU_REMEMBER set "EDU_REMEMBER=1"
if not defined EDU_LOCAL_PORT set "EDU_LOCAL_PORT=8811"
if not defined EDU_UI set "EDU_UI=1"
if not defined EDU_LOGIN_URL set "EDU_LOGIN_URL=http://127.0.0.1:8812/"

set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

where node >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Node.js 24.9 or newer is required.
  pause
  exit /b 1
)
if not exist "packages\composition\launch.mjs" (
  echo [ERROR] Incomplete install: missing packages\composition\launch.mjs
  pause
  exit /b 1
)
if not exist "packages\composition\node_modules\@deepseek-ai\dsh\lib\bin.js" (
  echo [ERROR] Missing DSH runtime. Run install-deps.ps1 or re-extract the package.
  pause
  exit /b 1
)

if exist "shell\edu-shell.exe" start "" "shell\edu-shell.exe"
node "packages\composition\launch.mjs" %*
set "EXIT_CODE=%ERRORLEVEL%"
if not "%EXIT_CODE%"=="0" (
  echo.
  echo [ERROR] Launcher exited with code %EXIT_CODE%. See the output above.
  pause
)
exit /b %EXIT_CODE%
