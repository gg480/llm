"""测试 Provider 工厂函数"""

from backend.providers import create_providers, get_provider
from backend.providers.base import BaseProvider
from backend.providers.ollama_provider import OllamaProvider
from backend.providers.litellm_provider import LiteLLMProvider
from backend.providers.router_provider import RouterProvider
from backend.cache import CachedProvider


class TestCreateProviders:
    def test_creates_providers_from_config(self, config_file):
        providers = create_providers(config_file)
        # 现在有 3 个 provider: deepseek, ollama, router
        assert len(providers) == 3
        assert "deepseek" in providers
        assert "ollama" in providers
        assert "router" in providers

    def test_ollama_provider_wrapped_with_cache(self, config_file):
        providers = create_providers(config_file)
        assert isinstance(providers["ollama"], CachedProvider)
        # CachedProvider 内部包裹的是 OllamaProvider
        assert isinstance(providers["ollama"].inner, OllamaProvider)

    def test_deepseek_provider_wrapped_with_cache(self, config_file):
        providers = create_providers(config_file)
        assert isinstance(providers["deepseek"], CachedProvider)
        # CachedProvider 内部包裹的是 LiteLLMProvider
        assert isinstance(providers["deepseek"].inner, LiteLLMProvider)

    def test_router_provider_type(self, config_file):
        providers = create_providers(config_file)
        assert isinstance(providers["router"], RouterProvider)

    def test_provider_has_base_url(self, config_file):
        providers = create_providers(config_file)
        # CachedProvider 透传 config
        assert providers["ollama"].config.base_url == "http://localhost:11434"
        assert providers["deepseek"].config.base_url == "https://api.deepseek.com"

    def test_provider_has_models(self, config_file):
        providers = create_providers(config_file)
        # CachedProvider 透传 config.models
        ollama_models = [m.id for m in providers["ollama"].config.models]
        assert "qwen2.5" in ollama_models
        assert "qwen2.5-coder" in ollama_models

        ds_models = [m.id for m in providers["deepseek"].config.models]
        assert "deepseek-chat" in ds_models

    def test_get_provider_by_name(self, config_file):
        providers = create_providers(config_file)
        p = get_provider("ollama", providers)
        assert p is not None
        assert p.name == "ollama"

    def test_get_provider_not_found(self, config_file):
        providers = create_providers(config_file)
        p = get_provider("nonexistent", providers)
        assert p is None

    def test_disabled_provider_excluded(self, tmp_path):
        config = """
providers:
  enabled_provider:
    enabled: true
    base_url: "http://localhost:11434"
    models:
      - id: test-model
        tier: local
        cost_per_mtok_input: 0
        cost_per_mtok_output: 0
  disabled_provider:
    enabled: false
    base_url: "http://localhost:11434"
    models:
      - id: test-model
        tier: local
        cost_per_mtok_input: 0
        cost_per_mtok_output: 0
"""
        config_path = tmp_path / "test_config.yaml"
        config_path.write_text(config, encoding="utf-8")
        providers = create_providers(str(config_path))
        assert "enabled_provider" in providers
        assert "disabled_provider" not in providers
        # 即使只有一个 enabled，router 也会加上
        assert "router" in providers

    def test_providers_are_baseprovider_subclass(self, config_file):
        providers = create_providers(config_file)
        for p in providers.values():
            assert isinstance(p, BaseProvider)

    def test_all_providers_have_is_available(self, config_file):
        import asyncio
        providers = create_providers(config_file)
        for name, p in providers.items():
            result = asyncio.run(p.is_available())
            assert isinstance(result, bool)
