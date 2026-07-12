from pathlib import Path

from frameflow_cleaner.domain import CleanupOutcome, CleanupReport, ResultStatus, Stage, StageResult, output_paths


def test_output_paths_never_equal_source(tmp_path: Path):
    source = tmp_path / "clip.mp4"
    output, report = output_paths(source)
    assert output.name == "clip.cleaned.mp4"
    assert report.name == "clip.cleanup-report.json"
    assert output != source


def test_outcome_serializes_paths_and_statuses(tmp_path: Path):
    source = tmp_path / "clip.mp4"
    output, report = output_paths(source)
    result = StageResult(ResultStatus.UNSUPPORTED, "未支持")
    outcome = CleanupOutcome(source, None, report, Stage.SUCCEEDED, CleanupReport(result, result, result))
    assert outcome.to_dict()["destination"] is None
    assert outcome.to_dict()["report"]["visible"]["status"] == "unsupported"
