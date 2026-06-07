import asyncio

import pytest

from backend.scribe.router import SkillRouter


class TestSkillRouter:
    @pytest.mark.asyncio
    async def test_dispatch_record_call(self, scribe_db):
        router = SkillRouter()
        result = await router.dispatch("record_call", {
            "intent": "code-gen",
            "user_input": "写一个函数",
            "response_content": "def foo(): pass",
            "provider": "deepseek",
            "model": "deepseek-chat",
        })
        assert "id" in result
        assert isinstance(result["id"], int)
        assert result["id"] > 0

    @pytest.mark.asyncio
    async def test_dispatch_delete_case(self, scribe_db):
        router = SkillRouter()
        create = await router.dispatch("record_call", {
            "intent": "test", "user_input": "hi", "response_content": "hello",
        })
        result = await router.dispatch("delete_case", {"id": create["id"]})
        assert result["deleted"] is True

    @pytest.mark.asyncio
    async def test_dispatch_search_cases(self, scribe_db):
        router = SkillRouter()
        await router.dispatch("record_call", {
            "intent": "code-gen", "user_input": "quick sort algorithm", "response_content": "def qs(): pass",
            "tags": ["python"],
        })
        result = await router.dispatch("search_cases", {"q": "quick sort"})
        assert len(result["results"]) > 0

    @pytest.mark.asyncio
    async def test_dispatch_mine_patterns(self, scribe_db):
        router = SkillRouter()
        result = await router.dispatch("mine_patterns")
        assert "patterns" in result
        assert isinstance(result["patterns"], list)

    @pytest.mark.asyncio
    async def test_dispatch_generate_review(self, scribe_db):
        router = SkillRouter()
        result = await router.dispatch("generate_review", {"date": "2099-01-01"})
        assert "report" in result
        assert result["report"].total_calls == 0

    @pytest.mark.asyncio
    async def test_dispatch_log_decision(self, scribe_db):
        router = SkillRouter()
        result = await router.dispatch("log_decision", {
            "sprint": "S1", "decision": "test", "assumption": "test assumption",
        })
        assert "id" in result
        assert isinstance(result["id"], int)

    @pytest.mark.asyncio
    async def test_dispatch_get_accuracy(self, scribe_db):
        router = SkillRouter()
        result = await router.dispatch("get_accuracy", {"sprint": "S1"})
        assert result["sprint"] == "S1"
        assert result["total_decisions"] == 0

    @pytest.mark.asyncio
    async def test_dispatch_health(self, scribe_db):
        router = SkillRouter()
        result = await router.dispatch("health")
        if hasattr(result, "__await__"):
            result = await result
        assert "collector" in result
        assert "retriever" in result
        assert "miner" in result
        assert "reporter" in result
        assert "error_guard" in result
        for name, status in result.items():
            assert status is True, f"{name} health check failed"

    @pytest.mark.asyncio
    async def test_dispatch_unknown_action_raises_error(self, scribe_db):
        router = SkillRouter()
        with pytest.raises(ValueError, match="Unknown action"):
            await router.dispatch("non_existent_action")
