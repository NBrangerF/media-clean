from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .cuda import CudaCapability
from .domain import ResultStatus, StageResult

GOOGLE_OMNI_DIMENSIONS = frozenset({(1280, 720), (720, 1280)})
GOOGLE_OMNI_MARK_SIZE = 48
GOOGLE_OMNI_CORNER_INSET = 144


def google_omni_roi(frame_size: tuple[int, int]) -> tuple[int, int, int, int] | None:
    """Return the fixed lower-right ROI for supported Google Omni video sizes."""
    if frame_size not in GOOGLE_OMNI_DIMENSIONS:
        return None
    width, height = frame_size
    return (
        width - GOOGLE_OMNI_CORNER_INSET,
        height - GOOGLE_OMNI_CORNER_INSET,
        GOOGLE_OMNI_MARK_SIZE,
        GOOGLE_OMNI_MARK_SIZE,
    )


@dataclass(frozen=True)
class GoogleDetection:
    sampled_frames: int
    consensus_ratio: float
    roi: tuple[int, int, int, int] | None
    median_score: float = 0.0
    profile_version: str = "google-omni-v2"
    reason: str | None = None


class GoogleProfileDetector:
    """Calibrated Google Omni lower-right profiles for 16:9 and 9:16 video."""
    def detect(self, source: Path) -> GoogleDetection:
        try:
            import cv2
            import numpy as np
            from remove_ai_watermarks.gemini_engine import GeminiEngine, get_watermark_size
            cap = cv2.VideoCapture(str(source))
            try:
                total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                width, height = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                frame_size = (width, height)
                roi = google_omni_roi(frame_size)
                if roi is None or total < 8:
                    return GoogleDetection(
                        0,
                        0.0,
                        None,
                        reason="当前仅支持 1280×720 或 720×1280 Google Omni profile。",
                    )
                x, y, size, _ = roi
                engine = GeminiEngine()
                alpha = engine.get_alpha_map(get_watermark_size(width, height))
                alpha = cv2.resize(alpha, (size, size))
                scores = []
                for frame_no in np.linspace(0, total - 1, 12, dtype=int):
                    cap.set(cv2.CAP_PROP_POS_FRAMES, int(frame_no))
                    ok, frame = cap.read()
                    if not ok:
                        continue
                    gray = cv2.cvtColor(
                        frame[y:y + size, x:x + size], cv2.COLOR_BGR2GRAY
                    ).astype(np.float32) / 255.0
                    scores.append(float(cv2.matchTemplate(gray, alpha, cv2.TM_CCOEFF_NORMED)[0, 0]))
                hits = sum(score >= 0.45 for score in scores)
                median_score = float(np.median(scores)) if scores else 0.0
                matched_roi = roi if hits >= 8 else None
                return GoogleDetection(
                    len(scores),
                    hits / len(scores) if scores else 0.0,
                    matched_roi,
                    median_score,
                )
            finally:
                cap.release()
        except Exception as error:
            return GoogleDetection(0, 0.0, None, reason=f"Google 标记检测不可用: {type(error).__name__}")


def visible_gate(detection: GoogleDetection, cuda: CudaCapability) -> StageResult:
    if detection.reason:
        return StageResult(ResultStatus.UNSUPPORTED, detection.reason, {"profileVersion": detection.profile_version})
    if detection.sampled_frames < 8 or detection.consensus_ratio < (8 / 12) or detection.roi is None:
        return StageResult(ResultStatus.NOT_APPLICABLE, "输入未通过 Google 右下角标记的多帧一致性检测。", {"sampledFrames": detection.sampled_frames, "consensusRatio": detection.consensus_ratio})
    return StageResult(
        ResultStatus.ATTEMPTED_UNVERIFIED,
        "检测到已校准的 Google Omni 标记，开始本地反向 alpha 修复。",
        {"profileVersion": detection.profile_version, "roi": str(detection.roi), "confidence": detection.median_score, "cudaAvailable": cuda.available},
    )


def repair_google_omni(source: Path, destination: Path, detection: GoogleDetection) -> StageResult:
    """Reverse the calibrated white sparkle alpha layer for every source frame."""
    try:
        import cv2
        from remove_ai_watermarks.gemini_engine import GeminiEngine, get_watermark_size
        if detection.roi is None:
            return StageResult(ResultStatus.NOT_APPLICABLE, "没有可修复的 Google Omni profile。")

        import numpy as np

        x, y, width, height = detection.roi
        cap = cv2.VideoCapture(str(source))
        fps = cap.get(cv2.CAP_PROP_FPS)
        frame_size = (
            int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
        )
        expected_roi = google_omni_roi(frame_size)
        if not cap.isOpened() or fps <= 0 or expected_roi != detection.roi:
            return StageResult(ResultStatus.FAILED, "无法读取已校准的 Google Omni 视频。")
        writer = cv2.VideoWriter(
            str(destination), cv2.VideoWriter_fourcc(*"mp4v"), fps, frame_size
        )
        if not writer.isOpened():
            cap.release()
            return StageResult(ResultStatus.FAILED, "无法创建可见标记修复的临时视频。")
        try:
            engine = GeminiEngine()
            alpha = cv2.resize(
                engine.get_alpha_map(get_watermark_size(*frame_size)), (width, height)
            ).astype(np.float32)[..., None]
            residuals, frames = [], 0
            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                region = frame[y:y + height, x:x + width].astype(np.float32)
                restored = np.clip(
                    (region - alpha * 255.0) / np.maximum(1.0 - alpha, 0.05),
                    0,
                    255,
                ).astype(np.uint8)
                frame[y:y + height, x:x + width] = restored
                writer.write(frame)
                frames += 1
                gray = cv2.cvtColor(restored, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
                residuals.append(float(cv2.matchTemplate(gray, alpha[..., 0], cv2.TM_CCOEFF_NORMED)[0, 0]))
        finally:
            cap.release()
            writer.release()
        residual = float(np.median(residuals)) if residuals else 1.0
        if frames == 0 or residual > 0.50:
            return StageResult(
                ResultStatus.ATTEMPTED_UNVERIFIED,
                "修复后残留扫描未通过；未声明可见水印已清理。",
                {"residualScore": residual, "frames": frames},
            )
        return StageResult(
            ResultStatus.VERIFIED,
            "Google Omni 可见标记已通过多帧反向 alpha 修复与残留扫描。",
            {"residualScore": residual, "frames": frames, "roi": str(detection.roi)},
        )
    except Exception as error:
        return StageResult(ResultStatus.FAILED, "Google Omni 可见标记修复失败。", {"reason": type(error).__name__})
