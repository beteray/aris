@echo off
setlocal
set "CURRENT_DIR=%~dp0"
if exist "%CURRENT_DIR%.venv\Scripts\python.exe" (
    set "PROJECT_ROOT=%CURRENT_DIR%"
) else (
    for %%i in ("%CURRENT_DIR%..") do set "PROJECT_ROOT=%%~fi"
)
cd /d "%PROJECT_ROOT%"

if "%1"=="--backend" goto :backend
if "%1"=="-backend" goto :backend
if "%1"=="/backend" goto :backend

echo Starting A.R.I.S. GUI...
start "" ".venv\Scripts\python.exe" -m jarvis.app.main
goto :eof

:backend
echo Starting A.R.I.S. Backend...
".venv\Scripts\python.exe" -m jarvis.backend.windows_runtime start
goto :eof
