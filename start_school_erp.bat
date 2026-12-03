@echo off
title Brilliant Public School - School Management Software
cd /d "%~dp0"

set PY_CMD=python
where python >nul 2>nul
if %errorlevel% neq 0 (
    if exist "%LOCALAPPDATA%\Python\python314\python.exe" (
        set "PY_CMD=%LOCALAPPDATA%\Python\python314\python.exe"
    ) else (
        echo Python 3 was not found in PATH.
        echo Please install Python 3.10+ from https://www.python.org/downloads/
        pause
        exit /b 1
    )
)

echo Starting Brilliant Public School Management Software...
start "" http://127.0.0.1:8080
"%PY_CMD%" run.py --port 8080
pause
