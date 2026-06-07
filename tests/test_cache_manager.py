"""CacheManager 单元测试

覆盖 generate_key 确定性、缓存命中/未命中、
temperature!=0 不缓存、LRU 淘汰、统计信息。

注意：CacheManager 是单例模式，跨测试用例会累积状态。
使用 _reset_cache_manager() 在每个测试前重置单例。
"""
import json
import time

import pytest

from backend.cache.manager import CacheManager
from backend.cache.store import CacheStore
from backend.providers.base import LLMResponse


def _reset_cache_manager():
    """重置 CacheManager 单例，用于测试隔离"""
    CacheManager._instance = None


class TestCacheManagerGenerateKey:
    def test_generate_key_deterministic(self):
        """相同输入生成相同 key"""
        messages = [{"role": "user", "content": "hello"}]
        k1 = CacheManager.generate_key(messages, "qwen2.5:7b")
        k2 = CacheManager.generate_key(messages, "qwen2.5:7b")
        assert k1 == k2
        assert len(k1) == 64  # SHA256 hex

    def test_generate_key_different_messages(self):
        messages1 = [{"role": "user", "content": "hello"}]
        messages2 = [{"role": "user", "content": "world"}]
        k1 = CacheManager.generate_key(messages1, "qwen2.5:7b")
        k2 = CacheManager.generate_key(messages2, "qwen2.5:7b")
        assert k1 != k2

    def test_generate_key_different_model(self):
        messages = [{"role": "user", "content": "hello"}]
        k1 = CacheManager.generate_key(messages, "qwen2.5:7b")
        k2 = CacheManager.generate_key(messages, "deepseek-v4-flash")
        assert k1 != k2

    def test_generate_key_list_order_matters(self):
        """消息列表顺序不同时 key 不同（sort_keys 对 dict 有效，对 list 无效）"""
        msgs_a = [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}]
        msgs_b = [{"role": "assistant", "content": "hello"}, {"role": "user", "content": "hi"}]
        k1 = CacheManager.generate_key(msgs_a, "m1")
        k2 = CacheManager.generate_key(msgs_b, "m1")
        assert k1 != k2  # 列表顺序影响 key


class TestCacheManager:
    def setup_method(self):
        _reset_cache_manager()

    def test_cache_hit(self, monkeypatch, temp_db_path):
        """缓存命中返回正确的 LLMResponse"""
        store = CacheStore(temp_db_path)
        manager = CacheManager(store=store, max_entries=100)
        messages = [{"role": "user", "content": "hello"}]
        key = CacheManager.generate_key(messages, "m1")
        response_data = json.dumps({
            "content": "world",
            "model": "m1",
            "provider": "test",
            "input_tokens": 5,
            "output_tokens": 10,
            "cost": 0.001,
            "latency_ms": 100,
            "error": None,
            "_version": 1,
        })
        store.set(key, response_data, "m1", ttl=3600)

        result = manager.get(key)
        assert result is not None
        assert result.content == "world"
        assert result.model == "m1"
        assert result.input_tokens == 5
        assert result.output_tokens == 10

    def test_cache_miss(self, monkeypatch, temp_db_path):
        store = CacheStore(temp_db_path)
        manager = CacheManager(store=store, max_entries=100)
        result = manager.get("non-existing-key")
        assert result is None
        assert manager._misses == 1

    def test_expired_cache_returns_miss(self, monkeypatch, temp_db_path):
        store = CacheStore(temp_db_path)
        manager = CacheManager(store=store, max_entries=100)
        key = "expired-key"
        response_data = json.dumps({"content": "stale", "model": "m1"})
        store.set(key, response_data, "m1", ttl=0)
        time.sleep(0.001)
        result = manager.get(key)
        assert result is None
        assert manager._misses >= 1

    def test_set_and_get(self, monkeypatch, temp_db_path):
        store = CacheStore(temp_db_path)
        manager = CacheManager(store=store, max_entries=100)
        key = "set-get-key"
        response = LLMResponse(
            content="hello world",
            model="m1",
            provider="test",
            input_tokens=10,
            output_tokens=20,
            cost=0.0,
            latency_ms=50,
        )
        manager.set(key, response)
        cached = manager.get(key)
        assert cached is not None
        assert cached.content == "hello world"
        assert cached.model == "m1"

    def test_set_overwrites_existing(self, monkeypatch, temp_db_path):
        store = CacheStore(temp_db_path)
        manager = CacheManager(store=store, max_entries=100)
        key = "overwrite-key"
        r1 = LLMResponse(content="v1", model="m1", provider="p", input_tokens=1, output_tokens=1, cost=0, latency_ms=0)
        r2 = LLMResponse(content="v2", model="m2", provider="p", input_tokens=1, output_tokens=1, cost=0, latency_ms=0)
        manager.set(key, r1)
        manager.set(key, r2)
        cached = manager.get(key)
        assert cached.content == "v2"
        assert cached.model == "m2"

    def test_should_cache_true(self, monkeypatch, temp_db_path):
        _reset_cache_manager()
        manager = CacheManager()
        assert manager.should_cache(0.0) is True

    def test_should_cache_false(self, monkeypatch, temp_db_path):
        _reset_cache_manager()
        manager = CacheManager()
        assert manager.should_cache(0.1) is False
        assert manager.should_cache(0.7) is False
        assert manager.should_cache(1.0) is False

    def test_stats_hit_and_miss(self, monkeypatch, temp_db_path):
        store = CacheStore(temp_db_path)
        manager = CacheManager(store=store, max_entries=100)
        key = "stats-key"
        response = LLMResponse(content="x", model="m1", provider="p", input_tokens=1, output_tokens=1, cost=0, latency_ms=0)
        manager.set(key, response)
        manager.get(key)          # hit
        manager.get(key)          # hit
        manager.get("unknown")    # miss
        stats = manager.stats()
        assert stats["hits"] == 2
        assert stats["misses"] == 1
        assert 0 < stats["hit_rate"] < 1

    def test_stats_empty(self, monkeypatch, temp_db_path):
        _reset_cache_manager()
        store = CacheStore(temp_db_path)
        manager = CacheManager(store=store, max_entries=100)
        stats = manager.stats()
        assert stats["hits"] == 0
        assert stats["misses"] == 0
        assert stats["hit_rate"] == 0.0
        assert stats["entries"] == 0

    def test_clear_resets_stats(self, monkeypatch, temp_db_path):
        store = CacheStore(temp_db_path)
        manager = CacheManager(store=store, max_entries=100)
        key = "clear-key"
        response = LLMResponse(content="x", model="m1", provider="p", input_tokens=1, output_tokens=1, cost=0, latency_ms=0)
        manager.set(key, response)
        manager.get(key)
        manager.clear()
        stats = manager.stats()
        assert stats["hits"] == 0
        assert stats["misses"] == 0
        assert stats["entries"] == 0

    def test_lru_eviction(self, monkeypatch, temp_db_path):
        """写入超过 max_entries 时触发 LRU 淘汰"""
        store = CacheStore(temp_db_path)
        manager = CacheManager(store=store, max_entries=5)

        # 检查当前遗留的条目数，先清理
        before_entries = manager.store.stats()["total_entries"]
        manager.clear()

        responses = []
        for i in range(10):
            r = LLMResponse(
                content=f"data{i}", model="m1", provider="p",
                input_tokens=1, output_tokens=1, cost=0, latency_ms=0,
            )
            responses.append(r)

        # 写入 6 条，第 6 条触发淘汰
        for i in range(6):
            manager.set(f"k{i}", responses[i])

        # LRU 淘汰触发后，_lru_order 中淘汰了最旧的 1 个，剩下 5 个
        lru_size = len(manager._lru_order)
        assert lru_size == 5

    def test_singleton_behavior(self, temp_db_path):
        """同一进程中 CacheManager 是单例"""
        _reset_cache_manager()
        m1 = CacheManager()
        m2 = CacheManager()
        assert m1 is m2

    def test_singleton_initialized_once(self, monkeypatch, temp_db_path):
        """多次构造不覆盖计数器"""
        _reset_cache_manager()
        m1 = CacheManager()
        m1._hits = 42
        m2 = CacheManager()
        assert m2._hits == 42

    def test_lru_order_updated_on_get(self, monkeypatch, temp_db_path):
        store = CacheStore(temp_db_path)
        manager = CacheManager(store=store, max_entries=100)
        key = "lru-key"
        response = LLMResponse(content="x", model="m1", provider="p", input_tokens=1, output_tokens=1, cost=0, latency_ms=0)
        manager.set(key, response)
        time.sleep(0.001)
        manager.get(key)  # get 更新 LRU 时间
        assert key in manager._lru_order
