@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Missing .venv. Run setup_dev.bat first.
  exit /b 1
)
".venv\Scripts\python.exe" -m uvicorn jarvis.backend.server:app --host 127.0.0.1 --port 8765
