from pathlib import Path

from frameflow_cleaner.domain import CleanupOutcome, CleanupReport, ResultStatus, Stage, StageResult
from frameflow_cleaner.reporting import write_report


def test_report_is_atomically_written(tmp_path: Path):
    result = StageResult(ResultStatus.UNSUPPORTED, "未支持")
    path = tmp_path / "clip.cleanup-report.json"
    outcome = CleanupOutcome(tmp_path / "clip.mp4", None, path, Stage.SUCCEEDED, CleanupReport(result, result, result))
    write_report(path, outcome)
    assert path.exists() and not path.with_suffix(".json.partial").exists()
