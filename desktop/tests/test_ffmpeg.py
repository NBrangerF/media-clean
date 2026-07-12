from pathlib import Path

from frameflow_cleaner.ffmpeg import MediaProbe, build_clean_command


def probe_720p() -> MediaProbe:
    return MediaProbe(10, 1280, 720, "h264", ("aac",), 0, "16:9", "bt709", "bt709", "bt709", {}, ({},), 0)


def test_command_maps_only_video_and_audio(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("frameflow_cleaner.ffmpeg.find_binary", lambda name: Path(name))
    command = build_clean_command(tmp_path / "in;name.mp4", tmp_path / "out.mp4.partial", probe_720p())
    assert command[:2] == ["ffmpeg", "-y"]
    assert "0:v:0" in command and "0:a?" in command
    assert "-map_chapters" in command and "-map_metadata" in command
    assert "0:s" not in command
