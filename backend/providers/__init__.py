"""Provider 工厂 — 从配置加载 Provider 实例"""

import logging

import yaml
from pathlib import Path

from .base import BaseProvider
from .ollama_provider import OllamaProvider
from .litellm_provider import LiteLLMProvider
from .router_provider import RouterProvider

logger = logging.getLogger("llm-router.providers")

PROVIDER_MAP: dict[str, type[BaseProvider]] = {
    "ollama": OllamaProvider,
}


def create_providers(
    config_path: str | None = None,
    use_cache: bool = True,
) -> dict[str, BaseProvider]:
    from ..cache import CachedProvider
    from ..headroom import CompressedProvider, HeadroomConfig

    if config_path is None:
        config_path = str(Path(__file__).resolve().parent.parent / "config.yaml")

    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    providers_config = config.get("providers", {})
    raw_providers: dict[str, BaseProvider] = {}

    for name, raw in providers_config.items():
        if not raw.get("enabled", False):
            continue
        provider_cls = PROVIDER_MAP.get(name)
        if provider_cls is None:
            provider_cls = LiteLLMProvider
        provider = provider_cls.from_config(name, raw)

        # 用 CachedProvider 包裹（仅对 temperature=0 的请求启缓存）
        if use_cache:
            provider = CachedProvider(provider)
            logger.debug("Provider %s 已用 CachedProvider 包裹", name)

        raw_providers[name] = provider

    # 创建 RouterProvider（包装所有 provider 实现智能路由）
    router = RouterProvider("router", raw_providers)

    # 用 CompressedProvider 包裹 RouterProvider（在路由前压缩消息）
    headroom_config = HeadroomConfig.from_dict(config.get("headroom"))
    if headroom_config.enabled:
        router = CompressedProvider(router, headroom_config)
        logger.info("RouterProvider 已用 CompressedProvider 包裹（压缩已启用）")
    else:
        logger.debug("Headroom 压缩未启用，RouterProvider 直接使用")

    result = dict(raw_providers)
    result["router"] = router

    return result


def get_provider(name: str, providers: dict[str, BaseProvider] | None = None) -> BaseProvider | None:
    if providers is None:
        providers = create_providers()
    return providers.get(name)
