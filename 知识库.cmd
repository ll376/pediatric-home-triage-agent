@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist .venv\Scripts\python.exe exit /b 1
.venv\Scripts\python.exe -m knowledge_base.library %*
if errorlevel 1 pause
