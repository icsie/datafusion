@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Run .\venv.ps1 in PowerShell first to create the virtual environment and install requirements.
    exit /b 1
)

if not exist ".env.local" (
    echo Copy .env.example to .env.local and configure PostgreSQL first.
    exit /b 1
)

".venv\Scripts\python.exe" import_data.py
exit /b %errorlevel%
