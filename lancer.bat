@echo off
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1
".venv\Scripts\python.exe" -c "from app.server import main; main(browser=True)"
if errorlevel 1 pause
