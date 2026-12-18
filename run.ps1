# Ares AI Desktop Agent Launcher for PowerShell
$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env" -ErrorAction SilentlyContinue
}

$Python = Join-Path $ScriptDir "venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    Write-Host "[ERROR] Python virtual environment not found at: $Python" -ForegroundColor Red
    exit 1
}

& $Python run.py @args

