from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CudaCapability:
    available: bool
    device_name: str | None
    free_memory_mb: int
    reason: str | None


def detect_cuda() -> CudaCapability:
    try:
        import torch  # type: ignore[import-not-found]
        if not torch.cuda.is_available():
            return CudaCapability(False, None, 0, "CUDA 不可用")
        free, _total = torch.cuda.mem_get_info()
        return CudaCapability(True, torch.cuda.get_device_name(0), free // 1024 // 1024, None)
    except ImportError:
        return CudaCapability(False, None, 0, "未安装 CUDA 运行时")
    except Exception as error:
        return CudaCapability(False, None, 0, f"CUDA 检测失败: {type(error).__name__}")
