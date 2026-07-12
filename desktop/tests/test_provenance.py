from pathlib import Path

from frameflow_cleaner.provenance import C2PA_UUID, scan_isobmff


def test_scan_flags_c2pa_uuid(tmp_path: Path):
    sample = tmp_path / "manifest.mp4"
    sample.write_bytes((24).to_bytes(4, "big") + b"uuid" + C2PA_UUID)
    assert scan_isobmff(sample).has_provenance is True
