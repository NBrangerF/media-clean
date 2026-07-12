from pathlib import Path

from frameflow_cleaner.ffmpeg import MediaProbe, build_clean_command, merge_repaired_video


def probe_720p() -> MediaProbe:
    return MediaProbe(10, 1280, 720, "h264", ("aac",), 0, "16:9", "bt709", "bt709", "bt709", {}, ({},), 0)


def test_command_maps_only_video_and_audio(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("frameflow_cleaner.ffmpeg.find_binary", lambda name: Path(name))
    command = build_clean_command(tmp_path / "in;name.mp4", tmp_path / "out.mp4.partial", probe_720p())
    assert command[:2] == ["ffmpeg", "-y"]
    assert "0:v:0" in command and "0:a?" in command
    assert "-map_chapters" in command and "-map_metadata" in command
    assert "0:s" not in command


def test_merge_repaired_video_strips_metadata_and_keeps_original_audio(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("frameflow_cleaner.ffmpeg.find_binary", lambda name: Path(name))
    commands = []

    def runner(command, **_kwargs):
        commands.append(command)
        Path(command[-1]).write_bytes(b"derivative")
        return type("Completed", (), {})()

    destination = merge_repaired_video(tmp_path / "repaired.mp4", tmp_path / "source.mp4", tmp_path / "output.mp4", runner=runner)
    assert destination.read_bytes() == b"derivative"
    assert commands[0][commands[0].index("-map") + 1] == "0:v:0"
    assert "1:a?" in commands[0] and "-map_metadata" in commands[0]
