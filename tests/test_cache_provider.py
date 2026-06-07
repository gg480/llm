"""CachedProvider 单元测试

覆盖装饰器模式、命中返回缓存、未命中调 inner、
流式透传、temperature!=0 跳过缓存。
"""
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from backend.cache.cached_provider import CachedProvider
from backend.cache.manager import CacheManager
from backend.cache.store import CacheStore
from backend.providers.base import BaseProvider, LLMResponse, ProviderConfig, ModelInfo


class MockProvider(BaseProvider):
    """最小化 Mock Provider，不依赖实际 API"""

    def __init__(self, name="mock", available=True):
        config = ProviderConfig(
            enabled=True,
            api_key_env=None,
            base_url="http://mock",
            models=[ModelInfo(id="m1", tier="local", cost_per_mtok_input=0, cost_per_mtok_output=0)],
        )
        super().__init__(name, config)
        self._available = available
        self.chat_call_count = 0
        self.chat_stream_call_count = 0

    async def chat(self, messages, model, temperature=0.7, max_tokens=4096, timeout=60):
        self.chat_call_count += 1
        return LLMResponse(
            content=f"response from {model}",
            model=model,
            provider=self.name,
            input_tokens=10,
            output_tokens=5,
            cost=0.0,
            latency_ms=10,
        )

    async def chat_stream(self, messages, model, temperature=0.7, max_tokens=4096, timeout=60):
        self.chat_stream_call_count += 1
        from backend.providers.base import StreamChunk
        yield StreamChunk(content="chunk1")
        yield StreamChunk(content="chunk2")

    async def is_available(self, model: str = None):
        return self._available


class ErrorMockProvider(MockProvider):
    """返回错误的 Mock Provider"""

    async def chat(self, messages, model, temperature=0.7, max_tokens=4096, timeout=60):
        self.chat_call_count += 1
        return LLMResponse(
            content="", model=model, provider=self.name,
            input_tokens=0, output_tokens=0, cost=0, latency_ms=0,
            error="API Error",
        )


class TestCachedProvider:
    def test_inherits_inner_name_and_config(self):
        inner = MockProvider("test-provider")
        cached = CachedProvider(inner)
        assert cached.name == "test-provider"
        assert cached.config == inner.config

    @pytest.mark.asyncio
    async def test_chat_temperature_zero_cache_hit(self, monkeypatch, temp_db_path):
        """temperature=0 且缓存命中时，不调 inner"""
        store = CacheStore(temp_db_path)
        manager = CacheManager(store=store, max_entries=100)

        # 先写入一条缓存
        messages = [{"role": "user", "content": "hello"}]
        key = CacheManager.generate_key(messages, "m1")
        cached_response = LLMResponse(
            content="cached result", model="m1", provider="mock",
            input_tokens=5, output_tokens=3, cost=0, latency_ms=1,
        )
        manager.set(key, cached_response)

        inner = MockProvider()
        cached = CachedProvider(inner, cache=manager)
        result = await cached.chat(messages, "m1", temperature=0.0)
        assert result.content == "cached result"
        assert inner.chat_call_count == 0  # 未调 inner

    @pytest.mark.asyncio
    async def test_chat_temperature_zero_cache_miss(self, monkeypatch, temp_db_path):
        """temperature=0 且缓存未命中时，调 inner 并写入缓存"""
        store = CacheStore(temp_db_path)
        manager = CacheManager(store=store, max_entries=100)

        inner = MockProvider()
        cached = CachedProvider(inner, cache=manager)
        messages = [{"role": "user", "content": "new request"}]
        result = await cached.chat(messages, "m1", temperature=0.0)
        assert result.content == "response from m1"
        assert inner.chat_call_count == 1

        # 验证已写入缓存
        key = CacheManager.generate_key(messages, "m1")
        cached_result = manager.get(key)
        assert cached_result is not None
        assert cached_result.content == "response from m1"

    @pytest.mark.asyncio
    async def test_chat_temperature_non_zero_no_cache(self, monkeypatch, temp_db_path):
        """temperature!=0 时直接透传，不读写缓存"""
        store = CacheStore(temp_db_path)
        manager = CacheManager(store=store, max_entries=100)

        inner = MockProvider()
        cached = CachedProvider(inner, cache=manager)
        messages = [{"role": "user", "content": "hello"}]
        result = await cached.chat(messages, "m1", temperature=0.7)
        assert result.content == "response from m1"
        assert inner.chat_call_count == 1

        # 第二次调同参数，由于 temp!=0，仍不命中缓存
        result2 = await cached.chat(messages, "m1", temperature=0.7)
        assert inner.chat_call_count == 2

    @pytest.mark.asyncio
    async def test_chat_error_response_not_cached(self, monkeypatch, temp_db_path):
        """有 error 的响应不写入缓存"""
        store = CacheStore(temp_db_path)
        manager = CacheManager(store=store, max_entries=100)

        inner = ErrorMockProvider()
        cached = CachedProvider(inner, cache=manager)
        messages = [{"role": "user", "content": "test"}]
        result = await cached.chat(messages, "m1", temperature=0.0)
        assert result.error == "API Error"

        # 不应写入缓存
        key = CacheManager.generate_key(messages, "m1")
        assert manager.get(key) is None

    @pytest.mark.asyncio
    async def test_chat_stream_passthrough(self, monkeypatch, temp_db_path):
        """流式请求透传，不做缓存"""
        store = CacheStore(temp_db_path)
        manager = CacheManager(store=store, max_entries=100)

        inner = MockProvider()
        cached = CachedProvider(inner, cache=manager)
        messages = [{"role": "user", "content": "stream test"}]

        chunks = []
        async for chunk in cached.chat_stream(messages, "m1", temperature=0.0):
            chunks.append(chunk)
        assert len(chunks) == 2
        assert chunks[0].content == "chunk1"
        assert chunks[1].content == "chunk2"
        assert inner.chat_stream_call_count == 1

    @pytest.mark.asyncio
    async def test_is_available_passthrough(self):
        inner = MockProvider(available=True)
        cached = CachedProvider(inner)
        assert await cached.is_available() is True

        inner2 = MockProvider(available=False)
        cached2 = CachedProvider(inner2)
        assert await cached2.is_available() is False

    @pytest.mark.asyncio
    async def test_chat_cache_multiple_models(self, monkeypatch, temp_db_path):
        """不同 model 的缓存不干扰"""
        store = CacheStore(temp_db_path)
        manager = CacheManager(store=store, max_entries=100)
        inner = MockProvider()
        cached = CachedProvider(inner, cache=manager)
        messages = [{"role": "user", "content": "hello"}]

        r1 = await cached.chat(messages, "model-a", temperature=0.0)
        assert r1.model == "model-a"
        r2 = await cached.chat(messages, "model-b", temperature=0.0)
        assert r2.model == "model-b"

        # 再次调用应命中各自的缓存
        inner.chat_call_count = 0
        r1_cached = await cached.chat(messages, "model-a", temperature=0.0)
        assert r1_cached.model == "model-a"
        assert inner.chat_call_count == 0  # 命中缓存

    @pytest.mark.asyncio
    async def test_cache_ttl_expired_retriggers_inner(self, monkeypatch, temp_db_path):
        """TTL 过期后重新调 inner"""
        store = CacheStore(temp_db_path)
        manager = CacheManager(store=store, max_entries=100)
        inner = MockProvider()
        cached = CachedProvider(inner, cache=manager)
        messages = [{"role": "user", "content": "ttl test"}]

        # 写入一个立即过期的缓存
        key = CacheManager.generate_key(messages, "m1")
        expired_response = LLMResponse(
            content="stale", model="m1", provider="mock",
            input_tokens=0, output_tokens=0, cost=0, latency_ms=0,
        )
        manager.set(key, expired_response, ttl=0)

        result = await cached.chat(messages, "m1", temperature=0.0)
        # TTL 过期，应调 inner 获取新结果
        assert inner.chat_call_count == 1
        assert result.content == "response from m1"
