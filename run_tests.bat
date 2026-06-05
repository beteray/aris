@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Missing .venv. Run setup_dev.bat first.
  exit /b 1
)
".venv\Scripts\python.exe" -m pip check || exit /b 1
".venv\Scripts\python.exe" -m pytest || exit /b 1
".venv\Scripts\python.exe" -m compileall jarvis tests tools || exit /b 1
