import time
import os
import logging
from typing import AsyncGenerator, Optional
import litellm
litellm.suppress_debug_info = True
litellm.set_verbose = False
from litellm import acompletion
from .base import BaseProvider, ProviderConfig, LLMResponse, ModelInfo, StreamChunk

logger = logging.getLogger("llm-router.litellm")

# LiteLLM 对新版 DeepSeek 模型名（deepseek-v4-pro/v4-flash）的流式解析不稳定。
# 映射到 deepseek-chat（官方别名，等价于 v4-flash 的非思考模式），
# 确保流式 SSE 解析正确。响应元信息仍返回原始 V4 名。
_DEEPSEEK_MODEL_MAP = {
    "deepseek-v4-pro": "deepseek-chat",
    "deepseek-v4-flash": "deepseek-chat",
}


class LiteLLMProvider(BaseProvider):
    def __init__(self, name: str, config: ProviderConfig):
        super().__init__(name, config)

    def _resolve_model(self, model: str) -> str:
        resolved = _DEEPSEEK_MODEL_MAP.get(model, model)
        if resolved != model:
            logger.debug("模型兼容映射: %s -> %s", model, resolved)
        return resolved

    def _get_api_key(self) -> Optional[str]:
        """从环境变量读取 API key"""
        if self.config.api_key_env:
            return os.environ.get(self.config.api_key_env)
        return None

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
            full_model = f"{self.name}/{actual_model}"
            api_key = self._get_api_key()
            call_kwargs = dict(
                model=full_model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                timeout=timeout,
            )
            if api_key:
                call_kwargs["api_key"] = api_key
            if tools is not None:
                call_kwargs["tools"] = tools
            if tool_choice is not None:
                call_kwargs["tool_choice"] = tool_choice
            for k in ("stop", "top_p", "frequency_penalty", "presence_penalty",
                      "response_format", "seed", "logprobs", "top_logprobs",
                      "parallel_tool_calls"):
                if k in kwargs:
                    call_kwargs[k] = kwargs[k]
            response = await acompletion(**call_kwargs)
            elapsed = (time.perf_counter() - start) * 1000
            usage = response.usage
            input_tokens = usage.prompt_tokens
            output_tokens = usage.completion_tokens
            model_info = self.get_model(model)
            if model_info:
                input_cost = (input_tokens / 1_000_000) * model_info.cost_per_mtok_input
                output_cost = (output_tokens / 1_000_000) * model_info.cost_per_mtok_output
                cost = input_cost + output_cost
            else:
                cost = 0.0
            message = response.choices[0].message
            tool_calls_raw = getattr(message, "tool_calls", None)
            tool_calls = None
            if tool_calls_raw:
                tool_calls = []
                for tc in tool_calls_raw:
                    tool_calls.append({
                        "id": tc.id,
                        "type": tc.type,
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    })
            return LLMResponse(
                content=message.content or "",
                model=model,
                provider=self.name,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cost=cost,
                latency_ms=round(elapsed, 2),
                tool_calls=tool_calls,
            )
        except Exception as e:
            elapsed = (time.perf_counter() - start) * 1000
            return LLMResponse(
                content="",
                model=model,
                provider=self.name,
                input_tokens=0,
                output_tokens=0,
                cost=0.0,
                latency_ms=round(elapsed, 2),
                error=str(e),
            )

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
        try:
            actual_model = self._resolve_model(model)
            full_model = f"{self.name}/{actual_model}"
            api_key = self._get_api_key()
            call_kwargs = dict(
                model=full_model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                timeout=timeout,
                stream=True,
            )
            if api_key:
                call_kwargs["api_key"] = api_key
            if tools is not None:
                call_kwargs["tools"] = tools
            if tool_choice is not None:
                call_kwargs["tool_choice"] = tool_choice
            for k in ("stop", "top_p", "frequency_penalty", "presence_penalty",
                      "response_format", "seed", "logprobs", "top_logprobs",
                      "parallel_tool_calls"):
                if k in kwargs:
                    call_kwargs[k] = kwargs[k]
            response = await acompletion(**call_kwargs)
            async for chunk in response:
                delta = chunk.choices[0].delta if chunk.choices else None
                if delta:
                    if delta.content:
                        yield StreamChunk(content=delta.content)
                    tool_calls_raw = getattr(delta, "tool_calls", None)
                    if tool_calls_raw:
                        tool_calls = []
                        for tc in tool_calls_raw:
                            entry = {"index": tc.index, "id": getattr(tc, "id", None), "type": getattr(tc, "type", None)}
                            func = getattr(tc, "function", None)
                            if func:
                                entry["function"] = {"name": func.name or "", "arguments": func.arguments or ""}
                            tool_calls.append(entry)
                        yield StreamChunk(content="", tool_calls=tool_calls)
                finish = chunk.choices[0].finish_reason if chunk.choices else None
                if finish:
                    yield StreamChunk(content="", finish_reason=finish)
                    return
        except Exception as e:
            yield StreamChunk(content="", finish_reason=f"error: {e}")

    async def is_available(self, model: str = None) -> bool:
        api_key = os.environ.get(self.config.api_key_env) if self.config.api_key_env else None
        return bool(api_key) if self.config.api_key_env else self.config.enabled

    @classmethod
    def from_config(cls, name: str, raw: dict) -> "LiteLLMProvider":
        models = [ModelInfo(**m) for m in raw.get("models", [])]
        config = ProviderConfig(
            enabled=raw.get("enabled", True),
            api_key_env=raw.get("api_key_env"),
            base_url=raw.get("base_url", ""),
            models=models,
        )
        return cls(name, config)
