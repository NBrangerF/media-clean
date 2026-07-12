from pathlib import Path

from frameflow_cleaner.cuda import CudaCapability
from frameflow_cleaner.domain import CleanupRequest, ResultStatus, StageResult, output_paths
from frameflow_cleaner.ffmpeg import MediaProbe
from frameflow_cleaner.google_visible import GoogleDetection
from frameflow_cleaner.pipeline import run_cleanup


def media_probe() -> MediaProbe:
    return MediaProbe(10, 1280, 720, "h264", ("aac",), None, "16:9", None, None, None, {}, ({},), 0)


def test_cpu_run_never_claims_visible_verified(tmp_path: Path, monkeypatch):
    source = tmp_path / "clip.mp4"; source.write_bytes(b"source")
    destination, report = output_paths(source)
    monkeypatch.setattr("frameflow_cleaner.pipeline.probe", lambda _path: media_probe())
    def fake_clean(_source, temporary, _probe): temporary.write_bytes(b"derivative"); return temporary
    monkeypatch.setattr("frameflow_cleaner.pipeline.clean_container", fake_clean)
    monkeypatch.setattr("frameflow_cleaner.pipeline.validate_output", lambda _source, _output: media_probe())
    monkeypatch.setattr("frameflow_cleaner.pipeline.scan_isobmff", lambda _output: type("Scan", (), {"has_provenance": False})())
    outcome = run_cleanup(CleanupRequest(source, destination, report, tmp_path / "job"), lambda _event: None, cuda=CudaCapability(False, None, 0, "CUDA 不可用"))
    assert outcome.stage.value == "succeeded"
    assert outcome.report.visible.status is ResultStatus.UNSUPPORTED
    assert outcome.report.invisible.status is ResultStatus.UNSUPPORTED
    assert destination.exists() and report.exists() and source.read_bytes() == b"source"


def test_matched_google_profile_uses_repaired_video(tmp_path: Path, monkeypatch):
    source = tmp_path / "clip.mp4"
    source.write_bytes(b"source")
    destination, report = output_paths(source)
    monkeypatch.setattr("frameflow_cleaner.pipeline.probe", lambda _path: media_probe())
    monkeypatch.setattr("frameflow_cleaner.pipeline.validate_output", lambda _source, _output: media_probe())
    monkeypatch.setattr("frameflow_cleaner.pipeline.scan_isobmff", lambda _output: type("Scan", (), {"has_provenance": False})())

    def fake_repair(_source, repaired, _detection):
        repaired.write_bytes(b"repaired")
        return StageResult(ResultStatus.VERIFIED, "residual passed")

    def fake_merge(repaired, _source, temporary):
        temporary.write_bytes(repaired.read_bytes())
        return temporary

    monkeypatch.setattr("frameflow_cleaner.pipeline.repair_google_omni", fake_repair)
    monkeypatch.setattr("frameflow_cleaner.pipeline.merge_repaired_video", fake_merge)
    detector = type("Detector", (), {"detect": lambda _self, _source: GoogleDetection(12, 1.0, (1136, 576, 48, 48), 0.8)})()
    outcome = run_cleanup(
        CleanupRequest(source, destination, report, tmp_path / "job"),
        lambda _event: None,
        cuda=CudaCapability(False, None, 0, "CPU"),
        detector=detector,
    )
    assert outcome.report.visible.status is ResultStatus.VERIFIED
    assert destination.read_bytes() == b"repaired"
