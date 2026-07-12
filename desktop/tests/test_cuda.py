from frameflow_cleaner.cuda import CudaCapability


def test_cuda_contract_keeps_reason():
    result = CudaCapability(False, None, 0, "CUDA 不可用")
    assert not result.available and result.reason
