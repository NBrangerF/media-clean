# Video Watermark Cleanup Design

**Date:** 2026-07-11

**Status:** Approved in conversation; awaiting review of this written specification

**Project:** Frameflow AI Video Studio

**Purpose:** Non-commercial research

## 1. Summary

Frameflow will add one `清理水印` action to each completed video. The action creates an asynchronous cleanup job that can run after the Next.js application is deployed to Vercel.

The cleanup pipeline has three independently reported stages:

1. Remove the known Google Omni/Gemini visible watermark from Google-generated videos.
2. Attempt to weaken or remove invisible watermarks for videos from any model through a provider-aware adapter system.
3. Remove supported AI-provenance and nonessential descriptive metadata from videos from any model.

The stages have different evidence levels. Visible-watermark and metadata cleanup can be locally verified. Invisible-watermark cleanup may be marked `verified` only when a compatible detector or vendor oracle has tested the produced video. Running an attack without such a detector is reported as `attempted_unverified`, never as clean.

## 2. Context and Evidence

The existing application is a Next.js 16 video-generation studio deployed on Vercel. Generation jobs are submitted to the Wuyin provider, polled through `/api/status`, and stored in browser local storage. Completed provider responses contain the source video URL.

The reviewed Google sample has these properties:

- MP4, H.264 video, AAC audio;
- 1280×720, 24 fps, 240 frames, 10 seconds;
- a fixed Google four-point visible mark in all frames, approximately `x=1135..1184`, `y=575..624`;
- a valid Google C2PA manifest declaring `trainedAlgorithmicMedia` and application of an imperceptible SynthID watermark.

The installed `remove-ai-watermarks` 0.14.1 package is image-oriented:

- its `visible`, `invisible`, and `all` commands do not implement a video pipeline;
- its Gemini image detector can be reused as one signal when locating a visible mark;
- its image diffusion pipeline is not temporally consistent and must not be applied blindly to independent video frames;
- its MP4 metadata writer must not be used. On the reviewed sample it removes a 6,138-byte top-level C2PA `uuid` box without updating `stco` media offsets, leaving an undecodable MP4.

The supplied `video-clean-signature` bundle is a useful FFmpeg command-building reference, but its masking, generic dedupe transforms, and global metadata flag do not satisfy this specification by themselves.

## 3. Goals

### 3.1 User goals

- Add a single cleanup action to completed video cards.
- Preserve the original generated video and create a separate cleaned result.
- Support the workflow when the Next.js application is deployed to Vercel.
- Remove the Google Omni visible watermark with temporal stability.
- Run metadata cleanup for videos from every supported model.
- Run the best available invisible-watermark adapter for videos from every supported model.
- Show truthful, stage-specific evidence rather than a single ambiguous success state.

### 3.2 Engineering goals

- Keep long-running media processing outside Vercel Functions.
- Make cleanup jobs durable, idempotent, observable, retry-safe, and cancellable at stage boundaries.
- Avoid passing large media through Vercel Functions.
- Re-encode video no more than once in the normal path.
- Preserve duration, dimensions, frame timing, color characteristics, and required audio tracks unless an explicitly selected research adapter changes them.
- Publish only outputs that pass decode and integrity validation.

## 4. Non-goals

- No claim that every proprietary invisible watermark can always be removed.
- No automatic removal of visible watermarks from non-Google models in the first implementation.
- No stock-photo, copyright, or paid-preview watermark removal.
- No “dedupe” or platform-ranking evasion feature.
- No in-place overwrite of an original provider result.
- No claim that a file has literally zero metadata. Codec configuration, timestamps required for playback, color description, and structural MP4 boxes remain when necessary.

## 5. Terminology and Result Semantics

### 5.1 Metadata cleaned

`metadata=verified` means:

- no supported C2PA/JUMBF manifest is present;
- no supported XMP, IPTC, TC260, EXIF, QuickTime, global, stream, or chapter field identifies the source as AI-generated;
- no nonessential title, comment, author, creation-time, location, or provider tag remains;
- the output remains fully decodable.

This state does not require removal of codec-critical configuration or neutral encoder structures.

### 5.2 Visible watermark cleaned

`visible=verified` means:

- the video is known to come from Google Omni/Gemini;
- all sampled and full-scan frames are negative under the local residual detector;
- no frame was skipped because detection failed;
- temporal-artifact checks are within the accepted threshold;
- the output passed human review on the research fixture set before the pipeline version was promoted.

### 5.3 Invisible watermark status

The only allowed states are:

- `not_applicable`: no compatible signal or adapter exists and no generic attack was requested;
- `unsupported`: a known watermark family has no executable adapter;
- `attempted_unverified`: an attack ran, but no compatible detector validated the result;
- `still_detected`: a detector found the watermark after processing;
- `verified`: a compatible detector or vendor oracle tested the output and returned negative under the recorded validation protocol;
- `failed`: the adapter did not complete or its output failed integrity or quality validation.

An overall `全部验证通过` state is allowed only when every applicable stage is `verified` or `not_applicable` for an evidence-backed reason.

## 6. Chosen Architecture

### 6.1 Control and data planes

```text
Vercel Next.js UI/API
    │
    │ authenticated cleanup request
    ▼
Authenticated Cloud Run cleanup service
    ├── creates Firestore cleanup_job
    ├── accepts the source descriptor resolved by the authenticated Vercel API
    └── launches a Cloud Run Job
             │
             ├── downloads the source directly
             ├── stores source/checkpoints/output in private GCS
             ├── performs cleanup stages
             └── writes progress and evidence to Firestore
    ▲
    │ status/result lookup with short-lived access URL
Vercel status API
```

Vercel remains the user-facing control plane. A small authenticated Cloud Run service performs short control operations: create a cleanup job, read status, request cancellation, and issue a short-lived result URL. Long media work runs as a Cloud Run Job.

Vercel authenticates to Google Cloud through workload identity federation using Vercel OIDC. No long-lived Google service-account JSON key is stored in Vercel.

Firestore is the durable job-state store. Private GCS is the media and checkpoint store. Cloud Run, Firestore, and GCS use the same Google Cloud region.

### 6.2 Why Cloud Run Jobs

- Media processing can exceed Vercel Function durations.
- Jobs provide explicit executions, retry limits, cancellation, logs, and GPU attachment.
- A failed client or Vercel request does not terminate the cleanup computation.
- CPU and GPU job definitions can be separated by milestone and cost profile.

### 6.3 Idempotency

The request idempotency key, available before the worker downloads the source, is:

```text
SHA256(provider_task_id + pipeline_version + normalized_settings)
```

Creating a cleanup request with an existing active or successful key returns the existing job. After staging, the worker records a separate artifact fingerprint containing `source_content_hash`, pipeline version, and normalized settings. Final objects use a deterministic job prefix and are published only after validation. Temporary objects include an attempt identifier and cannot overwrite a validated result.

## 7. Components and Interfaces

### 7.1 Next.js cleanup client

Responsibilities:

- render the cleanup action only when a job has a source video;
- submit the provider task ID and model, never an arbitrary source URL;
- persist the cleanup job ID with the existing browser job record;
- poll stage status through the Vercel API;
- render original and cleaned results separately;
- render stage-specific evidence and error messages.

### 7.2 Vercel cleanup API

Endpoints:

```text
POST /api/cleanup
GET  /api/cleanup/status?id=<cleanup_job_id>
POST /api/cleanup/cancel
```

All endpoints use the existing studio access-code check. `POST /api/cleanup` accepts only the existing provider task ID and model. The server re-fetches provider status and extracts the source URL; it does not trust a client-supplied URL.

The Vercel API sends that server-resolved source descriptor to the authenticated Cloud Run control service. The browser never receives authority to substitute a different processing source.

### 7.3 Cloud Run cleanup control service

Responsibilities:

- authenticate Vercel OIDC/IAM requests;
- validate job creation and status requests;
- create/read Firestore job documents;
- launch the correct Cloud Run Job definition;
- return a fresh short-lived result URL only after a successful job;
- restrict job execution to the requested job record.

### 7.4 Cleanup worker

The worker is a Python application packaged with pinned FFmpeg/FFprobe and Python dependencies. It exposes no public processing endpoint. A job receives a cleanup job ID and resolves all remaining configuration from Firestore.

Worker stages:

```text
queued
→ staging
→ probing
→ visible_google
→ invisible_attack
→ encoding
→ metadata_clean
→ validating
→ succeeded | failed | cancelled
```

Each stage records timestamps, pipeline versions, input/output hashes, diagnostics, and a sanitized error when applicable.

## 8. Media Pipeline

### 8.1 Staging and probing

1. Download the server-resolved provider URL with redirect, content-length, timeout, and private-network protections.
2. Compute a SHA-256 content hash while downloading.
3. Run FFprobe and record streams, codec, dimensions, frame rate/time base, duration, rotation, sample aspect ratio, pixel format, color metadata, audio layout, and chapters.
4. Reject unsupported or unsafe inputs before expensive work using configured duration, byte-size, frame-count, and pixel-budget limits.
5. Inspect C2PA and provider metadata before any stripping so the invisible adapter registry can use provenance signals.

### 8.2 Google visible-watermark stage

This stage runs only when the server-side generation record identifies the model as Google Omni/Gemini.

1. Sample frames across the entire video, including the first and last second and each detected scene.
2. Run the existing Gemini detector only inside the expected bottom-right search region.
3. Cluster detections by normalized position and size; discard outliers elsewhere in the frame.
4. Produce one consensus geometry per scene. When a scene-specific result is weak, fall back to the preceding trusted anchor or the resolution-specific Google profile. Never run unrestricted full-frame forced removal.
5. Build a fixed footprint mask including the faint halo.
6. Apply the first validated backend in this order:
   - calibrated reverse-alpha reconstruction when a profile has passed fixture validation;
   - cropped temporal video inpainting for the lower-right region, using ProPainter under its non-commercial research license;
   - MI-GAN/cv2 only as an explicit fallback when quality validation passes.
7. Feather the reconstructed crop into the full frame without changing pixels outside the bounded repair region.
8. Run residual detection across every output frame and calculate temporal consistency in the repaired region.

The implementation must not spawn one CLI process per frame. Models and templates are loaded once per job, and frame data is streamed or processed in bounded chunks.

### 8.3 Invisible-watermark stage

The stage is an adapter registry, not a universal remover:

```text
InvisibleAdapter
  detect_before(source, evidence) -> DetectionResult
  attack(source, settings, checkpoints) -> AttackResult
  verify_after(output, protocol) -> VerificationResult
```

Registry selection uses intact pre-clean metadata, provider identity, codec, and results from open detectors.

Milestone M1 ships the registry, state model, evidence report, and safe unsupported/unverified behavior. It does not apply destructive transforms merely to make a status appear successful.

Milestone M2 adds researched adapters:

- open watermark families with available detectors;
- a WatermarkAttacker-derived regeneration baseline under its MIT license;
- an optional Google SynthID research profile, evaluated against the Gemini/SynthID oracle before promotion;
- separate visual and audio adapters when a provider embeds watermarks in both tracks.

Independent per-frame diffusion is not a production adapter. Any learned attack must add temporal conditioning or stabilization and pass temporal-quality gates.

Pixel-domain adapters produce a bounded lossless intermediate frame or segment representation for the shared encoder. They do not independently create another lossy video encode, preserving the one-final-encode contract.

### 8.4 Single encode and clean-container output

The normal path performs one final video encode after all pixel-domain stages. Audio is stream-copied unless an enabled audio-watermark adapter explicitly creates a replacement audio stream.

The final MP4 is created by FFmpeg as a new container. It must not be produced by deleting bytes or boxes from the original file. The mux operation:

- maps only intended video and audio tracks;
- disables copying of global, stream, program, and chapter metadata;
- removes chapters and nonessential attachments/data tracks;
- preserves required timing, orientation, aspect, and color information;
- does not use the installed package's MP4 `remove_ai_metadata()` writer.

## 9. Validation and Quality Gates

No output is published until all mandatory validation gates pass.

### 9.1 Media integrity

- FFprobe succeeds on the final file.
- A full decode to a null sink reports no errors.
- Expected duration, frame count/time base, dimensions, orientation, and required audio tracks match policy.
- Audio/video duration drift stays below the configured tolerance.
- Output is nonempty and its SHA-256 hash is recorded.

### 9.2 Visible-watermark quality

- no residual Google mark is detected in any frame;
- no unrestricted false-positive region was modified;
- pixels outside the bounded repair region meet a near-lossless difference threshold;
- temporal warping/error and local flicker metrics meet the fixture threshold;
- representative fast-motion, bright-background, dark-background, and scene-cut frames pass human review before a pipeline release is promoted.

### 9.3 Metadata evidence

Validation uses multiple independent readers:

- `c2patool` or the C2PA SDK for manifest presence;
- ExifTool for QuickTime/XMP/EXIF and stream-visible fields;
- FFprobe for global, stream, program, and chapter tags;
- a bounded BMFF box scan for unexpected C2PA/JUMBF/AI-label UUID boxes.

The allowlist retains only structural and playback-critical values. A successful metadata check from `remove-ai-watermarks` alone is insufficient.

### 9.4 Invisible-watermark evidence

- an adapter without a compatible detector returns `attempted_unverified`;
- a detector-positive output returns `still_detected` and is never promoted as clean;
- proprietary external-oracle validation records the protocol, date, source segment coverage, and result;
- perceptual quality and temporal metrics must pass even when the detector is negative.

## 10. Error Handling and Recovery

- Deterministic failures such as unsupported codec, invalid media, exceeded limits, or validation failure are not retried automatically.
- Transient download, storage, and infrastructure failures receive bounded exponential-backoff retries.
- GPU OOM is recorded with the stage and profile; one configured lower-memory retry is allowed when it does not weaken the evidence contract.
- Cancellation is checked between chunks and stages. Partial files remain private and are deleted by lifecycle policy.
- Final publication is atomic: validate a temporary object, then copy/promote it to the deterministic result object.
- Original provider media is never modified.

## 11. Security and Privacy

- Client cleanup requests never contain an arbitrary media URL.
- Server-resolved downloads allow only HTTP(S), block private/link-local addresses, bound redirects, and enforce byte/time limits.
- GCS buckets and Firestore data are private.
- Cloud Run worker identities have least-privilege access to their job prefixes and documents.
- Result access uses short-lived URLs returned through the authenticated status endpoint.
- Logs omit access codes, provider API keys, signed query strings, and full media URLs.
- Source media, checkpoints, failed attempts, and audit records have explicit retention policies.

## 12. UI Design

Each completed job card gains one secondary action: `清理水印`.

During processing, the card shows a compact stage label and progress indicator. The original video remains playable. A successful result adds a separate cleaned-video player and actions for opening or downloading the cleaned result.

The evidence summary displays:

```text
可见水印       已验证 / 不适用 / 失败
Metadata       已验证 / 失败
Invisible      已验证 / 已执行未验证 / 仍检测到 / 不支持 / 失败
```

The UI never converts `attempted_unverified` into a green all-clean state. Technical diagnostics remain behind a details disclosure so the default card stays simple.

## 13. Deployment Configuration

Vercel variables:

```text
WUYIN_API_KEY
STUDIO_ACCESS_CODE
CLEANUP_SERVICE_URL
GCP_WORKLOAD_IDENTITY_PROVIDER
GCP_SERVICE_ACCOUNT
```

Google Cloud resources:

- authenticated Cloud Run cleanup control service;
- CPU Cloud Run Job for metadata-only and validated CPU cleanup profiles;
- GPU Cloud Run Job for Google temporal inpainting and M2 learned invisible-watermark adapters;
- private GCS bucket with lifecycle policies;
- Firestore database;
- Artifact Registry repositories;
- least-privilege runtime and Vercel-federated service accounts.

Model weights and exact revisions are pinned. Large weights are baked into a versioned image or loaded from same-region private storage, not downloaded from the public internet on every job.

## 14. Milestones

### M1: Verified standard cleanup

Deliver:

- one cleanup action in the existing queue;
- durable asynchronous cleanup jobs;
- Google-only visible-watermark cleanup with multi-frame consensus and temporal validation;
- safe FFmpeg clean-container metadata removal for all current models;
- output integrity, metadata, and visible-watermark evidence;
- invisible adapter interface and truthful unsupported/unverified states;
- Vercel and Google Cloud deployment documentation.

M1 is independently useful and releasable.

### M2: Invisible-watermark research adapters

Deliver:

- reproducible before/after watermark benchmark fixtures;
- open-detector adapters where available;
- WatermarkAttacker regeneration baseline;
- temporally stabilized video attack experiments;
- Google SynthID manual-oracle evaluation protocol;
- optional audio-watermark adapters;
- promotion gates that determine whether an adapter may return `verified`.

M2 does not weaken M1 media-integrity or evidence requirements.

## 15. Testing Strategy

### 15.1 Unit tests

- cleanup request validation and access control;
- job-state transitions and terminal-state rules;
- idempotency-key calculation;
- source URL resolution and SSRF guard logic;
- watermark detection clustering and anchor fallback;
- stage-result aggregation and UI label mapping;
- FFmpeg argument construction without shell interpolation;
- metadata allowlist decisions.

### 15.2 Integration tests

- launch a fake cleanup job and poll it through the Vercel routes;
- process the supplied Google sample through visible and metadata stages;
- confirm the original sample remains unchanged;
- verify output decoding, audio retention, duration, dimensions, and frame count;
- verify C2PA and known AI metadata are absent;
- inject transient and deterministic failures and verify retry policy;
- verify duplicate clicks reuse the same job.

### 15.3 Golden-media tests

Maintain private, hash-addressed fixtures covering:

- Google watermark over bright, dark, textured, and moving backgrounds;
- horizontal and vertical Google outputs;
- scene cuts and detector-confidence dropouts;
- C2PA before `moov`, after `mdat`, and metadata in standard QuickTime locations;
- videos with and without audio, multiple audio tracks, rotation, and variable frame timing;
- known open invisible-watermark fixtures for M2.

Golden outputs are compared for local residuals, frame-exterior differences, temporal consistency, VMAF or equivalent perceptual quality, metadata evidence, and full decode success.

## 16. Research and License Constraints

- ProPainter is considered only for this non-commercial research project and requires a final redistribution/deployment license review before its weights are included in a hosted image.
- Newly discovered repositories without a clear license may be benchmarked manually but are not copied, redistributed, or made runtime dependencies.
- Every external model, codebase, checkpoint, and detector records its license and exact revision in the worker image manifest.
- Research results report attack success rates and validation coverage; they do not generalize a small fixture result to all providers.

## 17. Decision Record

Chosen:

- Vercel control plane plus authenticated Cloud Run service and Cloud Run Jobs;
- Firestore for durable job state and private GCS for media;
- a three-stage, evidence-aware cleanup pipeline;
- Google-specific visible handling;
- FFmpeg clean-container remux/encode instead of byte deletion;
- adapter-based invisible research with honest status semantics;
- M1 and M2 as independently reviewed implementation milestones.

Rejected:

- running the image CLI directly on an MP4;
- invoking a new CLI process for every frame;
- blindly trusting per-frame full-frame watermark detection;
- using `remove_ai_metadata()` to modify MP4 files;
- treating generic crop/noise/re-encode “dedupe” as verified invisible removal;
- processing long media inside Vercel Functions or a single long client HTTP request;
- displaying “全部清理完成” without per-stage evidence.

## 18. References

- `wiltodelta/remove-ai-watermarks`: image-visible, image-invisible, and metadata reference implementation.
- `sczhou/ProPainter`: temporally consistent video inpainting research implementation.
- `froggeric/gemini-watermark-and-synthid-remover`: Google/Veo video-removal technique reference; not selected as a dependency pending license clarity and independent validation.
- `XuandongZhao/WatermarkAttacker`: MIT-licensed invisible image-watermark regeneration baseline.
- `andrekassis/ai-watermark`: UnMarker research and SynthID Image evaluation reference.
- `facebookresearch/videoseal`: open video-watermark detector and robustness benchmark reference.
- FFmpeg, ExifTool, and `contentauth/c2pa-rs`: media muxing and metadata evidence tools.
- Google DeepMind SynthID documentation: video watermark placement, robustness, and official verification behavior.
