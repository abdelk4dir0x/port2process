# Repository readiness check for port2process.
# Verifies required GitHub files, documentation links, tests, and app smoke.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot\..

Write-Host '== Required files =='
$required = @(
    'README.md', 'LICENSE', 'CHANGELOG.md', 'CONTRIBUTING.md',
    'SECURITY.md', 'CODE_OF_CONDUCT.md', 'TESTING.md', 'pyproject.toml',
    'requirements.txt', 'requirements-dev.txt', 'p2p.spec', 'build.ps1', 'main.py', 'run.ps1',
    '.gitignore', '.gitattributes',
    'docs\USER_GUIDE.md', 'docs\FAQ.md', 'docs\PRIVACY.md',
    'docs\ARCHITECTURE.md', 'docs\RELEASING.md',
    'docs\screenshots\open-ports.png', 'docs\screenshots\port-investigation.png',
    'tools\make_screenshots.py',
    '.github\workflows\ci.yml', '.github\workflows\release.yml',
    '.github\ISSUE_TEMPLATE\bug_report.yml',
    '.github\ISSUE_TEMPLATE\feature_request.yml',
    '.github\pull_request_template.md'
)
$missing = @()
foreach ($file in $required) {
    if (-not (Test-Path -LiteralPath $file)) { $missing += $file }
}
if ($missing.Count -gt 0) { throw "Missing required files: $($missing -join ', ')" }
Write-Host "OK: $($required.Count) required files present."

Write-Host '== Relative documentation links =='
$docs = Get-ChildItem -Path . -Recurse -File -Include *.md |
    Where-Object { $_.FullName -notmatch '\\build\\|\\dist\\|\.pytest_cache' }
$broken = @()
foreach ($doc in $docs) {
    $text = Get-Content -LiteralPath $doc.FullName -Raw
    $matches = [regex]::Matches($text, '\]\(([^)#]+)(?:#[^)]*)?\)')
    foreach ($match in $matches) {
        $target = $match.Groups[1].Value
        if ($target -match '^(https?:|mailto:|../../)') { continue }
        $resolved = Join-Path $doc.DirectoryName $target
        if (-not (Test-Path -LiteralPath $resolved)) {
            $broken += "$($doc.Name) -> $target"
        }
    }
}
if ($broken.Count -gt 0) { throw "Broken relative links: $($broken -join '; ')" }
Write-Host 'OK: all relative documentation links resolve.'

Write-Host '== Automated tests =='
$env:PYTHONUTF8 = '1'
$env:QT_QPA_PLATFORM = 'offscreen'
py -m pytest tests -q
if ($LASTEXITCODE -ne 0) { throw "Tests failed with exit code $LASTEXITCODE" }

Write-Host '== Headless smoke =='
py main.py --offscreen --smoke
if ($LASTEXITCODE -ne 0) { throw "Smoke test failed with exit code $LASTEXITCODE" }

Write-Host 'Repository is ready to commit. No git operations were performed.'
