@echo off
rem Safe helper: no Docker install, no service changes, no persistence.
if /I "%~1"=="--apply-session" (
  set "ARIS_SEARXNG_URL=http://127.0.0.1:8080"
  echo ARIS_SEARXNG_URL set for this CMD session only.
  echo Verify with: .venv\Scripts\python.exe tools\check_live_web_research.py
  exit /b 0
)
echo To configure only the current CMD session, run:
echo   call scripts\setup_searxng_env.cmd --apply-session
echo.
echo Equivalent command:
echo   set "ARIS_SEARXNG_URL=http://127.0.0.1:8080"
echo.
echo PowerShell current-session command:
echo   $env:ARIS_SEARXNG_URL = "http://127.0.0.1:8080"
echo.
echo This helper does not install Docker, start services, change the firewall, or persist settings.
