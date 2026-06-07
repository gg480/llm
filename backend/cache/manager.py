"""CacheManager 单例 — 缓存管理与 LRU 淘汰

职责：
    1. 生成缓存键（messages + model 的 SHA256）
    2. 读写缓存，自动检查有效期
    3. LRU 淘汰（max_entries=50000）
    4. 只缓存 temperature=0 的确定性请求
    5. 提供命中率统计
"""
import hashlib
import json
import logging
import time
from typing import Optional

from .store import CacheStore
from ..providers.base import LLMResponse

logger = logging.getLogger("llm-router.cache")

# 缓存版本标识，当序列化格式变更时递增
_CACHE_VERSION = 1


class CacheManager:
    """缓存管理器单例

    同一个进程中所有 CachedProvider 共享一个 CacheManager 实例。
    """

    _instance: Optional["CacheManager"] = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, store: Optional[CacheStore] = None, max_entries: int = 50000):
        if hasattr(self, "_initialized"):
            return
        self._initialized = True
        self.store = store or CacheStore()
        self.max_entries = max_entries
        self._hits = 0
        self._misses = 0
        # 内存中的 LRU 顺序：key -> last_access_time
        self._lru_order: dict[str, float] = {}

    @staticmethod
    def generate_key(messages: list[dict], model: str, tools: Optional[list] = None) -> str:
        raw = json.dumps(messages, sort_keys=True, ensure_ascii=False) + "::" + model
        if tools is not None:
            raw += "::tools:" + json.dumps(tools, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def get(self, key: str) -> Optional[LLMResponse]:
        """从缓存获取 LLMResponse

        会检查：
            1. 条目是否存在
            2. 是否未过期
        过期条目自动删除。
        """
        entry = self.store.get(key)
        if entry is None:
            self._misses += 1
            return None

        # 检查有效期
        now = time.time()
        expiry = entry.created_at + entry.ttl_seconds
        if now > expiry:
            self.store.delete(key)
            self._misses += 1
            return None

        # 更新 LRU 顺序
        self._lru_order[key] = now
        self._hits += 1

        try:
            data = json.loads(entry.response_json)
            return LLMResponse(
                content=data.get("content", ""),
                model=data.get("model", entry.model),
                provider=data.get("provider", ""),
                input_tokens=data.get("input_tokens", 0),
                output_tokens=data.get("output_tokens", 0),
                cost=data.get("cost", 0.0),
                latency_ms=data.get("latency_ms", 0.0),
                error=data.get("error"),
            )
        except (json.JSONDecodeError, KeyError) as e:
            logger.warning("缓存反序列化失败，删除无效条目 key=%s: %s", key[:16], e)
            self.store.delete(key)
            self._misses += 1
            return None

    def set(self, key: str, response: LLMResponse, ttl: int = 3600):
        """写入缓存

        写入前先检查条目数，超出 max_entries 则触发 LRU 淘汰。
        """
        # LRU 淘汰：淘汰最久未访问的条目
        self._evict_lru_if_needed()

        response_json = json.dumps({
            "content": response.content,
            "model": response.model,
            "provider": response.provider,
            "input_tokens": response.input_tokens,
            "output_tokens": response.output_tokens,
            "cost": response.cost,
            "latency_ms": response.latency_ms,
            "error": response.error,
            "_version": _CACHE_VERSION,
        }, ensure_ascii=False)

        self.store.set(key, response_json, response.model, ttl)
        self._lru_order[key] = time.time()

    def _evict_lru_if_needed(self):
        """如果缓存条目数超过 max_entries，淘汰最久未访问的条目"""
        stats = self.store.stats()
        if stats["total_entries"] < self.max_entries:
            return

        # 按最后访问时间排序，淘汰最旧的 10%
        if not self._lru_order:
            return

        sorted_keys = sorted(self._lru_order.keys(), key=lambda k: self._lru_order[k])
        evict_count = max(1, self.max_entries // 10)
        for key in sorted_keys[:evict_count]:
            self.store.delete(key)
            self._lru_order.pop(key, None)

        logger.info("LRU 淘汰 %d 个缓存条目", evict_count)

    def should_cache(self, temperature: float) -> bool:
        """判断是否应该缓存该请求

        只缓存 temperature=0 的确定性请求。
        """
        return temperature == 0.0

    def stats(self) -> dict:
        """返回缓存统计"""
        total = self._hits + self._misses
        hit_rate = round(self._hits / total, 4) if total > 0 else 0.0
        store_stats = self.store.stats()
        return {
            "entries": store_stats["total_entries"],
            "expired": store_stats["expired_entries"],
            "access_count": store_stats["total_access_count"],
            "hits": self._hits,
            "misses": self._misses,
            "hit_rate": hit_rate,
        }

    def clear(self):
        """清空缓存"""
        self.store.clear()
        self._lru_order.clear()
        self._hits = 0
        self._misses = 0
