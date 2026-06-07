"""能力中心（Capability Hub）模块

集中管理、部署和调度各种 AI 能力（OCR、图片理解等）。
"""

from .registry import CapabilityRegistry
from .router import CapabilityRouter
from .health import HealthScheduler
from .store import CapabilityStore

__all__ = [
    "CapabilityRegistry",
    "CapabilityRouter",
    "HealthScheduler",
    "CapabilityStore",
]
