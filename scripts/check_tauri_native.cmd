@echo off
setlocal
cd /d "%~dp0\.."

if not exist ".venv\Scripts\python.exe" (
  echo A.R.I.S. Python virtual environment is missing.
  exit /b 1
)

".venv\Scripts\python.exe" "tools\check_tauri_native_readiness.py"
if errorlevel 1 exit /b %errorlevel%

if /i not "%~1"=="--build" exit /b 0

where node >nul 2>nul
if errorlevel 1 (
  echo Node.js is missing; web build was not run.
  exit /b 1
)

pushd "frontend\aris-desktop"
call npm run build
set "build_exit=%errorlevel%"
popd
exit /b %build_exit%
