from __future__ import annotations

from pathlib import Path

from .ffmpeg import MediaProbe

SUPPORTED_EXTENSIONS = {".mp4", ".mov"}
MAX_DURATION_SECONDS = 120.0


def validate_input(path: Path, probe: MediaProbe) -> None:
    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise ValueError("仅支持 MP4 或 MOV 视频。")
    if not path.is_file():
        raise ValueError("找不到输入视频。")
    if probe.duration <= 0 or probe.width <= 0 or probe.height <= 0:
        raise ValueError("视频容器或视频流无效。")
    if probe.duration > MAX_DURATION_SECONDS:
        raise ValueError("MVP 仅支持不超过 120 秒的视频。")
