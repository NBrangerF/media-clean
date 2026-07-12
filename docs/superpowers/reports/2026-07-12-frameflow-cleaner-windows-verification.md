# Frameflow Cleaner Windows — Source Verification

**Date:** 2026-07-12

## Implemented

- `desktop/frameflow_cleaner/` provides an offline PySide6 desktop shell, one-file drag/drop validation, an isolated JSON-lines worker, cancellation control, local reports, and output-folder-compatible naming.
- The worker preserves the source, writes a temporary derivative, invokes argv-safe FFmpeg commands, performs full decode validation, scans MP4 boxes for the known C2PA UUID, and atomically publishes only after validation.
- CUDA capability detection is optional and local. The Google profile detector intentionally returns `unsupported` until a licensed, calibrated detector and temporal repair backend are supplied.
- CPU mode performs metadata/container cleanup only; it cannot report visible watermark removal. Invisible watermark status is always `unsupported` in M1.
- `desktop/packaging/` contains PyInstaller, Inno Setup, PowerShell build, checksum, and static smoke-test scripts. No model weights, FFmpeg Windows binaries, installers, or secrets are in source control.

## Verification performed on this development host

```text
QT_QPA_PLATFORM=offscreen PYTHONPATH=desktop /tmp/video-cleanup-venv/bin/python -c 'from frameflow_cleaner.ui import MainWindow; print(MainWindow.__name__)'
→ MainWindow

PYTHONPATH=desktop /tmp/video-cleanup-venv/bin/python -m pytest desktop/tests cleanup-worker/tests -q
→ 19 passed

npm test -- --run
→ 6 passed

npm run lint
→ passed

npm run build
→ passed
```

## Deliberately not asserted

- This macOS development host cannot produce or install the Windows x64 `.exe`; run `desktop/scripts/build-windows.ps1` and `desktop/scripts/smoke-windows.ps1` on Windows x64 with Inno Setup and licensed FFmpeg binaries.
- The Google visible-watermark CUDA adapter, its model weights, and its mask detector are not bundled. It remains disabled until non-commercial redistribution review, exact model hash pinning, and the multi-frame/residual Windows benchmark pass.
- No claim is made that hidden/invisible watermarks are removed.
- `ffmpeg`/`ffprobe` were not installed on this host, so no real MP4 derivative of the supplied video was generated during this source verification.
