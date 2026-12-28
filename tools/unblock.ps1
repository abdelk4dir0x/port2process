# Removes Windows "downloaded from the internet" marks from this project.
# Run if Windows SmartScreen shows "Windows has found a problem with this file".
Get-ChildItem -Path $PSScriptRoot\.. -Recurse -File |
    ForEach-Object { Unblock-File -LiteralPath $_.FullName -ErrorAction SilentlyContinue }
Write-Host "Mark-of-the-Web removed from project files."
