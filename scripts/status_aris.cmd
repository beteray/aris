@echo off
setlocal
set "CURRENT_DIR=%~dp0"
if exist "%CURRENT_DIR%.venv\Scripts\python.exe" (
    set "PROJECT_ROOT=%CURRENT_DIR%"
) else (
    for %%i in ("%CURRENT_DIR%..") do set "PROJECT_ROOT=%%~fi"
)
cd /d "%PROJECT_ROOT%"

".venv\Scripts\python.exe" -m jarvis.backend.windows_runtime status
