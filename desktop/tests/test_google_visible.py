from frameflow_cleaner.cuda import CudaCapability
from frameflow_cleaner.domain import ResultStatus
from frameflow_cleaner.google_visible import GoogleDetection, google_omni_roi, visible_gate


def test_google_omni_profile_coordinates_cover_landscape_and_portrait():
    assert google_omni_roi((1280, 720)) == (1136, 576, 48, 48)
    assert google_omni_roi((720, 1280)) == (576, 1136, 48, 48)
    assert google_omni_roi((1920, 1080)) is None


def test_visible_gate_requires_confident_detection():
    result = visible_gate(GoogleDetection(7, 0.95, (1, 2, 3, 4)), CudaCapability(True, "GPU", 8192, None))
    assert result.status is ResultStatus.NOT_APPLICABLE


def test_visible_gate_allows_calibrated_cpu_repair():
    result = visible_gate(GoogleDetection(12, 1.0, (1, 2, 3, 4)), CudaCapability(False, None, 0, "CUDA 不可用"))
    assert result.status is ResultStatus.ATTEMPTED_UNVERIFIED
    assert result.evidence["cudaAvailable"] is False
