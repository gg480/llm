"""CompressedProvider — 压缩装饰器 Provider

Decorator 模式包裹 RouterProvider，在 chat()/chat_stream() 调用前压缩 messages。
与 CachedProvider 使用相同的 Decorator 模式，可组合使用。

组合方式（由外到内）：
  CompressedProvider(RouterProvider(...))
  CachedProvider(OllamaProvider(...))

注意：CompressedProvider 在 CachedProvider 外层（先压缩后缓存），
      因为压缩后的消息更稳定，有利于缓存命中。

压缩指标埋点：
- 每次压缩完成后记录：saved_tokens, saved_pct, elapsed_ms
- 通过 logger.info 输出，可被 log aggregator 采集
- 未来可接入 cost-tracker 做压缩 ROI 分析
"""

import logging
from typing import AsyncGenerator, Optional

from ..providers.base import BaseProvider, LLMResponse, StreamChunk
from .config import HeadroomConfig
from .compressor import HeadroomCompressor

logger = logging.getLogger("llm-router.headroom")


class CompressedProvider(BaseProvider):
    """压缩装饰器 Provider

    包裹 RouterProvider，在 chat()/chat_stream() 调用前压缩 messages。
    对 openai_chat_completions 完全透明。
    """

    def __init__(self, inner: BaseProvider, config: HeadroomConfig):
        # 继承 inner 的 name 和 config
        super().__init__(inner.name, inner.config)
        self.inner = inner
        self.config = config
        self.compressor = HeadroomCompressor(config)

        # 压缩统计（累计指标，可被外部读取）
        self.total_original_tokens = 0
        self.total_compressed_tokens = 0
        self.total_compress_ms = 0.0
        self.compress_count = 0
        self.skip_count = 0

    async def chat(
        self,
        messages: list[dict],
        model: str = "",
        temperature: float = 0.7,
        max_tokens: int = 4096,
        timeout: int = 60,
        routing_context: Optional[dict] = None,
        tools: Optional[list] = None,
        tool_choice: Optional[str | dict] = None,
        **kwargs,
    ) -> LLMResponse:
        logger.info("CompressedProvider.chat() 被调用, msgs=%d", len(messages))
        if self._should_compress(messages, tools):
            # compress() 内部已统计 token 变化，通过 self.compressor.last_* 暴露
            try:
                compressed = await self.compressor.compress(messages)
                original_tokens = self.compressor.last_original_tokens
                compressed_tokens = self.compressor.last_compressed_tokens
                self._record_metrics(original_tokens, compressed_tokens)
                messages = compressed
            except Exception as e:
                logger.warning("消息压缩失败，使用原始消息: %s", e)
                # 压缩失败时 original_tokens 为 0，record_metrics 记录 0 节省
                self._record_metrics(0, 0)
        else:
            self.skip_count += 1

        call_kwargs = dict(
            messages=messages, model=model, temperature=temperature,
            max_tokens=max_tokens, timeout=timeout,
        )
        if routing_context is not None:
            call_kwargs["routing_context"] = routing_context
        if tools is not None:
            call_kwargs["tools"] = tools
        if tool_choice is not None:
            call_kwargs["tool_choice"] = tool_choice
        if kwargs:
            call_kwargs.update(kwargs)
        return await self.inner.chat(**call_kwargs)

    async def chat_stream(
        self,
        messages: list[dict],
        model: str = "",
        temperature: float = 0.7,
        max_tokens: int = 4096,
        timeout: int = 60,
        routing_context: Optional[dict] = None,
        tools: Optional[list] = None,
        tool_choice: Optional[str | dict] = None,
        **kwargs,
    ) -> AsyncGenerator[StreamChunk, None]:
        if self._should_compress(messages, tools):
            try:
                compressed = await self.compressor.compress(messages)
                original_tokens = self.compressor.last_original_tokens
                compressed_tokens = self.compressor.last_compressed_tokens
                self._record_metrics(original_tokens, compressed_tokens)
                messages = compressed
            except Exception as e:
                logger.warning("流式消息压缩失败，使用原始消息: %s", e)
                self._record_metrics(0, 0)
        else:
            self.skip_count += 1

        call_kwargs = dict(
            messages=messages, model=model, temperature=temperature,
            max_tokens=max_tokens, timeout=timeout,
        )
        if routing_context is not None:
            call_kwargs["routing_context"] = routing_context
        if tools is not None:
            call_kwargs["tools"] = tools
        if tool_choice is not None:
            call_kwargs["tool_choice"] = tool_choice
        if kwargs:
            call_kwargs.update(kwargs)
        async for chunk in self.inner.chat_stream(**call_kwargs):
            yield chunk

    async def is_available(self, model: str = None) -> bool:
        # RouterProvider.is_available() 不接受 model 参数
        return await self.inner.is_available()

    def get_compression_stats(self) -> dict:
        """获取压缩统计指标"""
        if self.compress_count == 0:
            return {
                "enabled": self.config.enabled,
                "compress_count": 0,
                "skip_count": self.skip_count,
                "total_saved_tokens": 0,
                "avg_saved_pct": 0.0,
                "avg_latency_ms": 0.0,
            }
        total_saved = self.total_original_tokens - self.total_compressed_tokens
        avg_saved_pct = (total_saved / self.total_original_tokens * 100) if self.total_original_tokens > 0 else 0
        return {
            "enabled": self.config.enabled,
            "compress_count": self.compress_count,
            "skip_count": self.skip_count,
            "total_original_tokens": self.total_original_tokens,
            "total_compressed_tokens": self.total_compressed_tokens,
            "total_saved_tokens": total_saved,
            "avg_saved_pct": round(avg_saved_pct, 1),
            "avg_latency_ms": round(self.total_compress_ms / self.compress_count, 1),
        }

    def _record_metrics(self, original_tokens: int, compressed_tokens: int):
        """记录压缩指标"""
        self.total_original_tokens += original_tokens
        self.total_compressed_tokens += compressed_tokens
        self.compress_count += 1

    def _should_compress(self, messages: list[dict], tools: Optional[list]) -> bool:
        """判断是否应该压缩"""
        if not self.config.enabled:
            logger.debug("跳过压缩: 功能未启用")
            return False
        if tools and self.config.compress.skip_if_tools:
            logger.debug("跳过压缩: 有工具调用")
            return False
        if not messages:
            logger.debug("跳过压缩: 消息列表为空")
            return False
        logger.debug("将压缩 %d 条消息", len(messages))
        return True
