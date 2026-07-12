# Frameflow Cleaner — Windows Offline Desktop Design

**Date:** 2026-07-12

**Status:** Source implementation complete on 2026-07-12; Windows installer build and GPU backend calibration remain Windows-host acceptance gates

**Project:** Frameflow Cleaner
**Purpose:** Non-commercial research, offline Windows utility

## 1. Decision

Replace the cloud-cleanup path for this use case with one self-contained Windows x64 desktop application. A user installs one `Frameflow-Cleaner-Setup-x64.exe`, drags a local video into its window, and receives a separate derivative MP4 plus a machine-readable report. The application does not require a web page, account, Vercel, Google Cloud, or video upload.

The release is a **GPU-capable package with a safe CPU fallback**:

- an NVIDIA GPU with a compatible driver enables the Google Omni visible-watermark research adapter;
- without a compatible GPU, the application still performs local safe-container metadata cleaning and validation;
- it never reports a visible or invisible watermark as removed unless that individual post-condition is verified.

## 2. Scope and non-goals

### In scope

- Windows 10/11 x64 only.
- Drag-and-drop `.mp4` and `.mov` inputs; output is a new `.mp4` beside the input.
- Google Omni/Gemini-style lower-right visible mark only, when detector confidence and CUDA validation gates pass.
- Local metadata/provenance cleaning through a freshly written FFmpeg MP4, full decode, and container/provenance scan.
- A JSON report with independent visible / invisible / metadata outcomes.
- Original file preservation, cancellation, clear error recovery, and local logs.

### Explicitly out of scope

- Any web UI, cloud job, login, upload, telemetry, or remote update check in the MVP.
- Generic visible watermark removal, stock-photo/paid-preview watermark removal, cropping-only workarounds, or platform-evasion features.
- A claim that arbitrary invisible watermarks, including SynthID, can be removed.
- macOS, Linux, mobile, batch folders, queueing, editing tools, or custom user masks in the MVP.

## 3. User experience

The initial window is intentionally single-purpose:

```text
┌──────────────────────────────────────────────┐
│              Frameflow Cleaner               │
│                                              │
│       Drag an MP4 or MOV here to clean        │
│                                              │
│      All processing remains on this PC.       │
└──────────────────────────────────────────────┘
```

Dropping one file immediately starts a job. The window switches to a stage display:

```text
Analysing video                 complete
Checking Google visible mark    complete / not applicable / unsupported
GPU temporal repair             running / skipped
Rewriting MP4 and metadata      running
Decoding and validating output  running
```

The completion screen displays only factual per-stage outcomes, a short limitation sentence, and three actions:

1. **Open cleaned video**
2. **Open result folder**
3. **View report**

The default output paths are:

```text
<input-name>.cleaned.mp4
<input-name>.cleanup-report.json
```

The original input is read-only from the application’s point of view and is never renamed, deleted, or overwritten.

## 4. Result vocabulary

The application has no global “all clean” badge. It reports the following independently.

| Stage | Possible result | Meaning |
|---|---|---|
| Google visible watermark | `verified` | Multi-frame detection, repair, residual scan, temporal checks, and output decode passed. |
| Google visible watermark | `not_applicable` | Input did not match the Google profile. |
| Google visible watermark | `unsupported` | CUDA/backend/license preconditions were unavailable; video pixels were not modified for this purpose. |
| Google visible watermark | `attempted_unverified` / `failed` | A backend ran but did not meet the publish gate; no visible-removal success is asserted. |
| Metadata/provenance | `verified` | New container passed metadata/provenance checks and full decode. |
| Metadata/provenance | `failed` | No derivative is published. |
| Invisible watermark | `unsupported` | M1 has no compatible model-specific detector and therefore makes no removal assertion. |

If visible repair is unsupported or unverified but metadata cleaning succeeds, the derivative may still be written; its report makes the limitation explicit.

## 5. Architecture

Use the smallest practical Windows-native stack: **PySide6 + Python worker + FFmpeg + PyInstaller + Inno Setup**. Electron, Tauri, localhost services, and browser integration are deliberately excluded.

```text
PySide6 desktop UI
    │ JSON-lines progress/cancel protocol
    ▼
Isolated worker process
    ├── probe and safety policy
    ├── Google marker detector / mask consensus
    ├── CUDA temporal repair adapter (optional)
    ├── FFmpeg single final MP4 encode
    ├── provenance/metadata validator
    └── report writer and atomic publish
```

The UI never imports CUDA, FFmpeg, or model code. It starts a worker subprocess with a job manifest and renders only structured progress messages. This keeps UI failures, GPU out-of-memory errors, and codec errors from taking down the desktop shell.

### Proposed repository layout

```text
desktop/
├── pyproject.toml
├── app/
│   ├── main.py                 # PySide6 startup
│   ├── ui/                     # Drop zone, stage display, result screen
│   ├── domain/                 # Job, status, report, validation contracts
│   ├── pipeline/               # Orchestration; no PySide imports
│   ├── adapters/
│   │   ├── ffmpeg.py           # argv-safe probing, encode, full decode
│   │   ├── google_marker.py    # profile/versioned detector and mask consensus
│   │   ├── temporal_repair.py  # CUDA adapter boundary
│   │   └── provenance.py       # ISO-BMFF/C2PA/JUMBF and tag scans
│   └── worker.py               # JSON-lines worker entrypoint
├── resources/
│   ├── ffmpeg/
│   ├── models/
│   └── licenses/
├── packaging/
│   ├── frameflow-cleaner.spec  # PyInstaller definition
│   └── installer.iss           # Inno Setup definition
└── tests/
```

The existing `cleanup-worker/cleanup_worker/media.py` contract is reused or extracted into the new framework-neutral `domain`/`adapters` boundary. No cloud-control code is packaged.

## 6. Processing pipeline

### 6.1 Preflight

1. Canonicalise and read the selected local path without modifying it.
2. Probe streams with `ffprobe`; reject files with no video stream, zero duration, unreadable containers, or unsupported excessive limits.
3. Detect CUDA availability, GPU name, driver compatibility, free memory, and packaged model presence. This information is recorded in the report, not sent anywhere.
4. Create a unique local job directory under `%LOCALAPPDATA%\FrameflowCleaner\jobs\<uuid>`. Temp data never shares the source directory.

MVP limits: one video at a time, maximum 120 seconds and 4K input. The app can lower the repair ROI resolution but never silently changes the delivered video dimensions.

### 6.2 Google visible watermark profile

The initial profile is only for the reviewed Google Omni/Gemini lower-right marker. The detector samples at least 12 evenly distributed frames, evaluates a normalized lower-right candidate region, and requires all of the following before repair:

- at least 8 valid samples;
- mask placement consensus of at least 0.90;
- a stable candidate bounding box across samples;
- a profile-version match recorded in the report.

If any gate fails, the visible stage is `not_applicable` or `unsupported`; the app does not guess or crop content away.

### 6.3 CUDA temporal repair

For a matched profile and compatible NVIDIA GPU, the worker creates a padded ROI mask and repairs only that ROI. It chunks the sequence with overlap, processes the crop using FP16 CUDA video inpainting, then composits the repaired crop back into each frame. The final audio/video is encoded only once after all frame work has completed.

The initial research adapter is a separately calibrated integration of a general video-inpainting model such as [ProPainter](https://github.com/sczhou/ProPainter), not copied “watermark removal” code. Its repository requires CUDA and lists a non-commercial S-Lab license; it also removed watermark-removal demos. Before distribution, the implementation must verify that code, weights, and redistribution terms allow inclusion in the offline research installer, include required attribution/license text, and pin exact model hashes.

If GPU memory is insufficient or the adapter errors, the worker discards its pixel-modified temp output, reports `unsupported` or `attempted_unverified`, and continues only with safe metadata processing if that mode remains valid. There is no CPU single-frame inpainting fallback.

### 6.4 Container and metadata cleaning

The worker writes a new MP4 through FFmpeg with explicit intended video/audio stream maps, no subtitles/data streams by default, stripped global/stream/chapter metadata, and `+faststart`. It preserves duration, dimensions, rotation, display aspect, and colour fields where applicable.

It must never delete MP4 boxes in place and must never use `remove_ai_watermarks.remove_ai_metadata()` for MP4 writes. The reviewed implementation can invalidate media chunk offsets after removing a top-level provenance box.

### 6.5 Publish gate

Before atomic publication, the worker performs:

1. container probe and expected stream checks;
2. full `ffmpeg -v error -xerror -i output -f null -` decode;
3. duration/dimension/timing tolerance checks;
4. global, stream, chapter, and known AI-provenance tag scan;
5. C2PA/JUMBF/known provenance UUID scan on the new container;
6. for a visible-repair candidate, sampled residual detection and temporal seam/flicker metrics.

Failure removes only temp output and produces a report with a bounded error code. Success moves the completed derivative atomically to the destination and writes the report alongside it.

## 7. Packaging and installation

The deliverable is one signed Windows installer:

```text
Frameflow-Cleaner-Setup-x64.exe
```

It contains the PyInstaller executable, Python runtime, PySide6 resources, FFmpeg/ffprobe, CUDA-capable PyTorch dependencies, model weights, attributions, and the Inno Setup uninstall entry. It is expected to be large (roughly 3–6 GB); this is the trade-off for fully offline first use.

The installer checks Windows x64, write access, free disk, and NVIDIA driver availability. NVIDIA drivers are not redistributed; the bundled CUDA user-space runtime requires a compatible already-installed driver. A machine without a compatible NVIDIA GPU can still install and run metadata cleaning; the UI explains why visible repair is unavailable.

The release process builds in a clean Windows x64 environment, produces a SHA-256 checksum and a software-bill-of-materials file, scans the final installer, then signs it with an Authenticode certificate. An unsigned internal research build may show a Windows SmartScreen warning and must not be presented as a production-ready public installer.

## 8. Privacy, safety, and diagnostics

- All video frames, masks, weights, reports, and logs remain local.
- No network client, update check, analytics SDK, browser API, local HTTP listener, or telemetry is included in the MVP.
- Logs contain local job IDs, stage/error codes, hardware summaries, and paths; they never include video frames or file contents.
- The UI presents the non-commercial research notice, model attribution, and an honest per-stage report.

## 9. Tests and acceptance criteria

### Automated tests

- Unit: path safety, state transitions, FFmpeg argv construction, cancellation, report schema, detector consensus, and no output-overwrite policy.
- Fixture integration: clean a consented Google sample; verify original hash unchanged, output full decode, metadata/provenance scan, and report schema.
- GPU adapter: mock CUDA success/failure/OOM; verify fallback never labels a result `verified`.
- Packaging smoke: install/uninstall in a clean Windows VM, launch without a development Python install, drag a fixture, and open result/report.

### Release acceptance

1. On a supported NVIDIA Windows machine, the supplied 10-second 1280×720 Google sample produces an output whose original is unchanged, audio plays, and full decode passes.
2. The visible stage may be `verified` only when stored detector, residual, and temporal evidence passes thresholds.
3. The resulting container has no supported AI-provenance metadata / C2PA/JUMBF manifestation found by the validator.
4. A no-GPU machine finishes metadata cleaning and reports visible `unsupported`; it must not create an unverifiable “clean” claim.
5. All outputs and reports work with the network disabled.

## 10. Delivery phases

1. **Offline core:** PySide6 drag/drop app, current safe FFmpeg core, report, CPU behavior, tests.
2. **Google GPU adapter:** marker profile, CUDA preflight, temporal repair integration, publish gate, calibrated sample benchmark.
3. **Windows distribution:** immutable core bundle and, only after license/validation approval, model bundle; attribution/licenses, PyInstaller, Inno Setup, checksum/SBOM, signed installer.
4. **Research release gate:** fresh Windows NVIDIA machine validation, repeatability test, user-facing limitations review.

MVP completion means phases 1 and 3 are stable and phase 2 is enabled only if its validation/redistribution gates pass. The absence of a validated GPU adapter is reported honestly, not hidden by a weaker fallback.
