@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist ".venv\Scripts\python.exe" (
 echo Please run Start.cmd first.
 exit /b 1
)
".venv\Scripts\python.exe" scripts\verify.py reports %*
exit /b %errorlevel%
