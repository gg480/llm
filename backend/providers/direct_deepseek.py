"""DirectDeepSeekProvider — 绕过 LiteLLM 直接调用 DeepSeek API

原因：LiteLLM 层的 DeepSeek 认证存在偶发异常（Authentication Fails governor），
但直连 DeepSeek API 正常。此 Provider 使用 httpx 直连，消除 LiteLLM 引入的不确定性。
"""
import time
import os
import logging
from typing import AsyncGenerator, Optional

import httpx

from .base import BaseProvider, ProviderConfig, LLMResponse, ModelInfo, StreamChunk

logger = logging.getLogger("llm-router.direct_deepseek")

DEEPSEEK_BASE = "https://api.deepseek.com"
DEEPSEEK_MODEL_MAP = {
    "deepseek-v4-pro": "deepseek-chat",
    "deepseek-v4-flash": "deepseek-chat",
}


class DirectDeepSeekProvider(BaseProvider):
    """直接调用 DeepSeek API 的 Provider，不经过 LiteLLM"""

    def __init__(self, name: str, config: ProviderConfig):
        super().__init__(name, config)

    def _resolve_model(self, model: str) -> str:
        return DEEPSEEK_MODEL_MAP.get(model, model)

    def _get_api_key(self) -> str:
        key = os.environ.get(self.config.api_key_env) if self.config.api_key_env else ""
        if not key:
            key = os.environ.get("DEEPSEEK_API_KEY", "")
        return key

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
        start = time.perf_counter()
        try:
            actual_model = self._resolve_model(model)
            api_key = self._get_api_key()
            if not api_key:
                return LLMResponse(
                    content="", model=model, provider=self.name,
                    input_tokens=0, output_tokens=0, cost=0.0, latency_ms=0.0,
                    error="DEEPSEEK_API_KEY 未设置",
                )

            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            }
            payload = {
                "model": actual_model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
            if tools is not None:
                payload["tools"] = tools
            if tool_choice is not None:
                payload["tool_choice"] = tool_choice
            # 透传额外参数
            for k in ("stop", "top_p", "frequency_penalty", "presence_penalty",
                      "response_format", "seed", "logprobs", "top_logprobs",
                      "parallel_tool_calls"):
                if k in kwargs:
                    payload[k] = kwargs[k]

            async with httpx.AsyncClient(timeout=