"""Provider 层单元测试：数据类和抽象基类。"""

from typing import Optional
from abc import ABC, abstractmethod

import pytest

from backend.providers.base import (
    ModelInfo,
    ProviderConfig,
    LLMResponse,
    BaseProvider,
)


# ============================================================
# ModelInfo 数据类
# ============================================================

class TestModelInfo:
    def test_create_minimal(self):
        """最基本的 ModelInfo 创建。"""
        m = ModelInfo(
            id="deepseek-chat",
            tier="budget",
            cost_per_mtok_input=0.30,
            cost_per_mtok_output=0.50,
        )
        assert m.id == "deepseek-chat"
        assert m.tier == "budget"
        assert m.cost_per_mtok_input == 0.30
        assert m.cost_per_mtok_output == 0.50

    def test_local_model_zero_cost(self):
        """本地模型的 cost 应为 0。"""
        m = ModelInfo(
            id="qwen2.5",
            tier="local",
            cost_per_mtok_input=0.0,
            cost_per_mtok_output=0.0,
        )
        assert m.cost_per_mtok_input == 0.0
        assert m.cost_per_mtok_output == 0.0

    def test_field_types(self):
        """验证各字段类型正确。"""
        m = ModelInfo(
            id="gpt-4",
            tier="premium",
            cost_per_mtok_input=10.0,
            cost_per_mtok_output=30.0,
        )
        assert isinstance(m.id, str)
        assert isinstance(m.tier, str)
        assert isinstance(m.cost_per_mtok_input, float)
        assert isinstance(m.cost_per_mtok_output, float)

    def test_immutable_like_behaviour(self):
        """验证数据类默认行为：可修改（dataclass 默认 mutable）。"""
        m = ModelInfo(
            id="test-model",
            tier="budget",
            cost_per_mtok_input=1.0,
            cost_per_mtok_output=2.0,
        )
        m.id = "renamed"
        assert m.id == "renamed"


# ============================================================
# ProviderConfig 数据类
# ============================================================

class TestProviderConfig:
    def test_create_full(self):
        """完整字段创建。"""
        models = [
            ModelInfo("m1", "budget", 0.3, 0.5),
            ModelInfo("m2", "local", 0.0, 0.0),
        ]
        cfg = ProviderConfig(
            enabled=True,
            api_key_env="DEEPSEEK_API_KEY",
            base_url="https://api.deepseek.com",
            models=models,
        )
        assert cfg.enabled is True
        assert cfg.api_key_env == "DEEPSEEK_API_KEY"
        assert cfg.base_url == "https://api.deepseek.com"
        assert len(cfg.models) == 2

    def test_create_with_empty_models(self):
        """models 为空列表的场景（如配置错误时）。"""
        cfg = ProviderConfig(
            enabled=False,
            api_key_env=None,
            base_url="",
            models=[],
        )
        assert cfg.enabled is False
        assert cfg.api_key_env is None
        assert cfg.base_url == ""
        assert cfg.models == []

    def test_create_with_none_api_key(self):
        """本地 provider 不需要 API Key。"""
        cfg = ProviderConfig(
            enabled=True,
            api_key_env=None,
            base_url="http://localhost:11434",
            models=[],
        )
        assert cfg.api_key_env is None
        assert cfg.enabled is True

    def test_field_types(self):
        """验证字段类型。"""
        cfg = ProviderConfig(
            enabled=True,
            api_key_env="KEY",
            base_url="http://example.com",
            models=[],
        )
        assert isinstance(cfg.enabled, bool)
        assert isinstance(cfg.api_key_env, (str, type(None)))
        assert isinstance(cfg.base_url, str)
        assert isinstance(cfg.models, list)


# ============================================================
# LLMResponse 数据类
# ============================================================

class TestLLMResponse:
    def test_create_success_response(self):
        """成功响应的 LLMResponse 创建。"""
        resp = LLMResponse(
            content="Hello!",
            model="deepseek-chat",
            provider="deepseek",
            input_tokens=50,
            output_tokens=100,
            cost=0.00015,
            latency_ms=2500.5,
        )
        assert resp.content == "Hello!"
        assert resp.model == "deepseek-chat"
        assert resp.provider == "deepseek"
        assert resp.input_tokens == 50
        assert resp.output_tokens == 100
        assert resp.cost == 0.00015
        assert resp.latency_ms == 2500.5
        assert resp.error is None  # 默认值

    def test_create_with_error(self):
        """带错误的响应创建。"""
        resp = LLMResponse(
            content="",
            model="deepseek-chat",
            provider="deepseek",
            input_tokens=0,
            output_tokens=0,
            cost=0.0,
            latency_ms=5000.0,
            error="Rate limit exceeded",
        )
        assert resp.content == ""
        assert resp.error == "Rate limit exceeded"
        assert resp.cost == 0.0

    def test_error_defaults_to_none(self):
        """error 字段默认值为 None。"""
        resp = LLMResponse(
            content="ok",
            model="m",
            provider="p",
            input_tokens=1,
            output_tokens=1,
            cost=0.0,
            latency_ms=100.0,
        )
        assert resp.error is None

    def test_latency_ms_float_precision(self):
        """验证 latency_ms 为 float 类型。"""
        resp = LLMResponse(
            content="",
            model="m",
            provider="p",
            input_tokens=0,
            output_tokens=0,
            cost=0.0,
            latency_ms=1234.56,
        )
        assert isinstance(resp.latency_ms, float)
        assert resp.latency_ms == 1234.56


# ============================================================
# BaseProvider 抽象类
# ============================================================

class TestBaseProvider:
    def test_cannot_instantiate_abstract(self):
        """直接实例化 BaseProvider 应该抛出 TypeError。"""
        with pytest.raises(TypeError):
            BaseProvider("test", ProviderConfig(True, None, "", []))

    def test_concrete_subclass_works(self):
        """实现所有抽象方法后可以正常实例化。"""

        class DummyProvider(BaseProvider):
            async def chat(self, messages, model, temperature=0.7, max_tokens=4096, timeout=60):
                return LLMResponse(
                    content="dummy",
                    model=model,
                    provider=self.name,
                    input_tokens=0, output_tokens=0,
                    cost=0.0, latency_ms=0.0,
                )

            async def chat_stream(self, messages, model, temperature=0.7, max_tokens=4096, timeout=60):
                from backend.providers.base import StreamChunk
                yield StreamChunk(content="dummy")
                yield StreamChunk(content="", finish_reason="stop")

            async def is_available(self) -> bool:
                return True

        provider = DummyProvider("dummy", ProviderConfig(True, None, "", []))
        assert provider.name == "dummy"
        assert provider.config.enabled is True
        # is_available 是异步方法，不能用 is True 直接断言
        import asyncio
        assert asyncio.run(provider.is_available()) is True

    def test_subclass_missing_chat_raises_typeerror(self):
        """缺少 chat 方法时无法实例化。"""
        with pytest.raises(TypeError):

            class IncompleteProvider(BaseProvider):
                async def is_available(self) -> bool:
                    return True

            IncompleteProvider("bad", ProviderConfig(True, None, "", []))

    def test_subclass_missing_is_available_raises_typeerror(self):
        """缺少 is_available 方法时无法实例化。"""
        with pytest.raises(TypeError):

            class IncompleteProvider(BaseProvider):
                async def chat(self, messages, model, **kwargs):
                    return None

            IncompleteProvider("bad", ProviderConfig(True, None, "", []))

    def test_get_model_finds_existing(self):
        """get_model 能找到已注册的模型。"""
        models = [
            ModelInfo("deepseek-chat", "budget", 0.3, 0.5),
            ModelInfo("deepseek-coder", "budget", 0.5, 1.0),
        ]
        config = ProviderConfig(True, None, "", models)

        class DummyProvider(BaseProvider):
            async def chat(self, messages, model, temperature=0.7, max_tokens=4096, timeout=60):
                return LLMResponse("", model, self.name, 0, 0, 0.0, 0.0)

            async def chat_stream(self, messages, model, temperature=0.7, max_tokens=4096, timeout=60):
                from backend.providers.base import StreamChunk
                yield StreamChunk(content="", finish_reason="stop")

            async def is_available(self) -> bool:
                return True

        provider = DummyProvider("dummy", config)

        found = provider.get_model("deepseek-chat")
        assert found is not None
        assert found.id == "deepseek-chat"
        assert found.tier == "budget"

    def test_get_model_returns_none_for_unknown(self):
        """get_model 对未注册模型返回 None。"""
        config = ProviderConfig(True, None, "", [
            ModelInfo("only-model", "local", 0.0, 0.0),
        ])

        class DummyProvider(BaseProvider):
            async def chat(self, messages, model, temperature=0.7, max_tokens=4096, timeout=60):
                return LLMResponse("", model, self.name, 0, 0, 0.0, 0.0)

            async def chat_stream(self, messages, model, temperature=0.7, max_tokens=4096, timeout=60):
                from backend.providers.base import StreamChunk
                yield StreamChunk(content="", finish_reason="stop")

            async def is_available(self) -> bool:
                return True

        provider = DummyProvider("dummy", config)
        assert provider.get_model("non-existent") is None

    def test_get_model_with_empty_models(self):
        """models 为空列表时 get_model 返回 None。"""
        config = ProviderConfig(True, None, "", [])

        class DummyProvider(BaseProvider):
            async def chat(self, messages, model, temperature=0.7, max_tokens=4096, timeout=60):
                return LLMResponse("", model, self.name, 0, 0, 0.0, 0.0)

            async def chat_stream(self, messages, model, temperature=0.7, max_tokens=4096, timeout=60):
                from backend.providers.base import StreamChunk
                yield StreamChunk(content="", finish_reason="stop")

            async def is_available(self) -> bool:
                return True

        provider = DummyProvider("dummy", config)
        assert provider.get_model("anything") is None
