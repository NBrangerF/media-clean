from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QProcess, Qt
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QPushButton, QVBoxLayout, QWidget

from .ui_helpers import accept_drop


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Frameflow Cleaner")
        self.setAcceptDrops(True)
        self.resize(560, 360)
        self.status = QLabel("拖入一个 MP4 或 MOV，应用会在本机生成衍生视频。")
        self.status.setWordWrap(True)
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cancel = QPushButton("取消")
        self.cancel.setEnabled(False)
        self.cancel.clicked.connect(self.cancel_job)
        layout = QVBoxLayout(); layout.addWidget(self.status); layout.addWidget(self.cancel)
        root = QWidget(); root.setLayout(layout); self.setCentralWidget(root)
        self.process: QProcess | None = None

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if accept_drop([url.toLocalFile() for url in event.mimeData().urls()]): event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        source = accept_drop([url.toLocalFile() for url in event.mimeData().urls()])
        if source: self.start_job(source)

    def start_job(self, source: Path) -> None:
        job = Path(tempfile.mkstemp(prefix="frameflow-cleaner-", suffix=".json")[1])
        job.write_text(json.dumps({"source": str(source)}), encoding="utf-8")
        self.process = QProcess(self); self.process.setProgram(sys.executable); self.process.setArguments(["-m", "frameflow_cleaner.worker", "--job", str(job)])
        self.process.readyReadStandardOutput.connect(self.read_progress); self.process.finished.connect(lambda *_: self.cancel.setEnabled(False))
        self.cancel.setEnabled(True); self.status.setText("正在分析视频…"); self.process.start()

    def read_progress(self) -> None:
        if not self.process: return
        for line in bytes(self.process.readAllStandardOutput()).decode("utf-8", "replace").splitlines():
            try:
                event = json.loads(line)
                if event.get("event") == "stage": self.status.setText(f"{event['message']} ({event['percent']}%)")
                elif event.get("event") == "result": self.status.setText("处理完成。请在源视频文件夹查看 .cleaned.mp4 与报告。")
            except json.JSONDecodeError: pass

    def cancel_job(self) -> None:
        if self.process and self.process.state() != QProcess.ProcessState.NotRunning:
            self.process.kill(); self.status.setText("已取消；原视频未修改。")
