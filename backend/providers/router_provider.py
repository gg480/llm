"""RouterProvider — 三层智能路由 Provider

路由策略（按优先级）：
1. 意图感知层：接收 intent_label 和 task_id，直接映射到模型
2. 模式匹配层：参考 PatternMiner 历史模式（需要外部传入 pattern_hints）
3. 规则兜底层：tokens + 代码检测（原有逻辑）

模型参数处理：
- model="" 或 model="autoRunning" → 走完整三层路由决策
- model=真实模型名（如 "deepseek-v4-flash"）→ 直连对应 provider
- 两个路径共存互不冲突

fallback：primary 不可用时自动切换到另一 provider
"""
import logging
import re
import time
from dataclasses import dataclass, field
from typing import AsyncGenerator, Optional

from .base import BaseProvider, LLMResponse, StreamChunk

logger = logging.getLogger("llm-router.router")

try:
    import tiktoken
    _TIKTOKEN_AVAILABLE = True
    _ENCODING = tiktoken.get_encoding("cl100k_base")
except ImportError:
    _TIKTOKEN_AVAILABLE = False
    _ENCODING = None

_CODE_PATTERNS = [
    r"^import\s", r"^from\s+\S+\s+import\s", r"^def\s+\w+\s*\(",
    r"^class\s+\w+", r"^function\s+\w+\s*\(", r"^<\w+[^>]*>",
    r"^const\s+\w+\s*=", r"^let\s+\w+\s*=", r"^var\s+\w+\s*=",
    r"^public\s+(class|interface|enum)", r"^private\s+\w+",
    r"^SELECT\s", r"^CREATE\s+(TABLE|INDEX|VIEW)", r"^#include",
    r"^package\s", r"^namespace\s", r"^using\s", r"^module\s",
    r"^fn\s+\w+", r"^func\s+\w+",
]

_CODE_REGEX = re.compile("|".join(_CODE_PATTERNS), re.MULTILINE)

LOCAL_MODEL = "local-qwen:latest"
CLOUD_MODEL = "deepseek-v4-flash"
LOCAL_PROVIDER = "ollama"
CLOUD_PROVIDER = "deepseek"

# 真实模型名到 provider 的映射（用于非 autoRunning 的直连模式）
_MODEL_TO_PROVIDER: dict[str, str] = {
    "deepseek-v4-pro": "deepseek",
    "deepseek-v4-flash": "deepseek",
    "local-qwen:latest": "ollama",
}

# 意图标签到模型的映射（本地模型已从实时对话链路解耦，仅 local-only 保留）
_INTENT_MODEL_MAP: dict[str, str] = {
    "deep-thinking": "deepseek-v4-pro",
    "code-generation": "deepseek-v4-flash",
    "quick-response": "deepseek-v4-flash",
    "local-only": "local-qwen:latest",
}

# 意图标签到 provider 的映射
_INTENT_PROVIDER_MAP: dict[str, str] = {
    "deep-thinking": "deepseek",
    "code-generation": "deepseek",
    "quick-response": "deepseek",
    "local-only": "ollama",
}

# 任务类型（task_id）到意图标签的映射
_TASK_TO_INTENT: dict[str, str] = {
    "deep-thinking": "deep-thinking",
    "code-generation": "code-generation",
    "quick-response": "quick-response",
    "local-only": "local-only",
    "fallback": "",
}

# autoRunning 标识常量
_AUTORUNNING_MODEL = "autoRunning"


def _estimate_tokens(text: str) -> int:
    """估算文本的 token 数"""
    if _TIKTOKEN_AVAILABLE and _ENCODING is not None:
        try:
            return len(_ENCODING.encode(text))
        except Exception:
            pass
    return max(1, len(text) // 3)


def _is_code_request(text: str) -> bool:
    """检测是否为代码请求"""
    return bool(_CODE_REGEX.search(text))


@dataclass
class RoutingDecision:
    """路由决策结果"""
    provider_name: str
    model: str
    fallback_provider_name: str
    fallback_model: str
    decision_source: str  # "intent" | "task" | "pattern" | "rule" | "tool" | "direct"
    estimated_tokens: int = 0
    is_code: bool = False
    pattern_hint_used: bool = False
    confidence: float = 0.0
    start_time: float = 0.0  # 决策开始时间戳，用于计算延迟


class RouterProvider(BaseProvider):
    """三层智能路由 Provider

    支持两种模式：
    1. autoRunning 模式：model="" 或 model="autoRunning" → 走完整三层路由决策
    2. 直连模式：model=真实模型名 → 直连对应 provider
    """

    def __init__(self, name: str, providers: dict[str, BaseProvider], config=None):
        from .base import ProviderConfig
        super().__init__(name, config or ProviderConfig(
            enabled=True, api_key_env=None, base_url="", models=[],
        ))
        self.providers = providers
        # 最后一次路由决策（用于流式响应后获取元数据）
        self.last_decision: Optional[RoutingDecision] = None

    def decide_route(
        self,
        user_text: str = "",
        intent_label: str = "",
        task_id: str = "",
        pattern_hints: Optional[list[dict]] = None,
        has_tools: bool = False,
    ) -> RoutingDecision:
        """四层路由决策

        优先级：intent → task → pattern → rule
        - has_tools: 仅在纯规则兜底时作为倾向因子（Ollama 已支持 tool calling，
          不再强制路由到云端）
        """
        estimated_tokens = _estimate_tokens(user_text)
        is_code = _is_code_request(user_text)

        # 第一层：意图感知
        if intent_label in _INTENT_MODEL_MAP:
            model = _INTENT_MODEL_MAP[intent_label]
            provider_name = _INTENT_PROVIDER_MAP[intent_label]
            logger.info(
                "路由决策(intent): %s → %s/%s",
                intent_label, provider_name, model,
            )
            return RoutingDecision(
                provider_name=provider_name, model=model,
                fallback_provider_name=CLOUD_PROVIDER if provider_name == LOCAL_PROVIDER else LOCAL_PROVIDER,
                fallback_model=CLOUD_MODEL if model == LOCAL_MODEL else LOCAL_MODEL,
                decision_source="intent",
                estimated_tokens=estimated_tokens, is_code=is_code,
            )

        # 第二层：task_id 映射
        intent_from_task = _TASK_TO_INTENT.get(task_id, "")
        if intent_from_task:
            model = _INTENT_MODEL_MAP[intent_from_task]
            provider_name = _INTENT_PROVIDER_MAP[intent_from_task]
            logger.info(
                "路由决策(task): %s → %s/%s",
                task_id, provider_name, model,
            )
            return RoutingDecision(
                provider_name=provider_name, model=model,
                fallback_provider_name=CLOUD_PROVIDER if provider_name == LOCAL_PROVIDER else LOCAL_PROVIDER,
                fallback_model=CLOUD_MODEL if model == LOCAL_MODEL else LOCAL_MODEL,
                decision_source="task",
                estimated_tokens=estimated_tokens, is_code=is_code,
            )

        # 第三层：模式匹配（选 confidence 最高的 hint）
        if pattern_hints:
            best_hint = None
            best_confidence = 0.0
            for hint in pattern_hints:
                recommended = hint.get("recommended_model", "")
                conf = hint.get("confidence", 0.0) or 0.0
                if recommended in (LOCAL_MODEL, CLOUD_MODEL, "deepseek-v4-pro") and conf >= best_confidence:
                    best_hint = hint
                    best_confidence = conf
            if best_hint:
                recommended = best_hint["recommended_model"]
                provider_name = CLOUD_PROVIDER if "deepseek" in recommended else LOCAL_PROVIDER
                fallback_name = LOCAL_PROVIDER if provider_name == CLOUD_PROVIDER else CLOUD_PROVIDER
                pattern_intent = best_hint.get("intent", "")
                # pattern 命中且 intent_label 为空时，用 pattern 的 intent 作为 fallback
                resolved_intent = intent_label or pattern_intent
                logger.info(
                    "路由决策(pattern): %s → %s/%s (confidence=%.3f)",
                    pattern_intent, provider_name, recommended, best_confidence,
                )
                return RoutingDecision(
                    provider_name=provider_name, model=recommended,
                    fallback_provider_name=fallback_name,
                    fallback_model=LOCAL_MODEL if provider_name == CLOUD_PROVIDER else CLOUD_MODEL,
                    decision_source="pattern",
                    estimated_tokens=estimated_tokens, is_code=is_code,
                    pattern_hint_used=True,
                    confidence=best_confidence,
                )

        # 第四层：规则兜底 — 本地模型已从实时对话链路解耦，始终走云端
        decision = RoutingDecision(
            provider_name=CLOUD_PROVIDER, model=CLOUD_MODEL,
            fallback_provider_name=LOCAL_PROVIDER, fallback_model=LOCAL_MODEL,
            decision_source="rule",
            estimated_tokens=estimated_tokens, is_code=is_code,
        )
        logger.info(
            "路由决策(rule): tokens=%d code=%s → %s/%s",
            estimated_tokens, is_code, decision.provider_name, decision.model,
        )
        return decision

    def _is_auto_running(self, model: str) -> bool:
        """判断是否 autoRunning 模式（需要走三层路由）"""
        return model in ("", _AUTORUNNING_MODEL)

    async def _route_direct(
        self,
        messages: list[dict],
        model: str,
        temperature: float,
        max_tokens: int,
        timeout: int,
        tools: Optional[list],
        tool_choice: Optional[str | dict],
        **kwargs,
    ) -> LLMResponse:
        """直连模式：根据真实模型名直接路由到对应 provider"""
        provider_name = _MODEL_TO_PROVIDER.get(model)
        if not provider_name:
            return LLMResponse(
                content="",
                model=model,
                provider=self.name,
                input_tokens=0, output_tokens=0, cost=0.0, latency_ms=0.0,
                error=f"未知模型: {model}，未配置对应 provider",
                decision_source="direct",
            )

        provider = self.providers.get(provider_name)
        if not provider:
            return LLMResponse(
                content="",
                model=model,
                provider=self.name,
                input_tokens=0, output_tokens=0, cost=0.0, latency_ms=0.0,
                error=f"Provider {provider_name} 未初始化",
                decision_source="direct",
            )

        decision = RoutingDecision(
            provider_name=provider_name, model=model,
            fallback_provider_name=LOCAL_PROVIDER if provider_name == CLOUD_PROVIDER else CLOUD_PROVIDER,
            fallback_model=LOCAL_MODEL if model == CLOUD_MODEL else CLOUD_MODEL,
            decision_source="direct",
            start_time=time.time(),
        )
        self.last_decision = decision

        call_kwargs = dict(model=model, temperature=temperature, max_tokens=max_tokens, timeout=timeout)
        if tools is not None:
            call_kwargs["tools"] = tools
        if tool_choice is not None:
            call_kwargs["tool_choice"] = tool_choice
        for k in ("stop", "top_p", "frequency_penalty", "presence_penalty",
                  "response_format", "seed", "logprobs", "top_logprobs",
                  "parallel_tool_calls"):
            if k in kwargs:
                call_kwargs[k] = kwargs[k]
        return await provider.chat(messages, **call_kwargs)

    async def _route_with_decision(
        self,
        messages: list[dict],
        decision: RoutingDecision,
        temperature: float,
        max_tokens: int,
        timeout: int,
        tools: Optional[list],
        tool_choice: Optional[str | dict],
        **kwargs,
    ) -> LLMResponse:
        """按路由决策执行调用，含 fallback"""
        self.last_decision = decision

        primary = self.providers.get(decision.provider_name)
        if primary:
            try:
                available = await primary.is_available(decision.model)
            except Exception:
                available = False
            if available:
                call_kwargs = dict(model=decision.model, temperature=temperature, max_tokens=max_tokens, timeout=timeout)
                if tools is not None:
                    call_kwargs["tools"] = tools
                if tool_choice is not None:
                    call_kwargs["tool_choice"] = tool_choice
                for k in ("stop", "top_p", "frequency_penalty", "presence_penalty",
                          "response_format", "seed", "logprobs", "top_logprobs",
                          "parallel_tool_calls"):
                    if k in kwargs:
                        call_kwargs[k] = kwargs[k]
                resp = await primary.chat(messages, **call_kwargs)
                resp.decision_source = decision.decision_source
                if not resp.error:
                    return resp
                logger.warning(
                    "Primary %s/%s 返回错误: %s，尝试 fallback",
                    decision.provider_name, decision.model, resp.error,
                )

        logger.warning(
            "Primary %s/%s 不可用，fallback 到 %s/%s",
            decision.provider_name, decision.model,
            decision.fallback_provider_name, decision.fallback_model,
        )
        fallback = self.providers.get(decision.fallback_provider_name)
        if fallback:
            call_kwargs = dict(model=decision.fallback_model, temperature=temperature, max_tokens=max_tokens, timeout=timeout)
            if tools is not None:
                call_kwargs["tools"] = tools
            if tool_choice is not None:
                call_kwargs["tool_choice"] = tool_choice
            for k in ("stop", "top_p", "frequency_penalty", "presence_penalty",
                      "response_format", "seed", "logprobs", "top_logprobs",
                      "parallel_tool_calls"):
                if k in kwargs:
                    call_kwargs[k] = kwargs[k]
            resp = await fallback.chat(messages, **call_kwargs)
            resp.decision_source = decision.decision_source
            return resp

        return LLMResponse(
            content="",
            model=f"{decision.model}|{decision.fallback_model}",
            provider=self.name,
            input_tokens=decision.estimated_tokens,
            output_tokens=0, cost=0.0, latency_ms=0.0,
            error=f"所有 provider 不可用: {decision.provider_name}, {decision.fallback_provider_name}",
            decision_source=decision.decision_source,
        )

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
        # 直连模式：非 autoRunning 的真实模型名
        if not self._is_auto_running(model):
            logger.info("直连模式: model=%s → 直接路由到对应 provider", model)
            return await self._route_direct(
                messages, model, temperature, max_tokens, timeout, tools, tool_choice, **kwargs,
            )

        # autoRunning 模式：走完整三层路由决策
        user_text = self._extract_user_text(messages)
        routing_context = routing_context or {}
        decision = self.decide_route(
            user_text=user_text,
            intent_label=routing_context.get("intent_label", ""),
            task_id=routing_context.get("task_id", ""),
            pattern_hints=routing_context.get("pattern_hints"),
            has_tools=tools is not None,
        )
        return await self._route_with_decision(
            messages, decision, temperature, max_tokens, timeout, tools, tool_choice, **kwargs,
        )

    async def _stream_with_decision(
        self,
        messages: list[dict],
        decision: RoutingDecision,
        temperature: float,
        max_tokens: int,
        timeout: int,
        tools: Optional[list],
        tool_choice: Optional[str | dict],
        **kwargs,
    ) -> AsyncGenerator[StreamChunk, None]:
        """按路由决策执行流式调用，含 fallback"""
        self.last_decision = decision

        primary = self.providers.get(decision.provider_name)
        if primary:
            try:
                available = await primary.is_available(decision.model)
            except Exception:
                available = False
            if available:
                call_kwargs = dict(model=decision.model, temperature=temperature, max_tokens=max_tokens, timeout=timeout)
                if tools is not None:
                    call_kwargs["tools"] = tools
                if tool_choice is not None:
                    call_kwargs["tool_choice"] = tool_choice
                for k in ("stop", "top_p", "frequency_penalty", "presence_penalty",
                          "response_format", "seed", "logprobs", "top_logprobs",
                          "parallel_tool_calls"):
                    if k in kwargs:
                        call_kwargs[k] = kwargs[k]
                async for chunk in primary.chat_stream(messages, **call_kwargs):
                    yield chunk
                return

        fallback = self.providers.get(decision.fallback_provider_name)
        if fallback:
            call_kwargs = dict(model=decision.fallback_model, temperature=temperature, max_tokens=max_tokens, timeout=timeout)
            if tools is not None:
                call_kwargs["tools"] = tools
            if tool_choice is not None:
                call_kwargs["tool_choice"] = tool_choice
            for k in ("stop", "top_p", "frequency_penalty", "presence_penalty",
                      "response_format", "seed", "logprobs", "top_logprobs",
                      "parallel_tool_calls"):
                if k in kwargs:
                    call_kwargs[k] = kwargs[k]
            async for chunk in fallback.chat_stream(messages, **call_kwargs):
                yield chunk
            return

        yield StreamChunk(content="", finish_reason="error: 所有 provider 不可用")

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
        # 直连模式：非 autoRunning 的真实模型名
        if not self._is_auto_running(model):
            logger.info("流式直连模式: model=%s → 直接路由到对应 provider", model)
            provider_name = _MODEL_TO_PROVIDER.get(model)
            if provider_name:
                decision = RoutingDecision(
                    provider_name=provider_name, model=model,
                    fallback_provider_name=LOCAL_PROVIDER if provider_name == CLOUD_PROVIDER else CLOUD_PROVIDER,
                    fallback_model=LOCAL_MODEL if model == CLOUD_MODEL else CLOUD_MODEL,
                    decision_source="direct",
                    start_time=time.time(),
                )
                async for chunk in self._stream_with_decision(
                    messages, decision, temperature, max_tokens, timeout, tools, tool_choice, **kwargs,
                ):
                    yield chunk
                return
            yield StreamChunk(content="", finish_reason=f"error: 未知模型 {model}")
            return

        # autoRunning 模式：走完整三层路由决策
        user_text = self._extract_user_text(messages)
        routing_context = routing_context or {}
        decision = self.decide_route(
            user_text=user_text,
            intent_label=routing_context.get("intent_label", ""),
            task_id=routing_context.get("task_id", ""),
            pattern_hints=routing_context.get("pattern_hints"),
            has_tools=tools is not None,
        )
        async for chunk in self._stream_with_decision(
            messages, decision, temperature, max_tokens, timeout, tools, tool_choice, **kwargs,
        ):
            yield chunk

    async def is_available(self, model: str = None) -> bool:
        for p in self.providers.values():
            try:
                if await p.is_available():
                    return True
            except Exception:
                continue
        return False

    @staticmethod
    def _extract_user_text(messages: list[dict]) -> str:
        texts = []
        for msg in messages:
            if msg.get("role") == "user":
                content = msg.get("content", "")
                texts.append(str(content))
        return "\n".join(texts)
