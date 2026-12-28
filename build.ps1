# Build a Windows package with PyInstaller (onedir = fast, smooth startup).
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

$env:PYTHONUTF8 = '1'
py -m PyInstaller --noconfirm --clean p2p.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed with exit code $LASTEXITCODE" }

$zip = Join-Path $PSScriptRoot 'dist\port2process-v1.0.0.zip'
if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path (Join-Path $PSScriptRoot 'dist\port2process\*') -DestinationPath $zip
Write-Host "Built: $zip"
