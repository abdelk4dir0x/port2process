# Automated tests + headless UI smoke for port2process.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot\..

$env:PYTHONUTF8 = '1'
$env:QT_QPA_PLATFORM = 'offscreen'

py -c "import pytest" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host 'Installing test dependencies...'
    py -m pip install -r requirements-dev.txt
    if ($LASTEXITCODE -ne 0) { throw 'Could not install test dependencies.' }
}

Write-Host '== Automated tests =='
py -m pytest tests -q
if ($LASTEXITCODE -ne 0) { throw "Tests failed with exit code $LASTEXITCODE" }

Write-Host '== Full app smoke (offscreen) =='
py main.py --offscreen --smoke
if ($LASTEXITCODE -ne 0) { throw "UI smoke failed with exit code $LASTEXITCODE" }

Write-Host 'All checks passed.'
