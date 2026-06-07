"""IntentEnhancer 单元测试"""

import pytest
from backend.enhancer import IntentEnhancer, EnhancementResult


class TestEnhancementResult:
    def test_default_values(self):
        r = EnhancementResult()
        assert r.enhanced_message == ""
        assert r.original_message == ""
        assert r.intent_label == ""
        assert r.confidence == 0.0
        assert r.is_enhanced is False
        assert r.routing_hint == ""
        assert r.source_used == []
        assert r.latency_ms == 0

    def test_with_original_message(self):
        r = EnhancementResult(original_message="hello", enhanced_message="hello [ref]")
        assert r.original_message == "hello"
        assert r.is_enhanced is False

    def test_is_enhanced_flag(self):
        r = EnhancementResult(is_enhanced=True, source_used=["knowledge"])
        assert r.is_enhanced is True
        assert "knowledge" in r.source_used


class TestIntentEnhancerDisabled:
    @pytest.mark.asyncio
    async def test_disabled_returns_no_enhancement(self):
        enhancer = IntentEnhancer(enabled=False)
        result = await enhancer.enhance("test message")
        assert result.is_enhanced is False
        assert result.original_message == "test message"

    @pytest.mark.asyncio
    async def test_disabled_with_project(self):
        enhancer = IntentEnhancer(enabled=False)
        result = await enhancer.enhance("test", project="llm")
        assert result.is_enhanced is False
        assert result.original_message == "test"


class TestIntentEnhancerSkillNotAvailable:
    @pytest.mark.asyncio
    async def test_skill_unavailable_still_returns_result(self):
        enhancer = IntentEnhancer(
            skill_base_url="http://localhost:1",
            enabled=True,
        )
        result = await enhancer.enhance("test message")
        assert result.is_enhanced is False
        assert result.original_message == "test message"
        assert result.latency_ms >= 0

    @pytest.mark.asyncio
    async def test_skill_and_gateway_both_unavailable(self):
        enhancer = IntentEnhancer(
            skill_base_url="http://localhost:1",
            decision_gateway_url="http://localhost:2",
            enabled=True,
        )
        result = await enhancer.enhance("complex task")
        assert result.is_enhanced is False
        assert result.source_used == []


class TestFormatKnowledgeContext:
    def test_empty_hits(self):
        enhancer = IntentEnhancer(enabled=False)
        result = enhancer._format_knowledge_context({"hits": []})
        assert result == ""

    def test_no_hits_key(self):
        enhancer = IntentEnhancer(enabled=False)
        result = enhancer._format_knowledge_context({})
        assert result == ""

    def test_single_hit(self):
        enhancer = IntentEnhancer(enabled=False)
        result = enhancer._format_knowledge_context({
            "hits": [{"topic": "路由配置", "summary": "如何配置模型路由"}],
        })
        assert "[路由配置]" in result
        assert "如何配置模型路由" in result

    def test_multiple_hits_truncated_to_three(self):
        enhancer = IntentEnhancer(enabled=False)
        hits = [{"topic": f"Topic{i}", "summary": f"Summary{i}"} for i in range(5)]
        result = enhancer._format_knowledge_context({"hits": hits})
        assert result.count("[Topic") == 3

    def test_hit_without_topic(self):
        enhancer = IntentEnhancer(enabled=False)
        result = enhancer._format_knowledge_context({
            "hits": [{"intent": "code-gen", "summary": "代码生成案例"}],
        })
        assert "[code-gen]" in result

    def test_hit_without_summary(self):
        enhancer = IntentEnhancer(enabled=False)
        result = enhancer._format_knowledge_context({
            "hits": [{"topic": "test"}],
        })
        assert "[test]" in result
        assert "None" not in result

    def test_summary_truncated_to_300_chars(self):
        enhancer = IntentEnhancer(enabled=False)
        long_summary = "x" * 500
        result = enhancer._format_knowledge_context({
            "hits": [{"topic": "long", "summary": long_summary}],
        })
        assert len(result) < 400


class TestInferIntent:
    def test_empty_hits_returns_empty(self):
        enhancer = IntentEnhancer(enabled=False)
        assert enhancer._infer_intent([]) == ""

    def test_single_tag(self):
        enhancer = IntentEnhancer(enabled=False)
        hits = [{"tags": ["code-generation"]}]
        assert enhancer._infer_intent(hits) == "code-generation"

    def test_majority_tag_wins(self):
        enhancer = IntentEnhancer(enabled=False)
        hits = [
            {"tags": ["code-generation"]},
            {"tags": ["code-generation"]},
            {"tags": ["quick-response"]},
        ]
        assert enhancer._infer_intent(hits) == "code-generation"

    def test_hit_without_tags(self):
        enhancer = IntentEnhancer(enabled=False)
        hits = [{"no_tags": True}]
        assert enhancer._infer_intent(hits) == ""

    def test_tags_is_string_ignored(self):
        enhancer = IntentEnhancer(enabled=False)
        hits = [{"tags": "code-generation"}]
        assert enhancer._infer_intent(hits) == ""


class TestBuildEnhancedMessage:
    def test_no_context(self):
        enhancer = IntentEnhancer(enabled=False)
        result = enhancer._build_enhanced_message("hello", "", "")
        assert result == "hello"

    def test_with_knowledge(self):
        enhancer = IntentEnhancer(enabled=False)
        result = enhancer._build_enhanced_message("hello", "ref1\nref2", "")
        assert "[参考案例]" in result
        assert "ref1" in result
        assert result.startswith("hello")

    def test_with_decision(self):
        enhancer = IntentEnhancer(enabled=False)
        result = enhancer._build_enhanced_message("hello", "", '{"hint": "use local"}')
        assert "[决策参考]" in result

    def test_with_both(self):
        enhancer = IntentEnhancer(enabled=False)
        result = enhancer._build_enhanced_message("hello", "knowledge", "decision")
        assert "[参考案例]" in result
        assert "[决策参考]" in result


class TestRoutingHintToTaskId:
    def test_known_hints(self):
        enhancer = IntentEnhancer(enabled=False)
        assert enhancer.routing_hint_to_task_id("deep-thinking") == "deep-thinking"
        assert enhancer.routing_hint_to_task_id("code-generation") == "code-generation"
        assert enhancer.routing_hint_to_task_id("quick-response") == "quick-response"
        assert enhancer.routing_hint_to_task_id("local-only") == "local-only"

    def test_unknown_hint(self):
        enhancer = IntentEnhancer(enabled=False)
        assert enhancer.routing_hint_to_task_id("unknown") == ""

    def test_empty_hint(self):
        enhancer = IntentEnhancer(enabled=False)
        assert enhancer.routing_hint_to_task_id("") == ""


class TestEnhanceEndpoint:
    def test_enhance_endpoint_exists(self):
        from fastapi.testclient import TestClient
        from backend.api.server import app
        client = TestClient(app)
        resp = client.post("/api/v1/enhance", json={"message": "test"})
        assert resp.status_code in (200, 422)

    def test_clarify_still_returns_fallback_when_skill_down(self):
        from fastapi.testclient import TestClient
        from backend.api.server import app
        client = TestClient(app)
        resp = client.post("/api/v1/chat/clarify", json={"message": "hello"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["data"]["clarification_needed"] is False
        assert data["data"]["intent"] == "fallback"
