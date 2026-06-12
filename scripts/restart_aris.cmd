@echo off
setlocal
set "CURRENT_DIR=%~dp0"
if exist "%CURRENT_DIR%.venv\Scripts\python.exe" (
    set "PROJECT_ROOT=%CURRENT_DIR%"
) else (
    for %%i in ("%CURRENT_DIR%..") do set "PROJECT_ROOT=%%~fi"
)
cd /d "%PROJECT_ROOT%"

echo Restarting A.R.I.S. Backend...
".venv\Scripts\python.exe" -m jarvis.backend.windows_runtime restart
