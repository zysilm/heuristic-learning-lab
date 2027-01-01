@echo off
setlocal
cd /d "%~dp0"
set PYTHONDONTWRITEBYTECODE=1
if "%~1"=="setup" goto setup
if not exist .venv\Scripts\python.exe goto missing
if not exist src\dist\app.js goto missing
.venv\Scripts\python.exe -m src %*
exit /b %errorlevel%

:setup
uv run --no-project --python 3.12 -m src.bootstrap %*
exit /b %errorlevel%

:missing
echo Run .\hl.cmd setup first. >&2
exit /b 1
