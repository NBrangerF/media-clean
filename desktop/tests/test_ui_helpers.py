from pathlib import Path
from frameflow_cleaner.ui_helpers import accept_drop


def test_accept_drop_rejects_multiple_or_non_video(tmp_path: Path):
    first, second = tmp_path / "a.mp4", tmp_path / "b.mp4"; first.write_bytes(b""); second.write_bytes(b"")
    assert accept_drop([str(first), str(second)]) is None
    assert accept_drop([str(tmp_path / "a.txt")]) is None
    assert accept_drop([str(first)]) == first
