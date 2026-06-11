@echo off
setlocal
set "ROOT=%~dp0.."
set "PYTHON=%ROOT%\.venv\Scripts\python.exe"
if not exist "%PYTHON%" (
  echo Missing virtualenv Python: %PYTHON%
  exit /b 1
)
pushd "%ROOT%"
"%PYTHON%" tools\check_live_web_research.py
set "EXIT_CODE=%ERRORLEVEL%"
popd
exit /b %EXIT_CODE%
