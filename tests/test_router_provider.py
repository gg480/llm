"""RouterProvider 单元测试

覆盖启发式代码检测、简单文本走本地、代码请求走云端、
fallback 机制、is_available 判断。
"""
import pytest

from backend.providers.base import BaseProvider, LLMResponse, ProviderConfig, ModelInfo, StreamChunk
from backend.providers.router_provider import (
    RouterProvider,
    RoutingDecision,
    _is_code_request,
    _estimate_tokens,
    LOCAL_MODEL,
    CLOUD_MODEL,
    LOCAL_PROVIDER,
    CLOUD_PROVIDER,
)


class MockRouterProvider(BaseProvider):
    """Mock Provider for RouterProvider tests"""

    def __init__(self, name="mock", available=True, response_text="mock response"):
        config = ProviderConfig(
            enabled=True, api_key_env=None, base_url="http://mock", models=[],
        )
        super().__init__(name, config)
        self._available = available
        self.response_text = response_text
        self.chat_calls = []
        self.stream_calls = []

    async def chat(self, messages, model, temperature=0.7, max_tokens=4096, timeout=60):
        self.chat_calls.append({"model": model, "temperature": temperature})
        return LLMResponse(
            content=f"{self.response_text} from {model}",
            model=model,
            provider=self.name,
            input_tokens=10,
            output_tokens=5,
            cost=0.0,
            latency_ms=10,
        )

    async def chat_stream(self, messages, model, temperature=0.7, max_tokens=4096, timeout=60):
        self.stream_calls.append({"model": model, "temperature": temperature})
        yield StreamChunk(content=f"chunk from {model}")

    async def is_available(self, model: str = None):
        return self._available


class TestIsCodeRequest:
    def test_import_statement(self):
        assert _is_code_request("import os\nimport sys") is True

    def test_from_import(self):
        assert _is_code_request("from datetime import datetime") is True

    def test_def_function(self):
        assert _is_code_request("def hello():\n    pass") is True

    def test_class_definition(self):
        assert _is_code_request("class MyClass:") is True

    def test_html_tag(self):
        assert _is_code_request("<div>hello</div>") is True

    def test_javascript_const(self):
        assert _is_code_request("const x = 42") is True
        assert _is_code_request("let y = 'hello'") is True
        assert _is_code_request("var z = true") is True

    def test_sql_select(self):
        assert _is_code_request("SELECT * FROM users") is True

    def test_sql_create(self):
        assert _is_code_request("CREATE TABLE users (id INT)") is True

    def test_java_public(self):
        assert _is_code_request("public class UserService") is True

    def test_java_private(self):
        assert _is_code_request("private String name") is True

    def test_cpp_include(self):
        assert _is_code_request("#include <iostream>") is True

    def test_go_package(self):
        assert _is_code_request("package main") is True

    def test_go_func(self):
        assert _is_code_request("func main() {") is True

    def test_rust_fn(self):
        assert _is_code_request("fn hello() -> String") is True

    def test_plain_text_not_code(self):
        assert _is_code_request("你好，今天天气怎么样？") is False
        assert _is_code_request("What is the capital of France?") is False

    def test_mixed_text_code_at_start(self):
        assert _is_code_request("def hello():\n今天天气怎么样") is True  # 开头是代码
        assert _is_code_request("今天天气怎么样\ndef hello():") is True  # 第二行有代码

    def test_multiline_with_code_pattern(self):
        text = """
我写了一个函数：
def calculate(x, y):
    return x + y
"""
        assert _is_code_request(text) is True

    def test_namespace(self):
        assert _is_code_request("namespace MyApp.Services") is True

    def test_using_statement(self):
        assert _is_code_request("using System.Collections.Generic;") is True

    def test_module_statement(self):
        assert _is_code_request("module MyModule") is True

    def test_function_keyword(self):
        assert _is_code_request("function hello() {") is True

    def test_interface(self):
        assert _is_code_request("public interface UserRepository") is True

    def test_enum(self):
        assert _is_code_request("public enum Color {") is True


class TestEstimateTokens:
    def test_simple_text(self):
        tokens = _estimate_tokens("hello world")
        assert tokens >= 1

    def test_chinese_text(self):
        tokens = _estimate_tokens("你好世界")
        assert tokens >= 1

    def test_long_text(self):
        text = "hello " * 1000
        tokens = _estimate_tokens(text)
        assert tokens > 100

    def test_empty_text(self):
        """空文本返回 0（tiktoken 对空字符串编码返回 []）"""
        tokens = _estimate_tokens("")
        assert tokens >= 0

    def test_short_text_under_threshold(self):
        text = "hello world"
        tokens = _estimate_tokens(text)
        assert tokens < 500  # 短文本不超过阈值


class TestRouterProvider:
    @pytest.mark.asyncio
    async def test_simple_text_routes_to_cloud(self):
        """简单文本现在走云端（本地模型已从实时链路解耦）"""
        mock_local = MockRouterProvider(LOCAL_PROVIDER, available=True)
        mock_cloud = MockRouterProvider(CLOUD_PROVIDER, available=True)
        router = RouterProvider("router", {"ollama": mock_local, "deepseek": mock_cloud})

        messages = [{"role": "user", "content": "今天天气怎么样？"}]
        result = await router.chat(messages)
        assert CLOUD_MODEL in result.model or result.model == CLOUD_MODEL
        assert not mock_local.chat_calls  # 本地不再处理实时对话
        assert mock_cloud.chat_calls

    @pytest.mark.asyncio
    async def test_code_request_routes_to_cloud(self):
        """代码请求走云端"""
        mock_local = MockRouterProvider(LOCAL_PROVIDER, available=True)
        mock_cloud = MockRouterProvider(CLOUD_PROVIDER, available=True)
        router = RouterProvider("router", {"ollama": mock_local, "deepseek": mock_cloud})

        messages = [{"role": "user", "content": "def hello():\n    print('hello')"}]
        result = await router.chat(messages)
        assert CLOUD_MODEL in result.model or result.model == CLOUD_MODEL
        assert not mock_local.chat_calls  # 没调 local
        assert mock_cloud.chat_calls  # 调了 cloud

    @pytest.mark.asyncio
    async def test_fallback_when_primary_unavailable(self):
        """primary 不可用时 fallback 到另一 provider"""
        mock_local = MockRouterProvider(LOCAL_PROVIDER, available=False)
        mock_cloud = MockRouterProvider(CLOUD_PROVIDER, available=True)
        router = RouterProvider("router", {"ollama": mock_local, "deepseek": mock_cloud})

        messages = [{"role": "user", "content": "今天天气怎么样？"}]
        result = await router.chat(messages)
        # 本地不可用，应 fallback 到云端
        assert CLOUD_MODEL in result.model or result.model == CLOUD_MODEL
        assert mock_cloud.chat_calls

    @pytest.mark.asyncio
    async def test_both_unavailable_fallback_still_responds(self):
        """两个 provider is_available=False 时，fallback 仍尝试调用"""
        mock_local = MockRouterProvider(LOCAL_PROVIDER, available=False)
        mock_cloud = MockRouterProvider(CLOUD_PROVIDER, available=False)
        router = RouterProvider("router", {"ollama": mock_local, "deepseek": mock_cloud})

        messages = [{"role": "user", "content": "hello"}]
        result = await router.chat(messages)
        # 当前 fallback 逻辑不检查可用性，所以仍然返回 fallback 响应
        # （这是已知行为，后续可优化）
        assert result.content is not None

    @pytest.mark.asyncio
    async def test_both_unavailable_raises_exception(self):
        """两个 provider 都在 dict 中不存在时返回错误"""
        router = RouterProvider("router", {})

        messages = [{"role": "user", "content": "hello"}]
        result = await router.chat(messages)
        assert result.error is not None

    @pytest.mark.asyncio
    async def test_is_available_any_available(self):
        """任意一个 provider 可用返回 True"""
        mock_local = MockRouterProvider(LOCAL_PROVIDER, available=True)
        mock_cloud = MockRouterProvider(CLOUD_PROVIDER, available=False)
        router = RouterProvider("router", {"ollama": mock_local, "deepseek": mock_cloud})
        assert await router.is_available() is True

    @pytest.mark.asyncio
    async def test_is_available_none_available(self):
        """所有 provider 不可用返回 False"""
        mock_local = MockRouterProvider(LOCAL_PROVIDER, available=False)
        mock_cloud = MockRouterProvider(CLOUD_PROVIDER, available=False)
        router = RouterProvider("router", {"ollama": mock_local, "deepseek": mock_cloud})
        assert await router.is_available() is False

    @pytest.mark.asyncio
    async def test_code_request_fallback_cloud_unavailable(self):
        """代码请求，云端不可用，fallback 到本地"""
        mock_local = MockRouterProvider(LOCAL_PROVIDER, available=True)
        mock_cloud = MockRouterProvider(CLOUD_PROVIDER, available=False)
        router = RouterProvider("router", {"ollama": mock_local, "deepseek": mock_cloud})

        messages = [{"role": "user", "content": "def hello(): pass"}]
        result = await router.chat(messages)
        # 云端不可用，应 fallback 到本地
        assert LOCAL_MODEL in result.model or result.model == LOCAL_MODEL
        assert mock_local.chat_calls

    @pytest.mark.asyncio
    async def test_extract_user_text(self):
        """_extract_user_text 正确提取用户输入"""
        mock_local = MockRouterProvider(LOCAL_PROVIDER, available=True)
        mock_cloud = MockRouterProvider(CLOUD_PROVIDER, available=True)
        router = RouterProvider("router", {"ollama": mock_local, "deepseek": mock_cloud})

        messages = [
            {"role": "system", "content": "你是一个助手"},
            {"role": "user", "content": "你好啊"},
        ]
        text = RouterProvider._extract_user_text(messages)
        assert text == "你好啊"

    @pytest.mark.asyncio
    async def test_extract_concatenates_multiple_user_messages(self):
        """多个 user message 拼接提取"""
        mock_local = MockRouterProvider(LOCAL_PROVIDER, available=True)
        mock_cloud = MockRouterProvider(CLOUD_PROVIDER, available=True)
        router = RouterProvider("router", {"ollama": mock_local, "deepseek": mock_cloud})

        messages = [
            {"role": "user", "content": "第一轮"},
            {"role": "assistant", "content": "回答1"},
            {"role": "user", "content": "第二轮"},
        ]
        text = RouterProvider._extract_user_text(messages)
        assert "第一轮" in text
        assert "第二轮" in text

    @pytest.mark.asyncio
    async def test_chat_stream_simple_text(self):
        """流式请求走本地"""
        mock_local = MockRouterProvider(LOCAL_PROVIDER, available=True)
        mock_cloud = MockRouterProvider(CLOUD_PROVIDER, available=True)
        router = RouterProvider("router", {"ollama": mock_local, "deepseek": mock_cloud})

        messages = [{"role": "user", "content": "今天天气怎么样？"}]
        chunks = []
        async for chunk in router.chat_stream(messages):
            chunks.append(chunk)
        assert len(chunks) == 1
        assert "chunk from" in chunks[0].content

    @pytest.mark.asyncio
    async def test_chat_stream_fallback(self):
        """流式请求 fallback"""
        mock_local = MockRouterProvider(LOCAL_PROVIDER, available=False)
        mock_cloud = MockRouterProvider(CLOUD_PROVIDER, available=True)
        router = RouterProvider("router", {"ollama": mock_local, "deepseek": mock_cloud})

        messages = [{"role": "user", "content": "简单文本"}]
        chunks = []
        async for chunk in router.chat_stream(messages):
            chunks.append(chunk)
        assert len(chunks) == 1

    @pytest.mark.asyncio
    async def test_chat_stream_both_unavailable(self):
        """流式请求两个都不可用（fallback 仍尝试调用）"""
        mock_local = MockRouterProvider(LOCAL_PROVIDER, available=False)
        mock_cloud = MockRouterProvider(CLOUD_PROVIDER, available=False)
        router = RouterProvider("router", {"ollama": mock_local, "deepseek": mock_cloud})

        messages = [{"role": "user", "content": "hello"}]
        chunks = []
        async for chunk in router.chat_stream(messages):
            chunks.append(chunk)
        assert len(chunks) == 1  # fallback 仍尝试调用

    @pytest.mark.asyncio
    async def test_constructor_sets_name_and_config(self):
        mock_local = MockRouterProvider(LOCAL_PROVIDER, available=True)
        router = RouterProvider("my-router", {"ollama": mock_local})
        assert router.name == "my-router"
        assert router.config is not None


class TestRoutingDecision:
    def test_required_fields(self):
        d = RoutingDecision(
            provider_name="ollama", model="qwen2.5:7b",
            fallback_provider_name="deepseek", fallback_model="deepseek-v4-flash",
            decision_source="rule",
        )
        assert d.provider_name == "ollama"
        assert d.model == "qwen2.5:7b"
        assert d.decision_source == "rule"
        assert d.pattern_hint_used is False
        assert d.estimated_tokens == 0

    def test_full_fields(self):
        d = RoutingDecision(
            provider_name="deepseek", model="deepseek-v4-pro",
            fallback_provider_name="ollama", fallback_model="qwen2.5:7b",
            decision_source="intent",
            estimated_tokens=100, is_code=False,
            pattern_hint_used=False,
        )
        assert d.decision_source == "intent"
        assert d.estimated_tokens == 100

    def test_pattern_hint_flag(self):
        d = RoutingDecision(
            provider_name="ollama", model="qwen2.5:7b",
            fallback_provider_name="deepseek", fallback_model="deepseek-v4-flash",
            decision_source="pattern",
            pattern_hint_used=True,
        )
        assert d.decision_source == "pattern"
        assert d.pattern_hint_used is True


class TestDecideRoute:
    def test_intent_label_deep_thinking(self):
        router = RouterProvider("router", {})
        d = router.decide_route(intent_label="deep-thinking")
        assert d.provider_name == "deepseek"
        assert d.model == "deepseek-v4-pro"
        assert d.decision_source == "intent"

    def test_intent_label_quick_response(self):
        router = RouterProvider("router", {})
        d = router.decide_route(intent_label="quick-response")
        assert d.provider_name == "deepseek"
        assert d.model == "deepseek-v4-flash"
        assert d.decision_source == "intent"

    def test_intent_label_priority_over_task_id(self):
        router = RouterProvider("router", {})
        d = router.decide_route(
            intent_label="quick-response", task_id="deep-thinking",
        )
        assert d.decision_source == "intent"
        assert d.model == "deepseek-v4-flash"

    def test_task_id_maps_correctly(self):
        router = RouterProvider("router", {})
        d = router.decide_route(task_id="code-generation")
        assert d.decision_source == "task"
        assert d.model == "deepseek-v4-flash"

    def test_fallback_task_id_uses_rule(self):
        router = RouterProvider("router", {})
        d = router.decide_route(task_id="fallback")
        assert d.decision_source == "rule"

    def test_pattern_hints_used(self):
        router = RouterProvider("router", {})
        d = router.decide_route(
            pattern_hints=[{"intent": "code-gen", "recommended_model": "deepseek-v4-flash"}],
        )
        assert d.decision_source == "pattern"
        assert d.pattern_hint_used is True
        assert d.model == "deepseek-v4-flash"

    def test_pattern_hints_ignore_unknown_model(self):
        router = RouterProvider("router", {})
        d = router.decide_route(
            pattern_hints=[{"intent": "unknown", "recommended_model": "gpt-5"}],
        )
        assert d.decision_source == "rule"

    def test_rule_always_routes_to_cloud(self):
        """规则层始终走云端（本地模型已从实时链路解耦）"""
        router = RouterProvider("router", {})
        d = router.decide_route(user_text="hello")
        assert d.decision_source == "rule"
        assert d.provider_name == "deepseek"

    def test_rule_code_request_uses_cloud(self):
        router = RouterProvider("router", {})
        d = router.decide_route(user_text="import os\nprint('hello')")
        assert d.decision_source == "rule"
        assert d.provider_name == "deepseek"

    def test_empty_input_still_works(self):
        router = RouterProvider("router", {})
        d = router.decide_route()
        assert d.decision_source == "rule"

    # === Sprint 13: PatternMiner 自动注入路由权重 ===

    def test_decide_route_weighted_pattern_highest_confidence_wins(self):
        """多个 pattern hint 时，选 confidence 最高的"""
        router = RouterProvider("router", {})
        d = router.decide_route(
            pattern_hints=[
                {"intent": "quick", "recommended_model": "qwen2.5:7b", "confidence": 0.3},
                {"intent": "thinking", "recommended_model": "deepseek-v4-pro", "confidence": 0.9},
                {"intent": "code", "recommended_model": "deepseek-v4-flash", "confidence": 0.6},
            ],
        )
        assert d.decision_source == "pattern"
        assert d.model == "deepseek-v4-pro"
        assert d.confidence == 0.9

    def test_decide_route_pattern_fallback_intent(self):
        """pattern 命中且 intent_label 为空时，用 pattern 的 intent 作为 fallback"""
        router = RouterProvider("router", {})
        d = router.decide_route(
            pattern_hints=[
                {"intent": "deep-thinking", "recommended_model": "deepseek-v4-pro", "confidence": 0.85},
            ],
        )
        assert d.decision_source == "pattern"
        assert d.model == "deepseek-v4-pro"
        assert d.confidence == 0.85

    def test_decide_route_pattern_below_intent(self):
        """intent_label 存在时，pattern 不覆盖，仍走 intent 层"""
        router = RouterProvider("router", {})
        d = router.decide_route(
            intent_label="quick-response",
            pattern_hints=[
                {"intent": "deep-thinking", "recommended_model": "deepseek-v4-pro", "confidence": 0.95},
            ],
        )
        assert d.decision_source == "intent"
        assert d.model == "deepseek-v4-flash"

    def test_decide_route_empty_pattern_hints(self):
        """空 pattern_hints 正常降级到 rule 层"""
        router = RouterProvider("router", {})
        d = router.decide_route(pattern_hints=[])
        assert d.decision_source == "rule"

    def test_routing_decision_confidence_field(self):
        """RoutingDecision 新增的 confidence 字段默认为 0.0"""
        d = RoutingDecision(
            provider_name="ollama", model="qwen2.5:7b",
            fallback_provider_name="deepseek", fallback_model="deepseek-v4-flash",
            decision_source="rule",
        )
        assert d.confidence == 0.0
        # 明确设置 confidence
        d2 = RoutingDecision(
            provider_name="deepseek", model="deepseek-v4-pro",
            fallback_provider_name="ollama", fallback_model="qwen2.5:7b",
            decision_source="pattern", confidence=0.85,
        )
        assert d2.confidence == 0.85
        assert d2.decision_source == "pattern"


class TestChatWithRoutingContext:
    @pytest.mark.asyncio
    async def test_routing_context_passed(self):
        mock_local = MockRouterProvider(LOCAL_PROVIDER, available=True)
        mock_cloud = MockRouterProvider(CLOUD_PROVIDER, available=True)
        router = RouterProvider("router", {"ollama": mock_local, "deepseek": mock_cloud})

        messages = [{"role": "user", "content": "hello"}]
        resp = await router.chat(
            messages,
            routing_context={"intent_label": "deep-thinking"},
        )
        assert resp.provider == "deepseek"
        assert resp.model == "deepseek-v4-pro"

    @pytest.mark.asyncio
    async def test_routing_context_pattern_hints(self):
        mock_local = MockRouterProvider(LOCAL_PROVIDER, available=True)
        mock_cloud = MockRouterProvider(CLOUD_PROVIDER, available=True)
        router = RouterProvider("router", {"ollama": mock_local, "deepseek": mock_cloud})

        messages = [{"role": "user", "content": "write code"}]
        resp = await router.chat(
            messages,
            routing_context={
                "pattern_hints": [{"intent": "code-gen", "recommended_model": "deepseek-v4-flash"}],
            },
        )
        assert resp.model == "deepseek-v4-flash"
