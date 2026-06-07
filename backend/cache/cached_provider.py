"""CachedProvider — 缓存装饰器

包裹任意 BaseProvider，对 temperature=0 的 chat 请求自动启用缓存。
chat_stream() 和 is_available() 直接透传给 inner provider。
"""
import logging
from typing import AsyncGenerator, Optional

from ..providers.base import BaseProvider, LLMResponse, StreamChunk
from .manager import CacheManager

logger = logging.getLogger("llm-router.cache")


class CachedProvider(BaseProvider):
    """缓存装饰器 Provider

    包裹一个真实 provider，自动为 temperature=0 的 chat 请求
    提供缓存读/写能力。流式请求不做缓存。
    """

    def __init__(self, inner: BaseProvider, cache: Optional[CacheManager] = None):
        # 继承 inner 的 name 和 config
        super().__init__(inner.name, inner.config)
        self.inner = inner
        self.cache = cache or CacheManager()

    async def chat(
        self,
        messages: list[dict],
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        timeout: int = 60,
        tools: Optional[list] = None,
        tool_choice: Optional[str] = None,
        **kwargs,
    ) -> LLMResponse:
        # 只缓存 temperature=0 的确定性请求
        if self.cache.should_cache(temperature):
            cache_key = CacheManager.generate_key(messages, model, tools)
            cached = self.cache.get(cache_key)
            if cached is not None:
                logger.debug("缓存命中: model=%s key=%s...", model, cache_key[:16])
                return cached

        # 未命中或非缓存请求，调用真实 provider
        call_kwargs = dict(messages=messages, model=model, temperature=temperature, max_tokens=max_tokens, timeout=timeout)
        if tools is not None:
            call_kwargs["tools"] = tools
        if tool_choice is not None:
            call_kwargs["tool_choice"] = tool_choice
        if kwargs:
            call_kwargs.update(kwargs)
        response = await self.inner.chat(**call_kwargs)

        # 将成功响应写入缓存
        if self.cache.should_cache(temperature) and not response.error:
            cache_key = CacheManager.generate_key(messages, model, tools)
            self.cache.set(cache_key, response)
            logger.debug("缓存写入: model=%s key=%s...", model, cache_key[:16])

        return response

    async def chat_stream(
        self,
        messages: list[dict],
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        timeout: int = 60,
        tools: Optional[list] = None,
        tool_choice: Optional[str] = None,
        **kwargs,
    ) -> AsyncGenerator[StreamChunk, None]:
        # 流式请求不缓存，直接透传
        call_kwargs = dict(messages=messages, model=model, temperature=temperature, max_tokens=max_tokens, timeout=timeout)
        if tools is not None:
            call_kwargs["tools"] = tools
        if tool_choice is not None:
            call_kwargs["tool_choice"] = tool_choice
        if kwargs:
            call_kwargs.update(kwargs)
        async for chunk in self.inner.chat_stream(**call_kwargs):
            yield chunk

    async def is_available(self, model: str = None) -> bool:
        return await self.inner.is_available(model)
