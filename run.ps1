# One-command Windows launcher for port2process (from source).
# For prebuilt releases, simply unzip and run port2process.exe — no Python needed.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    throw "Python 3.11+ is required. Install it from https://www.python.org/downloads/ and enable 'Add python.exe to PATH'."
}

$version = py -c "import sys; print('%d.%d' % sys.version_info[:2])"
Write-Host "Using Python $version"

py -c "import PySide6, psutil, win32api" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host 'Installing dependencies from requirements.txt...'
    py -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
}

Write-Host 'Starting port2process...'
py main.py @args
