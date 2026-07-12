from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .cuda import CudaCapability
from .domain import ResultStatus, StageResult


@dataclass(frozen=True)
class GoogleDetection:
    sampled_frames: int
    consensus_ratio: float
    roi: tuple[int, int, int, int] | None
    profile_version: str = "google-omni-v1"
    reason: str | None = None


class GoogleProfileDetector:
    """Feature gate only. A calibrated template/mask backend is intentionally not bundled yet."""
    def detect(self, source: Path) -> GoogleDetection:
        return GoogleDetection(0, 0.0, None, reason="未安装经校准的 Google 标记检测配置")


def visible_gate(detection: GoogleDetection, cuda: CudaCapability) -> StageResult:
    if not cuda.available:
        return StageResult(ResultStatus.UNSUPPORTED, "未检测到可用 NVIDIA CUDA；未修改可见水印像素。", {"reason": cuda.reason})
    if detection.reason:
        return StageResult(ResultStatus.UNSUPPORTED, detection.reason, {"profileVersion": detection.profile_version})
    if detection.sampled_frames < 8 or detection.consensus_ratio < 0.90 or detection.roi is None:
        return StageResult(ResultStatus.NOT_APPLICABLE, "输入未通过 Google 右下角标记的多帧一致性检测。", {"sampledFrames": detection.sampled_frames, "consensusRatio": detection.consensus_ratio})
    return StageResult(ResultStatus.ATTEMPTED_UNVERIFIED, "检测到候选标记，但未安装已校准的时序修复后端。", {"profileVersion": detection.profile_version, "roi": str(detection.roi)})
