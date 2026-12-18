@echo off
setlocal
cd /d "%~dp0"
title Ares AI - Auto Wakeup ("Hey Ares!")

if not exist ".env" (
    copy ".env.example" ".env" >nul
)

set "PYTHON=%~dp0venv\Scripts\python.exe"

if not exist "%PYTHON%" (
    echo [ERROR] Python environment not found at: %PYTHON%
    pause
    exit /b 1
)

"%PYTHON%" run.py wakeup

