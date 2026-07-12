from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


Run = Callable[..., subprocess.CompletedProcess[str]]
TECHNICAL_TAGS = {"encoder", "handler_name", "vendor_id", "major_brand", "minor_version", "compatible_brands"}
AI_MARKERS = ("c2pa", "jumbf", "synthid", "contentcredentials", "xmp", "iptc", "tc260", "generative", "ai-generated")


@dataclass(frozen=True)
class MediaProbe:
    duration: float
    width: int
    height: int
    video_codec: str
    audio_codecs: tuple[str, ...]
    rotation: int | None
    display_aspect_ratio: str | None
    color_primaries: str | None
    color_transfer: str | None
    color_space: str | None
    format_tags: dict[str, str]
    stream_tags: tuple[dict[str, str], ...]
    chapters: int


def find_binary(name: str) -> Path:
    executable = f"{name}.exe" if sys.platform.startswith("win") else name
    resource_root = getattr(sys, "_MEIPASS", None)
    if resource_root:
        bundled = Path(resource_root) / "resources" / "ffmpeg" / executable
        if bundled.exists():
            return bundled
    local = Path(__file__).resolve().parents[1] / "resources" / "ffmpeg" / executable
    if local.exists():
        return local
    discovered = shutil.which(executable)
    if discovered:
        return Path(discovered)
    raise FileNotFoundError(f"未找到 {executable}。请使用完整离线安装包。")


def _run(command: list[str], *, runner: Run = subprocess.run) -> subprocess.CompletedProcess[str]:
    return runner(command, check=True, text=True, capture_output=True)


def _tags(value: object) -> dict[str, str]:
    return {str(key): str(item) for key, item in value.items()} if isinstance(value, dict) else {}


def probe(path: Path, *, runner: Run = subprocess.run) -> MediaProbe:
    completed = _run([str(find_binary("ffprobe")), "-v", "error", "-show_format", "-show_streams", "-show_chapters", "-of", "json", str(path)], runner=runner)
    payload = json.loads(completed.stdout)
    streams = payload.get("streams", [])
    video = next((stream for stream in streams if isinstance(stream, dict) and stream.get("codec_type") == "video"), None)
    if not isinstance(video, dict):
        raise ValueError("输入不包含视频流。")
    rotation_value = next((entry.get("rotation") for entry in video.get("side_data_list", []) if isinstance(entry, dict) and entry.get("rotation") is not None), _tags(video.get("tags")).get("rotate"))
    try:
        rotation = int(rotation_value) if rotation_value is not None else None
    except (ValueError, TypeError):
        rotation = None
    fmt = payload.get("format", {}) if isinstance(payload.get("format"), dict) else {}
    return MediaProbe(
        duration=float(fmt.get("duration") or 0), width=int(video.get("width") or 0), height=int(video.get("height") or 0),
        video_codec=str(video.get("codec_name") or ""), audio_codecs=tuple(str(stream.get("codec_name") or "") for stream in streams if isinstance(stream, dict) and stream.get("codec_type") == "audio"),
        rotation=rotation, display_aspect_ratio=video.get("display_aspect_ratio"), color_primaries=video.get("color_primaries"), color_transfer=video.get("color_transfer_characteristics"), color_space=video.get("color_space"),
        format_tags=_tags(fmt.get("tags")), stream_tags=tuple(_tags(stream.get("tags")) for stream in streams if isinstance(stream, dict)), chapters=len(payload.get("chapters", [])),
    )


def build_clean_command(source: Path, destination_partial: Path, reference: MediaProbe) -> list[str]:
    if source.resolve() == destination_partial.resolve():
        raise ValueError("输出不能覆盖输入。")
    command = [str(find_binary("ffmpeg")), "-y", "-v", "error", "-xerror", "-noautorotate", "-i", str(source), "-map", "0:v:0", "-map", "0:a?", "-map_metadata", "-1", "-map_metadata:s", "-1", "-map_chapters", "-1", "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k"]
    if reference.rotation is not None:
        command.extend(["-metadata:s:v:0", f"rotate={reference.rotation}"])
    if reference.display_aspect_ratio and reference.display_aspect_ratio != "N/A":
        command.extend(["-aspect", reference.display_aspect_ratio])
    for option, value in (("-color_primaries", reference.color_primaries), ("-color_trc", reference.color_transfer), ("-colorspace", reference.color_space)):
        if value and value not in {"unknown", "unspecified", "N/A"}:
            command.extend([option, value])
    return [*command, "-movflags", "+faststart", str(destination_partial)]


def clean_container(source: Path, temporary_destination: Path, reference: MediaProbe, *, runner: Run = subprocess.run) -> Path:
    partial = temporary_destination.with_suffix(temporary_destination.suffix + ".partial")
    if partial.exists():
        partial.unlink()
    _run(build_clean_command(source, partial, reference), runner=runner)
    if not partial.exists() or partial.stat().st_size == 0:
        raise RuntimeError("FFmpeg 未生成有效衍生视频。")
    os.replace(partial, temporary_destination)
    return temporary_destination


def merge_repaired_video(repaired_video: Path, original: Path, destination: Path, *, runner: Run = subprocess.run) -> Path:
    partial = destination.with_suffix(destination.suffix + ".partial")
    if partial.exists():
        partial.unlink()
    _run([str(find_binary("ffmpeg")), "-y", "-v", "error", "-xerror", "-i", str(repaired_video), "-i", str(original), "-map", "0:v:0", "-map", "1:a?", "-map_metadata", "-1", "-map_metadata:s", "-1", "-map_chapters", "-1", "-c:v", "copy", "-c:a", "copy", "-movflags", "+faststart", str(partial)], runner=runner)
    if not partial.exists() or partial.stat().st_size == 0:
        raise RuntimeError("FFmpeg 未生成有效的合成视频。")
    os.replace(partial, destination)
    return destination


def _has_ai_marker(tags: dict[str, str]) -> bool:
    return any(marker in f"{key}={value}".lower() for key, value in tags.items() for marker in AI_MARKERS)


def validate_output(source_probe: MediaProbe, output: Path, *, runner: Run = subprocess.run, duration_tolerance: float = 0.25) -> MediaProbe:
    if not output.is_file() or output.stat().st_size == 0:
        raise ValueError("衍生视频为空。")
    output_probe = probe(output, runner=runner)
    _run([str(find_binary("ffmpeg")), "-v", "error", "-xerror", "-i", str(output), "-f", "null", "-"], runner=runner)
    if (output_probe.width, output_probe.height) != (source_probe.width, source_probe.height):
        raise ValueError("衍生视频尺寸不匹配。")
    if abs(output_probe.duration - source_probe.duration) > duration_tolerance:
        raise ValueError("衍生视频时长超出容差。")
    if output_probe.chapters or _has_ai_marker(output_probe.format_tags) or any(_has_ai_marker(tags) for tags in output_probe.stream_tags):
        raise ValueError("衍生视频仍含可识别的 AI 溯源元数据或章节。")
    unexpected = set(output_probe.format_tags) - TECHNICAL_TAGS
    if unexpected:
        raise ValueError(f"衍生视频仍含全局元数据: {sorted(unexpected)}")
    return output_probe
