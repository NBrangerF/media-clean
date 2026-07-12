from __future__ import annotations

import os
from pathlib import Path
from typing import Callable

from .cuda import CudaCapability, detect_cuda
from .domain import CleanupOutcome, CleanupReport, CleanupRequest, ProgressEvent, ResultStatus, Stage, StageResult
from .ffmpeg import clean_container, merge_repaired_video, probe, validate_output
from .google_visible import GoogleProfileDetector, repair_google_omni, visible_gate
from .preflight import validate_input
from .provenance import assert_clean_provenance, scan_isobmff
from .reporting import write_report


def _emit(emit: Callable[[ProgressEvent], None], stage: Stage, message: str, percent: int) -> None:
    emit(ProgressEvent(stage, message, percent))


def run_cleanup(request: CleanupRequest, emit: Callable[[ProgressEvent], None], *, cuda: CudaCapability | None = None, detector: GoogleProfileDetector | None = None) -> CleanupOutcome:
    unsupported_invisible = StageResult(ResultStatus.UNSUPPORTED, "M1 未安装模型特异的隐形水印检测/清理适配器；未作此项声明。")
    metadata = StageResult(ResultStatus.FAILED, "尚未处理。")
    visible = StageResult(ResultStatus.NOT_RUN, "尚未处理。")
    try:
        request.job_dir.mkdir(parents=True, exist_ok=True)
        _emit(emit, Stage.PROBING, "分析视频", 10)
        source_probe = probe(request.source)
        validate_input(request.source, source_probe)
        if request.cancel_event.is_set(): raise InterruptedError
        _emit(emit, Stage.VISIBLE_GOOGLE, "检查 Google 可见标记", 25)
        detection = (detector or GoogleProfileDetector()).detect(request.source)
        visible = visible_gate(detection, cuda or detect_cuda())
        if request.cancel_event.is_set(): raise InterruptedError
        _emit(emit, Stage.INVISIBLE, "记录隐形水印限制", 35)
        _emit(emit, Stage.ENCODING, "重写 MP4 与元数据", 55)
        temporary = request.job_dir / "derivative.mp4"
        if visible.status is ResultStatus.ATTEMPTED_UNVERIFIED:
            repaired = request.job_dir / "repaired-video.mp4"
            visible = repair_google_omni(request.source, repaired, detection)
            if visible.status is ResultStatus.VERIFIED:
                merge_repaired_video(repaired, request.source, temporary)
            else:
                clean_container(request.source, temporary, source_probe)
        else:
            clean_container(request.source, temporary, source_probe)
        if request.cancel_event.is_set(): raise InterruptedError
        _emit(emit, Stage.VALIDATING, "全量解码并验证结果", 80)
        output_probe = validate_output(source_probe, temporary)
        assert_clean_provenance(scan_isobmff(temporary))
        metadata = StageResult(ResultStatus.VERIFIED, "已重写 MP4 容器并通过全量解码、标签和溯源扫描。", {"duration": output_probe.duration})
        _emit(emit, Stage.PUBLISHING, "发布本地衍生视频", 95)
        os.replace(temporary, request.destination)
        outcome = CleanupOutcome(request.source, request.destination, request.report_path, Stage.SUCCEEDED, CleanupReport(visible, unsupported_invisible, metadata))
        write_report(request.report_path, outcome)
        _emit(emit, Stage.SUCCEEDED, "处理完成", 100)
        return outcome
    except InterruptedError:
        outcome = CleanupOutcome(request.source, None, request.report_path, Stage.CANCELLED, CleanupReport(visible, unsupported_invisible, metadata), "CANCELLED")
        write_report(request.report_path, outcome)
        return outcome
    except Exception as error:
        outcome = CleanupOutcome(request.source, None, request.report_path, Stage.FAILED, CleanupReport(visible, unsupported_invisible, StageResult(ResultStatus.FAILED, "容器清理或验证失败；未发布衍生视频。", {"reason": type(error).__name__})), "PROCESSING_FAILED")
        write_report(request.report_path, outcome)
        return outcome
