from __future__ import annotations

import json
import os
from pathlib import Path

from .domain import CleanupOutcome


def write_report(path: Path, outcome: CleanupOutcome) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(path.suffix + ".partial")
    partial.write_text(json.dumps(outcome.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(partial, path)
