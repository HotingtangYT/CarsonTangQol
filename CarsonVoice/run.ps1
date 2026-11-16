# CarsonVoice beta launcher
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path '.\.venv\Scripts\python.exe')) {
    Write-Host 'Missing .venv — run: python -m venv .venv ; .\.venv\Scripts\pip install -r requirements.txt'
    exit 1
}
Write-Host 'Starting CarsonVoice (hold Right Ctrl to talk). Ctrl+C to quit.'
# keyboard hook often needs elevated PowerShell on Windows.
& '.\.venv\Scripts\python.exe' '.\main.py'
