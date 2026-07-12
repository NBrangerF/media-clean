import json
from pathlib import Path

from frameflow_cleaner.worker import emit
from frameflow_cleaner.domain import ProgressEvent, Stage


def test_worker_emits_json_lines(capsys):
    emit(ProgressEvent(Stage.PROBING, "分析视频", 10))
    payload = json.loads(capsys.readouterr().out)
    assert payload == {"event": "stage", "stage": "probing", "message": "分析视频", "percent": 10}
