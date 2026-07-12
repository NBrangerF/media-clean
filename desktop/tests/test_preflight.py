from pathlib import Path

import pytest

from frameflow_cleaner.ffmpeg import MediaProbe
from frameflow_cleaner.preflight import validate_input


def valid_probe(duration: float = 10) -> MediaProbe:
    return MediaProbe(duration, 1280, 720, "h264", ("aac",), None, "16:9", None, None, None, {}, ({},), 0)


def test_preflight_accepts_mp4_and_rejects_long_or_nonvideo(tmp_path: Path):
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"x")
    validate_input(clip, valid_probe())
    with pytest.raises(ValueError): validate_input(clip, valid_probe(121))
    text = tmp_path / "clip.txt"
    text.write_bytes(b"x")
    with pytest.raises(ValueError): validate_input(text, valid_probe())
