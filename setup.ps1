# One-time setup: creates a venv, installs faster-whisper, downloads the model.
# This is the ONLY step that touches the internet. Afterwards everything is offline.
param([string]$Model = "small")
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Get-Command python -ErrorAction SilentlyContinue) -or ((python --version 2>&1) -match "not found")) {
    Write-Host "Python not found. Install it with:  winget install -e --id Python.Python.3.12" -ForegroundColor Yellow
    exit 1
}
if (-not (Test-Path .venv)) { python -m venv .venv }
.\.venv\Scripts\python.exe -m pip install --upgrade pip --disable-pip-version-check -q
.\.venv\Scripts\python.exe -m pip install -r requirements.txt --disable-pip-version-check -q
.\.venv\Scripts\python.exe transcribe.py --download $Model
Write-Host "`nSetup complete. Launch with run.bat (GUI) - fully offline from here on." -ForegroundColor Green
