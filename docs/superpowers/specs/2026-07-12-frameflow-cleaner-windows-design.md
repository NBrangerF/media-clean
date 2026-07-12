# Frameflow Cleaner — Windows Offline Desktop Design

**Date:** 2026-07-12

**Status:** Google Omni 1280×720 and 720×1280 profile implementation complete on 2026-07-12; Windows installer build remains the release acceptance gate

**Project:** Frameflow Cleaner
**Purpose:** Non-commercial research, offline Windows utility

## 1. Decision

Replace the cloud-cleanup path for this use case with one self-contained Windows x64 desktop application. A user installs one `Frameflow-Cleaner-Setup-x64.exe`, drags a local video into its window, and receives a separate derivative MP4 plus a machine-readable report. The application does not require a web page, account, Vercel, Google Cloud, or video upload.

The release is a **CPU-first package with optional GPU diagnostics**:

- the calibrated Google Omni reverse-alpha repair runs locally on CPU or GPU;
- NVIDIA/CUDA capability is recorded locally for diagnostics and future research adapters, but is not a prerequisite for this profile;
- it never reports a visible or invisible watermark as removed unless that individual post-condition is verified.

## 2. Scope and non-goals

### In scope

- Windows 10/11 x64 only.
- Drag-and-drop `.mp4` and `.mov` inputs; output is a new `.mp4` beside the input.
- Google Omni/Gemini-style lower-right visible mark only, when either the fixed 1280×720 landscape or 720×1280 portrait detector profile and residual validation gates pass.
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
Google Omni alpha repair        running / skipped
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
| Google visible watermark | `verified` | Multi-frame detection, reverse-alpha repair, residual scan, and output decode passed. |
| Google visible watermark | `not_applicable` | Input did not match the Google profile. |
| Google visible watermark | `unsupported` | The calibrated detector/assets were unavailable; video pixels were not modified for this purpose. |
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
    ├── calibrated Google Omni reverse-alpha adapter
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
│   │   ├── google_visible.py   # Calibrated reverse-alpha profile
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
3. Detect CUDA availability, GPU name, driver compatibility, and free memory. This information is diagnostic-only and is recorded in the report, not sent anywhere.
4. Create a unique local job directory under `%LOCALAPPDATA%\FrameflowCleaner\jobs\<uuid>`. Temp data never shares the source directory.

MVP limits: one video at a time, maximum 120 seconds and 4K input. The app can lower the repair ROI resolution but never silently changes the delivered video dimensions.

### 6.2 Google visible watermark profile

The initial profiles are only for the reviewed Google Omni/Gemini lower-right marker in 1280×720 and 720×1280 video. The detector samples 12 evenly distributed frames and evaluates the 48×48 candidate region against the reviewed alpha asset: `(1136, 576, 48, 48)` for landscape and `(576, 1136, 48, 48)` for portrait. It requires all of the following before repair:

- at least 8 valid samples;
- at least 8 alpha-template correlation scores of 0.45 or greater;
- median correlation stored as the profile confidence;
- a profile-version match recorded in the report.

If any gate fails, the visible stage is `not_applicable` or `unsupported`; the app does not guess or crop content away.

### 6.3 Google Omni reverse-alpha repair

For a matched profile, the worker repairs only the detected 48×48 ROI on every frame with the reviewed alpha asset: it reverses the observed white alpha composite, writes a temporary video-only stream, then uses FFmpeg to merge that stream with the source audio while stripping container metadata. This is deterministic and does not need CUDA, a model download, or generic image inpainting.

The implementation uses the Apache-2.0 `remove-ai-watermarks` 0.14.1 Gemini alpha asset and detector support. It does not call that project's MP4 metadata writer, because deleting MP4 boxes in place can invalidate chunk offsets. No generic watermark remover, user-supplied mask, crop workaround, or non-Google profile is enabled.

If the writer, residual scan, or final validation fails, the worker discards the repaired pixel output, reports `attempted_unverified` or `failed`, and continues only with safe metadata processing if that mode remains valid.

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
6. for a visible-repair candidate, sampled residual alpha-template detection.

Failure removes only temp output and produces a report with a bounded error code. Success moves the completed derivative atomically to the destination and writes the report alongside it.

## 7. Packaging and installation

The deliverable is one signed Windows installer:

```text
Frameflow-Cleaner-Setup-x64.exe
```

It contains the PyInstaller executable, Python runtime, PySide6 resources, FFmpeg/ffprobe, the reviewed Apache-2.0 profile asset, attributions, and the Inno Setup uninstall entry. It is expected to be hundreds of megabytes rather than a multi-gigabyte model bundle.

The installer checks Windows x64, write access, and free disk. It does not require, bundle, or redistribute NVIDIA drivers. A CPU-only machine can run both the calibrated Google profile and metadata cleaning.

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
- Google profile: exercise CPU/GPU diagnostic states; verify the profile is never `verified` without detector and residual evidence.
- Packaging smoke: install/uninstall in a clean Windows VM, launch without a development Python install, drag a fixture, and open result/report.

### Release acceptance

1. On a Windows x64 machine, supplied 10-second 1280×720 and 720×1280 Google samples produce outputs whose originals are unchanged, audio plays, and full decode passes.
2. The visible stage may be `verified` only when stored detector and residual evidence passes thresholds.
3. The resulting container has no supported AI-provenance metadata / C2PA/JUMBF manifestation found by the validator.
4. A CPU-only machine completes the calibrated profile; a non-matching video reports `not_applicable` and must not create an unverifiable “clean” claim.
5. All outputs and reports work with the network disabled.

## 10. Delivery phases

1. **Offline core:** PySide6 drag/drop app, current safe FFmpeg core, report, CPU behavior, tests.
2. **Google profile adapter:** marker profile, alpha asset integration, residual publish gate, calibrated sample benchmark.
3. **Windows distribution:** immutable core bundle, attribution/licenses, PyInstaller, Inno Setup, checksum/SBOM, signed installer.
4. **Research release gate:** fresh Windows NVIDIA machine validation, repeatability test, user-facing limitations review.

MVP completion means phases 1–3 are stable. Profiles outside the supported Google Omni 1280×720 and 720×1280 cases are reported honestly as not applicable, not approximated with a generic fallback.
