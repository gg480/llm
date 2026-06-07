"""Cache 模块 — Prompt 缓存

提供基于 SQLite 的 Prompt 缓存存储、CacheManager 单例管理，
以及 CachedProvider 装饰器模式，自动为 temperature=0 的请求启用缓存。

Public API:
    - CacheStore: SQLite 缓存存储层
    - CacheManager: 缓存管理器（单例），含 LRU 淘汰
    - CachedProvider: 包裹任意 BaseProvider 的缓存装饰器
"""

from .store import CacheStore, CacheEntry
from .manager import CacheManager
from .cached_provider import CachedProvider

__all__ = [
    "CacheStore",
    "CacheEntry",
    "CacheManager",
    "CachedProvider",
]
