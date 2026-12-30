@echo off
chcp 65001 >nul
cd /d "%~dp0"
start "" /min cmd /c "timeout /t 3 >nul & start http://localhost:8625"
python server.py
pause
