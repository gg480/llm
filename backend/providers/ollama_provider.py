import json
import time
import logging
import httpx
from typing import AsyncGenerator, Optional
from .base import BaseProvider, ProviderConfig, LLMResponse, ModelInfo, StreamChunk

logger = logging.getLogger("llm-router.ollama")


class OllamaProvider(BaseProvider):
    def __init__(self, name: str, config: ProviderConfig):
        super().__init__(name, config)
        self._available = None
        self._last_check = 0.0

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
            if tools is not None:
                logger.warning("OllamaProvider does not support tools, downgrading to plain text")
            async with httpx.AsyncClient(timeout=timeout) as client:
                payload = {
                    "model": model,
                    "messages": messages,
                    "options": {
                        "temperature": temperature,
                        "num_predict": max_tokens,
                    },
                    "stream": False,
                }
                if tools is not None:
                    payload["tools"] = tools
                resp = await client.post(
                    f"{self.config.base_url}/api/chat",
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()
            elapsed = (time.perf_counter() - start) * 1000
            msg = data.get("message", {})
            content = msg.get("content", "")
            tool_calls_raw = msg.get("tool_calls", None)
            tool_calls = None
            if tool_calls_raw:
                tool_calls = []
                for tc in tool_calls_raw:
                    tool_calls.append({
                        "id": tc.get("id", ""),
                        "type": tc.get("type", "function"),
                        "function": tc.get("function", {}),
                    })
            eval_count = data.get("eval_count", 0)
            return LLMResponse(
                content=content,
                model=model,
                provider=self.name,
                input_tokens=data.get("prompt_eval_count", 0),
                output_tokens=eval_count,
                cost=0.0,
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
            if tools is not None:
                logger.warning("OllamaProvider does not support tools in streaming, downgrading to plain text")
            async with httpx.AsyncClient(timeout=timeout) as client:
                payload = {
                    "model": model,
                    "messages": messages,
                    "options": {
                        "temperature": temperature,
                        "num_predict": max_tokens,
                    },
                    "stream": True,
                }
                if tools is not None:
                    payload["tools"] = tools
                async with client.stream(
                    "POST", f"{self.config.base_url}/api/chat", json=payload
                ) as resp:
                    resp.raise_for_status()
                    async for line in resp.aiter_lines():
                        if not line.strip():
                            continue
                        data = json.loads(line)
                        if data.get("done"):
                            finish_reason = data.get("done_reason", "stop")
                            yield StreamChunk(content="", finish_reason=finish_reason)
                            return
                        msg = data.get("message", {})
                        content = msg.get("content", "")
                        tool_calls_raw = msg.get("tool_calls", None)
                        tool_calls = None
                        if tool_calls_raw:
                            tool_calls = []
                            for tc in tool_calls_raw:
                                tool_calls.append({
                                    "index": 0,
                                    "id": tc.get("id", ""),
                                    "type": tc.get("type", "function"),
                                    "function": tc.get("function", {}),
                                })
                        if content:
                            yield StreamChunk(content=content)
                        if tool_calls:
                            yield StreamChunk(content="", tool_calls=tool_calls)
        except Exception as e:
            yield StreamChunk(content="", finish_reason=f"error: {e}")

    async def is_available(self, model: str = None) -> bool:
        now = time.time()
        if self._available is not None and (now - self._last_check) < 30.0:
            return self._available
        try:
            async with httpx.AsyncClient(timeout=3) as client:
                resp = await client.get(f"{self.config.base_url}/api/tags")
                self._available = resp.status_code == 200
                if self._available and model:
                    data = resp.json()
                    models = [m.get("name", "") for m in data.get("models", [])]
                    self._available = model in models
        except Exception:
            self._available = False
        self._last_check = now
        return self._available

    @classmethod
    def from_config(cls, name: str, raw: dict) -> "OllamaProvider":
        models = [ModelInfo(**m) for m in raw.get("models", [])]
        config = ProviderConfig(
            enabled=raw.get("enabled", False),
            api_key_env=None,
            base_url=raw.get("base_url", "http://localhost:11434"),
            models=models,
        )
        return cls(name, config)
