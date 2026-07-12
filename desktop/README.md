# Frameflow Cleaner (Windows offline)

`Frameflow Cleaner` is a local research desktop application. Drop one MP4/MOV; it creates a separate `.cleaned.mp4` and `.cleanup-report.json` beside the source. It does not upload media or start a local web server.

## Current source capability

- Safe FFmpeg MP4 rewrite, metadata stripping, provenance UUID scan, full decode validation, original preservation, and JSON reports.
- A calibrated, CPU/GPU-compatible reverse-alpha repair for the fixed 1280×720 and 720×1280 Google Omni/Gemini lower-right marker. It runs only after a 12-frame profile match and reports `verified` only after a residual scan.
- CUDA capability detection is retained for diagnostics and future research adapters; this calibrated repair does not require CUDA. Other visible-watermark layouts are `not_applicable` or `unsupported`; invisible status remains `unsupported`.

## Build on Windows x64

1. Install Python 3.11, Inno Setup 6, and a licensed Windows FFmpeg build.
2. Place `ffmpeg.exe` and `ffprobe.exe` in `desktop/resources/ffmpeg/`.
3. In PowerShell, set `$env:ISCC` to Inno Setup's `ISCC.exe` path.
4. Run `pwsh -File desktop/scripts/build-windows.ps1`.
5. Run `pwsh -File desktop/scripts/smoke-windows.ps1 -StaticOnly`.

The build produces `desktop/dist/Frameflow-Cleaner-Setup-x64.exe` and its SHA-256 text file. Validate installation on a clean Windows NVIDIA machine before sharing it.
