@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python 3 is required to start the local server. You can also open index.html directly.
  pause
  exit /b 1
)
python "%~dp0serve.py" %*
