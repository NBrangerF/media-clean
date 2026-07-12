from __future__ import annotations

from pathlib import Path


def accept_drop(paths: list[str]) -> Path | None:
    if len(paths) != 1: return None
    path = Path(paths[0])
    return path if path.suffix.lower() in {".mp4", ".mov"} and path.is_file() else None
