from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from pathlib import Path
from threading import Event
from typing import Any


class Stage(StrEnum):
    QUEUED = "queued"
    PROBING = "probing"
    VISIBLE_GOOGLE = "visible_google"
    INVISIBLE = "invisible"
    ENCODING = "encoding"
    VALIDATING = "validating"
    PUBLISHING = "publishing"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ResultStatus(StrEnum):
    VERIFIED = "verified"
    NOT_APPLICABLE = "not_applicable"
    UNSUPPORTED = "unsupported"
    ATTEMPTED_UNVERIFIED = "attempted_unverified"
    STILL_DETECTED = "still_detected"
    FAILED = "failed"
    NOT_RUN = "not_run"


@dataclass(frozen=True)
class StageResult:
    status: ResultStatus
    message: str
    evidence: dict[str, str | int | float | bool | None] = field(default_factory=dict)


@dataclass(frozen=True)
class CleanupReport:
    visible: StageResult
    invisible: StageResult
    metadata: StageResult


@dataclass(frozen=True)
class ProgressEvent:
    stage: Stage
    message: str
    percent: int

    def to_dict(self) -> dict[str, str | int]:
        return {"event": "stage", "stage": self.stage.value, "message": self.message, "percent": self.percent}


@dataclass
class CleanupRequest:
    source: Path
    destination: Path
    report_path: Path
    job_dir: Path
    cancel_event: Event = field(default_factory=Event)


@dataclass(frozen=True)
class CleanupOutcome:
    source: Path
    destination: Path | None
    report_path: Path
    stage: Stage
    report: CleanupReport
    error_code: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["source"] = str(self.source)
        payload["destination"] = str(self.destination) if self.destination else None
        payload["report_path"] = str(self.report_path)
        payload["stage"] = self.stage.value
        return payload


def output_paths(source: Path) -> tuple[Path, Path]:
    source = source.expanduser().resolve()
    output = source.with_name(f"{source.stem}.cleaned.mp4")
    report = source.with_name(f"{source.stem}.cleanup-report.json")
    if output == source or report == source:
        raise ValueError("Output must not overwrite input.")
    return output, report


def waiting_report() -> CleanupReport:
    waiting = StageResult(ResultStatus.NOT_RUN, "等待处理。")
    return CleanupReport(visible=waiting, invisible=waiting, metadata=waiting)
