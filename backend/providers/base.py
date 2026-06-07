from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional, AsyncGenerator


@dataclass
class ModelInfo:
    id: str
    tier: str
    cost_per_mtok_input: float
    cost_per_mtok_output: float


@dataclass
class ProviderConfig:
    enabled: bool
    api_key_env: Optional[str]
    base_url: str
    models: list[ModelInfo]


@dataclass
class LLMResponse:
    content: str
    model: str
    provider: str
    input_tokens: int
    output_tokens: int
    cost: float
    latency_ms: float
    error: Optional[str] = None
    first_token_ms: Optional[float] = None
    tool_calls: Optional[list] = None
    decision_source: str = "rule"


@dataclass
class StreamChunk:
    content: str
    finish_reason: Optional[str] = None
    tool_calls: Optional[list] = None


class BaseProvider(ABC):
    def __init__(self, name: str, config: ProviderConfig):
        self.name = name
        self.config = config

    @abstractmethod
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
        ...

    @abstractmethod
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
        ...

    @abstractmethod
    async def is_available(self, model: str = None) -> bool:
        ...

    def get_model(self, model_id: str) -> Optional[ModelInfo]:
        for m in self.config.models:
            if m.id == model_id:
                return m
        return None
