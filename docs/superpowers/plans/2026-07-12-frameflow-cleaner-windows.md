# Frameflow Cleaner Windows Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a self-contained Windows x64 desktop application that accepts one dropped local MP4/MOV, preserves it, creates a safe cleaned MP4 and JSON evidence report, and conditionally enables validated Google lower-right visible-mark repair on CUDA.

**Architecture:** A PySide6 shell starts a separate JSON-lines Python worker. Framework-neutral domain/pipeline code owns all cleanup decisions; FFmpeg, CUDA detection, and the Google repair adapter are replaceable adapters. The user interface never imports GPU/model code and never uploads media.

**Tech Stack:** Python 3.11, PySide6, FFmpeg/ffprobe, OpenCV, PyInstaller, Inno Setup, pytest. CUDA repair is a feature-gated adapter, with model files deliberately omitted until redistribution/benchmark gates pass.

## Global Constraints

- Target Windows 10/11 x64 only; develop/test pure Python logic on macOS when Windows binaries are unavailable.
- One input at a time; accept `.mp4` and `.mov`, maximum 120 seconds; write `<stem>.cleaned.mp4` and `<stem>.cleanup-report.json` without overwriting source.
- No browser, localhost server, cloud API, account, telemetry, auto-update, or media upload.
- FFmpeg must be invoked with argv arrays; write a new `.partial` output then atomically publish only after validation.
- The Google visible stage can be `verified` only after 8+ samples, >=0.90 mask consensus, residual <=0.05, and temporal evidence.
- CPU mode must never use a single-frame visual repair fallback. It may perform metadata cleaning only and must state `unsupported` for Google visible repair.
- Invisible watermark M1 status is `unsupported`; no blanket “all clean” text may be added.
- Do not bundle a third-party CUDA model or its weights until license and Windows benchmark gates are explicitly satisfied.

---

### Task 1: Create the desktop package and immutable domain contracts

**Files:**
- Create: `desktop/pyproject.toml`
- Create: `desktop/frameflow_cleaner/__init__.py`
- Create: `desktop/frameflow_cleaner/domain.py`
- Create: `desktop/tests/test_domain.py`

**Interfaces:**
- Produces `Stage`, `ResultStatus`, `StageResult`, `CleanupReport`, `CleanupRequest`, `CleanupOutcome`, and `output_paths(source: Path) -> tuple[Path, Path]`.
- `CleanupRequest` takes `source: Path`, `destination: Path`, `report_path: Path`, `job_dir: Path`, and `cancel_event: Event`.

- [ ] **Step 1: Write failing tests for source preservation, output naming, and report serialization.**

```python
def test_output_paths_never_equal_source(tmp_path):
    source = tmp_path / "clip.mp4"
    output, report = output_paths(source)
    assert output.name == "clip.cleaned.mp4"
    assert report.name == "clip.cleanup-report.json"
    assert output != source
```

- [ ] **Step 2: Run the focused test.**

Run: `python -m pytest desktop/tests/test_domain.py -v`

Expected: FAIL because `frameflow_cleaner.domain` does not exist.

- [ ] **Step 3: Implement frozen result/report dataclasses and output path validation.**

```python
class ResultStatus(StrEnum):
    VERIFIED = "verified"
    NOT_APPLICABLE = "not_applicable"
    UNSUPPORTED = "unsupported"
    ATTEMPTED_UNVERIFIED = "attempted_unverified"
    FAILED = "failed"

def output_paths(source: Path) -> tuple[Path, Path]:
    return source.with_name(f"{source.stem}.cleaned.mp4"), source.with_name(f"{source.stem}.cleanup-report.json")
```

- [ ] **Step 4: Run the focused test.**

Run: `python -m pytest desktop/tests/test_domain.py -v`

Expected: PASS.

- [ ] **Step 5: Commit the package contract.**

Run: `git add desktop && git commit -m "feat: add desktop cleanup domain contracts"`

### Task 2: Add local preflight, executable discovery, and safe FFmpeg adapter

**Files:**
- Create: `desktop/frameflow_cleaner/ffmpeg.py`
- Create: `desktop/frameflow_cleaner/preflight.py`
- Create: `desktop/tests/test_ffmpeg.py`
- Create: `desktop/tests/test_preflight.py`

**Interfaces:**
- Consumes `CleanupRequest` and domain result types.
- Produces `find_binary(name: str) -> Path`, `probe(path: Path) -> MediaProbe`, `build_clean_command(source, partial, probe) -> list[str]`, and `validate_input(path: Path, probe: MediaProbe) -> None`.

- [ ] **Step 1: Write failing tests for `.mp4`/`.mov` acceptance, 120-second rejection, and argv-safe output commands.**

```python
def test_command_maps_only_video_and_audio(tmp_path):
    command = build_clean_command(tmp_path / "in;name.mp4", tmp_path / "out.mp4.partial", probe_720p())
    assert command[:2] == [str(find_binary("ffmpeg")), "-y"]
    assert "0:v:0" in command and "0:a?" in command
    assert "-map_chapters" in command and "-map_metadata" in command
```

- [ ] **Step 2: Run the focused tests.**

Run: `python -m pytest desktop/tests/test_ffmpeg.py desktop/tests/test_preflight.py -v`

Expected: FAIL because adapters do not exist.

- [ ] **Step 3: Implement resource-first binary lookup, ffprobe JSON parsing, max-duration/file-extension checks, clean-container command construction, full decode, and atomic `.partial` publication.**

```python
def find_binary(name: str) -> Path:
    bundled = Path(sys._MEIPASS) / "resources" / "ffmpeg" / f"{name}.exe" if hasattr(sys, "_MEIPASS") else None
    if bundled and bundled.exists(): return bundled
    found = shutil.which(name)
    if found: return Path(found)
    raise FileNotFoundError(f"{name} is not bundled")
```

- [ ] **Step 4: Run the focused tests.**

Run: `python -m pytest desktop/tests/test_ffmpeg.py desktop/tests/test_preflight.py -v`

Expected: PASS.

- [ ] **Step 5: Commit the adapter.**

Run: `git add desktop && git commit -m "feat: add desktop FFmpeg preflight"`

### Task 3: Implement local provenance scanning and report publishing

**Files:**
- Create: `desktop/frameflow_cleaner/provenance.py`
- Create: `desktop/frameflow_cleaner/reporting.py`
- Create: `desktop/tests/test_provenance.py`
- Create: `desktop/tests/test_reporting.py`

**Interfaces:**
- Produces `scan_isobmff(path: Path) -> ProvenanceScan`, `assert_clean_provenance(scan: ProvenanceScan) -> None`, and `write_report(path: Path, outcome: CleanupOutcome) -> None`.
- `ProvenanceScan` records top-level box types, UUID values, FFprobe tag findings, and chapter count.

- [ ] **Step 1: Write failing tests for C2PA UUID detection, known AI metadata markers, and atomic JSON report output.**

```python
def test_scan_flags_c2pa_uuid(tmp_path):
    sample = tmp_path / "manifest.mp4"
    sample.write_bytes(b"\x00\x00\x00\x18uuid" + C2PA_UUID_BYTES)
    assert scan_isobmff(sample).has_provenance is True
```

- [ ] **Step 2: Run the focused tests.**

Run: `python -m pytest desktop/tests/test_provenance.py desktop/tests/test_reporting.py -v`

Expected: FAIL because scanner and report writer do not exist.

- [ ] **Step 3: Implement a read-only ISO-BMFF box walker, provenance marker matcher, and UTF-8 report writer using a sibling `.partial` file plus `os.replace`.**

```python
def write_report(path: Path, outcome: CleanupOutcome) -> None:
    partial = path.with_suffix(path.suffix + ".partial")
    partial.write_text(json.dumps(outcome.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(partial, path)
```

- [ ] **Step 4: Run the focused tests.**

Run: `python -m pytest desktop/tests/test_provenance.py desktop/tests/test_reporting.py -v`

Expected: PASS.

- [ ] **Step 5: Commit the provenance/report layer.**

Run: `git add desktop && git commit -m "feat: add local provenance reports"`

### Task 4: Add CUDA capability detection and Google visible profile gate

**Files:**
- Create: `desktop/frameflow_cleaner/cuda.py`
- Create: `desktop/frameflow_cleaner/google_visible.py`
- Create: `desktop/tests/test_cuda.py`
- Create: `desktop/tests/test_google_visible.py`

**Interfaces:**
- Produces `CudaCapability(available, device_name, free_memory_mb, reason)`, `detect_cuda() -> CudaCapability`, `GoogleProfileDetector.detect(source: Path) -> GoogleDetection`, and `visible_gate(detection, cuda) -> StageResult`.
- `GoogleDetection` requires `sampled_frames`, `consensus_ratio`, `roi`, and `profile_version`.

- [ ] **Step 1: Write failing tests for no-CUDA result, insufficient-memory result, confidence threshold, and non-Google no-op.**

```python
def test_visible_gate_requires_eight_samples_and_consensus():
    result = visible_gate(GoogleDetection(7, 0.95, (1, 2, 3, 4), "google-omni-v1"), gpu_available())
    assert result.status is ResultStatus.NOT_APPLICABLE
```

- [ ] **Step 2: Run the focused tests.**

Run: `python -m pytest desktop/tests/test_cuda.py desktop/tests/test_google_visible.py -v`

Expected: FAIL because CUDA/profile modules do not exist.

- [ ] **Step 3: Implement a dependency-free CUDA probe using optional `torch`, and a deterministic profile gate. The detector must return `unsupported` when an optional OpenCV/template resource is absent; it must not alter source frames.**

```python
def detect_cuda() -> CudaCapability:
    try:
        import torch
        if not torch.cuda.is_available(): return CudaCapability(False, None, 0, "CUDA 不可用")
        free, _ = torch.cuda.mem_get_info()
        return CudaCapability(True, torch.cuda.get_device_name(0), free // 1024 // 1024, None)
    except ImportError:
        return CudaCapability(False, None, 0, "未安装 CUDA 运行时")
```

- [ ] **Step 4: Run the focused tests.**

Run: `python -m pytest desktop/tests/test_cuda.py desktop/tests/test_google_visible.py -v`

Expected: PASS.

- [ ] **Step 5: Commit the feature gate.**

Run: `git add desktop && git commit -m "feat: add CUDA visible repair gate"`

### Task 5: Build the worker orchestration and JSON-lines protocol

**Files:**
- Create: `desktop/frameflow_cleaner/pipeline.py`
- Create: `desktop/frameflow_cleaner/worker.py`
- Create: `desktop/tests/test_pipeline.py`
- Create: `desktop/tests/test_worker.py`

**Interfaces:**
- `run_cleanup(request: CleanupRequest, emit: Callable[[ProgressEvent], None]) -> CleanupOutcome`.
- CLI: `python -m frameflow_cleaner.worker --job <job.json>` emits one JSON object per line with `event` equal to `stage`, `result`, or `error`.

- [ ] **Step 1: Write failing orchestration tests for ordered stages, CPU visible `unsupported`, invisible `unsupported`, metadata success, cancellation, and no publication after validation error.**

```python
def test_cpu_run_never_claims_visible_verified(request, fake_ffmpeg):
    outcome = run_cleanup(request, lambda _: None, cuda=CpuOnly(), media=fake_ffmpeg)
    assert outcome.visible.status is ResultStatus.UNSUPPORTED
    assert outcome.invisible.status is ResultStatus.UNSUPPORTED
```

- [ ] **Step 2: Run the focused tests.**

Run: `python -m pytest desktop/tests/test_pipeline.py desktop/tests/test_worker.py -v`

Expected: FAIL because pipeline/worker do not exist.

- [ ] **Step 3: Implement stage sequencing: preflight → visible gate → optional temporal adapter → clean-container → provenance/full-decode validation → atomic video/report publication. Keep the temporal adapter interface disabled by default and return `unsupported` until an approved calibrated backend is installed.**

```python
def run_cleanup(request, emit, *, cuda=detect_cuda(), media=FFmpegMedia(), repair=None):
    emit(ProgressEvent(Stage.PROBING, "分析视频"))
    probe = media.probe(request.source)
    visible = visible_gate(detector.detect(request.source), cuda)
    if visible.status is ResultStatus.VERIFIED and repair is None:
        visible = StageResult(ResultStatus.UNSUPPORTED, "未安装已校准的时序修复后端")
    invisible = StageResult(ResultStatus.UNSUPPORTED, "M1 未安装模型特异检测器")
    # encode, validate, then publish only after all required checks
```

- [ ] **Step 4: Run the focused tests.**

Run: `python -m pytest desktop/tests/test_pipeline.py desktop/tests/test_worker.py -v`

Expected: PASS.

- [ ] **Step 5: Commit worker orchestration.**

Run: `git add desktop && git commit -m "feat: add offline cleanup worker"`

### Task 6: Implement the minimal PySide6 drag-and-drop application

**Files:**
- Create: `desktop/frameflow_cleaner/ui.py`
- Create: `desktop/frameflow_cleaner/main.py`
- Create: `desktop/tests/test_ui_helpers.py`

**Interfaces:**
- `accept_drop(paths: list[str]) -> Path | None` accepts exactly one local `.mp4` or `.mov`.
- `WorkerController.start(source: Path)`, `WorkerController.cancel()`, and Qt signals `progress(ProgressEvent)`, `finished(CleanupOutcome)`, `failed(str)`.

- [ ] **Step 1: Write failing pure-helper tests for one-file acceptance, extension rejection, and source output naming.**

```python
def test_accept_drop_rejects_multiple_or_non_video(tmp_path):
    assert accept_drop([str(tmp_path / "a.mp4"), str(tmp_path / "b.mp4")]) is None
    assert accept_drop([str(tmp_path / "a.txt")]) is None
```

- [ ] **Step 2: Run the focused test.**

Run: `python -m pytest desktop/tests/test_ui_helpers.py -v`

Expected: FAIL because UI helper does not exist.

- [ ] **Step 3: Implement a single-window `QMainWindow`: drop zone, five-stage progress list, cancel button, outcome cards, and output-folder/report actions. Run the worker with `QProcess`; never execute cleanup on the UI thread.**

```python
class MainWindow(QMainWindow):
    def dragEnterEvent(self, event):
        if accept_drop([url.toLocalFile() for url in event.mimeData().urls()]): event.acceptProposedAction()
    def dropEvent(self, event):
        source = accept_drop([url.toLocalFile() for url in event.mimeData().urls()])
        if source: self.controller.start(source)
```

- [ ] **Step 4: Run pure UI tests and a headless import check.**

Run: `python -m pytest desktop/tests/test_ui_helpers.py -v && QT_QPA_PLATFORM=offscreen python -c "from frameflow_cleaner.ui import MainWindow"`

Expected: PASS.

- [ ] **Step 5: Commit the desktop shell.**

Run: `git add desktop && git commit -m "feat: add Windows drag-and-drop UI"`

### Task 7: Add Windows resources, packaging, and offline documentation

**Files:**
- Create: `desktop/resources/licenses/THIRD_PARTY_NOTICES.md`
- Create: `desktop/packaging/frameflow-cleaner.spec`
- Create: `desktop/packaging/installer.iss`
- Create: `desktop/scripts/build-windows.ps1`
- Create: `desktop/scripts/smoke-windows.ps1`
- Create: `desktop/README.md`
- Modify: `.vercelignore`

**Interfaces:**
- `build-windows.ps1` creates `desktop/dist/Frameflow-Cleaner-Setup-x64.exe` and `.sha256`.
- `smoke-windows.ps1 -Installer <path> -Fixture <path>` installs silently, invokes worker/UI check, and validates output/report existence.

- [ ] **Step 1: Write a PowerShell static-contract test that asserts PyInstaller includes FFmpeg resource entries, installer writes only `%LOCALAPPDATA%`, and no cloud URL appears in packaged source.**

```powershell
Select-String -Path desktop/packaging/installer.iss -Pattern "DefaultDirName={localappdata}" | Should -Not -BeNullOrEmpty
Select-String -Path desktop -Pattern "https://" -Exclude *.md | Should -BeNullOrEmpty
```

- [ ] **Step 2: Run the static check where PowerShell is available; on macOS, document it as Windows-CI-only.**

Run: `pwsh -File desktop/scripts/smoke-windows.ps1 -StaticOnly`

Expected: PASS on Windows; skipped locally if `pwsh` is unavailable.

- [ ] **Step 3: Add PyInstaller data/binary collection for `resources/ffmpeg`, an Inno Setup script with x64/Windows-version checks and no network actions, and a build script that fails when FFmpeg binaries/model manifests are absent.**

```powershell
pyinstaller --noconfirm desktop/packaging/frameflow-cleaner.spec
& $env:ISCC desktop/packaging/installer.iss
Get-FileHash desktop/dist/Frameflow-Cleaner-Setup-x64.exe -Algorithm SHA256 |
  Select-Object -ExpandProperty Hash | Set-Content desktop/dist/Frameflow-Cleaner-Setup-x64.exe.sha256
```

- [ ] **Step 4: Write the offline user guide, hardware limitations, licensing gate, and Windows build/smoke instructions.**

- [ ] **Step 5: Run Python test suite and static packaging checks.**

Run: `python -m pytest desktop/tests -v`

Expected: PASS; Windows installer execution remains a Windows/CI acceptance task.

- [ ] **Step 6: Commit packaging artifacts.**

Run: `git add desktop .vercelignore && git commit -m "build: add Windows offline installer scripts"`

### Task 8: Verification report and design status update

**Files:**
- Create: `docs/superpowers/reports/2026-07-12-frameflow-cleaner-windows-verification.md`
- Modify: `docs/superpowers/specs/2026-07-12-frameflow-cleaner-windows-design.md`

**Interfaces:**
- Verification report records exact passed tests, intentionally disabled CUDA repair state, and Windows-only installer acceptance command.

- [ ] **Step 1: Run all desktop Python tests and existing cleanup-worker tests.**

Run: `python -m pytest desktop/tests cleanup-worker/tests -v`

Expected: PASS for all pure-Python tests.

- [ ] **Step 2: Run lint/build checks for unchanged Next.js application.**

Run: `npm test -- --run && npm run lint && npm run build`

Expected: PASS.

- [ ] **Step 3: Write verification evidence and update design status to “source implementation complete; Windows binary build pending Windows host/CI”.**

- [ ] **Step 4: Verify no secrets, CUDA weights, generated installers, or temp job files are tracked.**

Run: `git status --short && git diff --check`

Expected: source/docs only; no `.env`, model weights, or `dist` binary.

- [ ] **Step 5: Commit verification documentation.**

Run: `git add docs/superpowers && git commit -m "docs: verify Windows cleaner source"`

## Plan self-review

- **Spec coverage:** Tasks 1–3 implement offline source preservation, safe MP4/provenance validation, and reports; Tasks 4–5 enforce CUDA/visible/invisible truthfulness; Task 6 implements one-file drag/drop UI; Task 7 covers the single Windows installer; Task 8 records cross-platform verification.
- **Deliberate scope:** A model weight is not bundled or enabled until license and calibrated benchmark checks pass. This is required by the spec and prevents false visible-removal claims.
- **Consistency:** All tasks use `CleanupRequest`, `CleanupOutcome`, `StageResult`, `ResultStatus`, and `.partial` publication. UI talks only to `worker.py`, not to adapters directly.
- **No placeholders:** Commands, file paths, interfaces, expected results, and terminal conditions are stated for every task.
