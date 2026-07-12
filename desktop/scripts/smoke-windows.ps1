param([switch]$StaticOnly)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$iss = Get-Content "$root/packaging/installer.iss" -Raw
if ($iss -notmatch 'DefaultDirName=\{localappdata\}') { throw "Installer must use LocalAppData." }
$sources = Get-ChildItem "$root/frameflow_cleaner" -Recurse -Filter *.py | Get-Content -Raw
if ($sources -match 'https://|http://') { throw "Offline desktop source must not include cloud URLs." }
Write-Host "Static Windows packaging checks passed."
if (-not $StaticOnly) { Write-Host "Install the built EXE in a clean Windows VM and drag a consented MP4 for final acceptance." }
