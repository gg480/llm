"""Headroom 请求压缩模块

在请求发送给 LLM 之前，对 user/tool 角色的消息进行压缩以节省 Token。
采用 Decorator 模式（CompressedProvider），与 CachedProvider 模式一致。

架构位置：
  FastAPI 接收 → 意图增强 → CompressedProvider（压缩）→ RouterProvider（路由）→ Provider（模型调用）

使用方式：
  from headroom import CompressedProvider, HeadroomConfig, HeadroomCompressor
"""

from .config import HeadroomConfig
from .compressor import HeadroomCompressor
from .compressed_provider import CompressedProvider

__all__ = [
    "HeadroomConfig",
    "HeadroomCompressor",
    "CompressedProvider",
]
