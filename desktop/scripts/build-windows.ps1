param([string]$Python = "python", [string]$ISCC = $env:ISCC)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
if (-not (Test-Path "$root/resources/ffmpeg/ffmpeg.exe") -or -not (Test-Path "$root/resources/ffmpeg/ffprobe.exe")) { throw "Place licensed Windows ffmpeg.exe and ffprobe.exe in desktop/resources/ffmpeg before building." }
if (-not $ISCC) { throw "Set ISCC to Inno Setup Compiler.exe." }
& $Python -m pip install -e "$root[dev]"
& $Python -m pip install pyinstaller
& $Python -m PyInstaller --noconfirm --distpath "$root/dist" --workpath "$root/build" "$root/packaging/frameflow-cleaner.spec"
& $ISCC "$root/packaging/installer.iss"
$installer = "$root/dist/Frameflow-Cleaner-Setup-x64.exe"
if (-not (Test-Path $installer)) { throw "Installer was not produced." }
(Get-FileHash $installer -Algorithm SHA256).Hash | Set-Content "$installer.sha256"
