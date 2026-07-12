# Frameflow Cleaner Windows — Source Verification

**Date:** 2026-07-12

## Implemented

- `desktop/frameflow_cleaner/` provides an offline PySide6 desktop shell, one-file drag/drop validation, an isolated JSON-lines worker, cancellation control, local reports, and output-folder-compatible naming.
- The worker preserves the source, writes a temporary derivative, invokes argv-safe FFmpeg commands, performs full decode validation, scans MP4 boxes for the known C2PA UUID, and atomically publishes only after validation.
- CUDA capability detection is optional and local. The supported 1280×720 landscape and 720×1280 portrait Google Omni profiles use Apache-2.0 `remove-ai-watermarks` 0.14.1 detector/alpha assets and a deterministic reverse-alpha repair; CUDA is not a prerequisite.
- CPU mode can report a Google visible result only after the profile match and residual scan pass. Invisible watermark status is always `unsupported` in M1.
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

## Google Omni profile calibration update

The supplied local 10-second Google Omni sample was checked with the release
dependency on this host. The detector examined 12 distributed frames and
matched 10, returning ROI `(1136, 576, 48, 48)` with a median template score
of `0.829`. The CPU profile gate therefore enters the repair path. The
development host's OpenCV build cannot create an MP4 `mp4v` writer, so this
host did not produce a repaired derivative; the Windows CI installer build is
the remaining executable packaging gate.

```text
PYTHONPATH=desktop .venv-remove-ai-watermarks/bin/python -m pytest desktop/tests -q
→ 13 passed
```

## Deliberately not asserted

- This macOS development host cannot produce or install the Windows x64 `.exe`; run `desktop/scripts/build-windows.ps1` and `desktop/scripts/smoke-windows.ps1` on Windows x64 with Inno Setup and licensed FFmpeg binaries.
- The visible profile is deliberately limited to Google Omni 1280×720 and 720×1280 lower-right layouts. The 1280×720 sample has been detector-calibrated locally; a supplied 720×1280 sample remains the release acceptance fixture for portrait verification. Non-matching resolution, position, or design is not treated as a supported visible-removal case.
- No claim is made that hidden/invisible watermarks are removed.
- `ffmpeg`/`ffprobe` were not installed on this host, so no real MP4 derivative of the supplied video was generated during this source verification.
