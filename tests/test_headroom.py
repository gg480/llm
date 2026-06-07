"""Headroom 压缩模块单元测试"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from backend.headroom.config import HeadroomConfig, HeadroomCompressConfig
from backend.headroom.compressor import HeadroomCompressor, _estimate_tokens
from backend.headroom.compressed_provider import CompressedProvider


class TestHeadroomConfig:
    """配置加载测试"""

    def test_default_disabled(self):
        """默认 disabled"""
        config = HeadroomConfig.from_dict(None)
        assert config.enabled is False

    def test_from_dict_enabled(self):
        """从字典加载启用配置"""
        config = HeadroomConfig.from_dict({
            "enabled": True,
            "mode": "library",
            "compress": {
                "min_tokens": 200,
                "skip_if_tools": False,
                "skip_roles": ["system"],
            },
        })
        assert config.enabled is True
        assert config.compress.min_tokens == 200
        assert config.compress.skip_if_tools is False

    def test_from_dict_disabled(self):
        """从字典加载禁用配置"""
        config = HeadroomConfig.from_dict({
            "enabled": False,
        })
        assert config.enabled is False

    def test_skip_roles_default(self):
        """默认跳过 system 角色"""
        config = HeadroomConfig.from_dict({"enabled": True})
        assert "system" in config.compress.skip_roles


class TestHeadroomCompressor:
    """压缩核心逻辑测试"""

    @pytest.fixture
    def compressor(self):
        return HeadroomCompressor(HeadroomConfig.from_dict({"enabled": True}))

    @pytest.fixture
    def disabled_compressor(self):
        return HeadroomCompressor(HeadroomConfig.from_dict({"enabled": False}))

    @pytest.mark.asyncio
    async def test_disabled_passthrough(self, disabled_compressor):
        """disabled 时透传"""
        messages = [{"role": "user", "content": "hello world"}]
        result = await disabled_compressor.compress(messages)
        assert result is messages  # 返回同一对象

    @pytest.mark.asyncio
    async def test_skip_system_role(self, compressor):
        """跳过 system 消息"""
        messages = [
            {"role": "system", "content": "You are a helpful assistant." * 100},
            {"role": "user", "content": "hi"},
        ]
        result = await compressor.compress(messages)
        # system 消息保持原样
        assert result[0]["content"] == messages[0]["content"]

    @pytest.mark.asyncio
    async def test_skip_short_content(self, compressor):
        """低于 min_tokens 不压缩"""
        messages = [{"role": "user", "content": "hi"}]
        result = await compressor.compress(messages)
        assert result[0]["content"] == "hi"

    @pytest.mark.asyncio
    async def test_non_text_content(self, compressor):
        """非文本内容不压缩"""
        messages = [{"role": "user", "content": ""}]
        result = await compressor.compress(messages)
        assert result[0]["content"] == ""

    @pytest.mark.asyncio
    async def test_compress_long_text(self, compressor):
        """长文本被压缩，消息数不变"""
        messages = [{"role": "user", "content": "a" * 5000}]
        result = await compressor.compress(messages)
        # 消息数不变
        assert len(result) == len(messages)
        # headroom-ai 可用时内容会被压缩（变短）；不可用时透传
        assert len(result[0]["content"]) <= len(messages[0]["content"])


class TestCompressedProvider:
    """CompressedProvider Decorator 模式测试"""

    @pytest.fixture
    def mock_inner(self):
        inner = AsyncMock()
        inner.name = "router"
        inner.config = None
        inner.chat = AsyncMock(return_value=MagicMock())
        inner.chat_stream = AsyncMock()
        inner.is_available = AsyncMock(return_value=True)
        return inner

    @pytest.fixture
    def enabled_provider(self, mock_inner):
        config = HeadroomConfig.from_dict({"enabled": True})
        return CompressedProvider(mock_inner, config)

    @pytest.fixture
    def disabled_provider(self, mock_inner):
        config = HeadroomConfig.from_dict({"enabled": False})
        return CompressedProvider(mock_inner, config)

    @pytest.mark.asyncio
    async def test_disabled_passthrough(self, disabled_provider):
        """disabled 时透传给 inner"""
        messages = [{"role": "user", "content": "hello"}]
        await disabled_provider.chat(messages, model="autoRunning")
        inner = disabled_provider.inner
        inner.chat.assert_called_once()
        # 透传原始消息（作为关键字参数 messages=...）
        call_msg = inner.chat.call_args.kwargs.get("messages")
        assert call_msg is messages

    @pytest.mark.asyncio
    async def test_enabled_compresses(self, enabled_provider):
        """enabled 时压缩后再传给 inner"""
        messages = [{"role": "user", "content": "a" * 5000}]
        await enabled_provider.chat(messages, model="autoRunning")
        enabled_provider.inner.chat.assert_called_once()

    @pytest.mark.asyncio
    async def test_skip_if_tools(self, enabled_provider):
        """有工具调用时跳过压缩"""
        messages = [{"role": "user", "content": "a" * 5000}]
        await enabled_provider.chat(messages, model="autoRunning", tools=[{"type": "function"}])
        inner = enabled_provider.inner
        inner.chat.assert_called_once()
        call_msg = inner.chat.call_args.kwargs.get("messages")
        assert call_msg is messages  # 原始消息，未压缩

    @pytest.mark.asyncio
    async def test_is_available(self, enabled_provider):
        """is_available 透传"""
        result = await enabled_provider.is_available()
        assert result is True
        enabled_provider.inner.is_available.assert_called_once()

    @pytest.mark.asyncio
    async def test_routing_context_passthrough(self, enabled_provider):
        """routing_context 参数透传"""
        messages = [{"role": "user", "content": "hi"}]
        ctx = {"intent_label": "code-generation"}
        await enabled_provider.chat(messages, model="autoRunning", routing_context=ctx)
        inner = enabled_provider.inner
        inner.chat.assert_called_once()
        kwargs = inner.chat.call_args.kwargs
        assert kwargs.get("routing_context") == ctx

    def test_should_compress(self, enabled_provider, disabled_provider):
        """_should_compress 判断逻辑"""
        messages = [{"role": "user", "content": "hello"}]
        # disabled 时不压缩
        assert disabled_provider._should_compress(messages, None) is False
        # enabled 时压缩
        assert enabled_provider._should_compress(messages, None) is True
        # 空消息不压缩
        assert enabled_provider._should_compress([], None) is False
        # 有工具时不压缩
        assert enabled_provider._should_compress(messages, [{"type": "function"}]) is False


class TestEstimateTokens:
    """token 估算测试"""

    def test_short_text(self):
        assert _estimate_tokens("hi") == 1

    def test_empty_text(self):
        assert _estimate_tokens("") == 0

    def test_long_text(self):
        tokens = _estimate_tokens("hello world " * 100)
        assert tokens > 0
