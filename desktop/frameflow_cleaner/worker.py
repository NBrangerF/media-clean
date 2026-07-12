from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

from .domain import CleanupRequest, ProgressEvent, output_paths
from .pipeline import run_cleanup


def emit(event: ProgressEvent) -> None:
    print(json.dumps(event.to_dict(), ensure_ascii=False), flush=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--job", required=True)
    args = parser.parse_args()
    payload = json.loads(Path(args.job).read_text(encoding="utf-8"))
    source = Path(payload["source"]).expanduser().resolve()
    destination, report = output_paths(source)
    job_dir = Path(tempfile.mkdtemp(prefix="frameflow-cleaner-"))
    outcome = run_cleanup(CleanupRequest(source, destination, report, job_dir), emit)
    print(json.dumps({"event": "result", "outcome": outcome.to_dict()}, ensure_ascii=False), flush=True)
    return 0 if outcome.stage.value == "succeeded" else 1


if __name__ == "__main__":
    raise SystemExit(main())
