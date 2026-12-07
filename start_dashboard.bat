@echo off
setlocal
cd /d "%~dp0"

set "PYTHON=python"
if exist ".venv\Scripts\python.exe" set "PYTHON=.venv\Scripts\python.exe"

echo ==================================================================
echo   Starting Command Center on http://localhost:8585
echo   (Manual triggers only - nothing applies automatically)
echo ==================================================================

start "" /b powershell -NoProfile -Command "Start-Sleep -Seconds 2; Start-Process 'http://localhost:8585'"
%PYTHON% -u server.py --port 8585

endlocal
