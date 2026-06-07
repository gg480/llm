import asyncio

from backend.scribe.collector import CaseCollector
from backend.scribe.miner import PatternMiner
from backend.scribe.interfaces import CaseRecord


class TestPatternMiner:
    def test_mine_insufficient_data(self, scribe_db):
        collector = CaseCollector()
        for i in range(3):
            collector.record(CaseRecord(
                intent="code-generation", user_input=f"inp_{i}", response_content=f"resp_{i}",
                provider="deepseek", model="deepseek-chat",
                quality_score=80,
            ))
        miner = PatternMiner()
        patterns = miner.mine(min_samples=10)
        assert patterns == []

    def test_mine_sufficient_data(self, scribe_db):
        collector = CaseCollector()
        for i in range(10):
            collector.record(CaseRecord(
                intent="code-generation", user_input=f"inp_{i}", response_content=f"resp_{i}",
                provider="deepseek", model="deepseek-chat",
                quality_score=80 + i,
            ))
        miner = PatternMiner()
        patterns = miner.mine(min_samples=10)
        assert len(patterns) >= 1
        assert patterns[0].intent == "code-generation"
        assert patterns[0].recommended_model == "deepseek-chat"
        assert patterns[0].sample_count == 10
        assert patterns[0].confidence > 0

    def test_mine_only_quality_above_zero(self, scribe_db):
        collector = CaseCollector()
        for i in range(10):
            collector.record(CaseRecord(
                intent="code-generation", user_input=f"inp_{i}", response_content=f"resp_{i}",
                provider="deepseek", model="deepseek-chat",
                quality_score=0,
            ))
        miner = PatternMiner()
        patterns = miner.mine(min_samples=5)
        assert patterns == []

    def test_mine_multiple_patterns(self, scribe_db):
        collector = CaseCollector()
        for i in range(10):
            collector.record(CaseRecord(
                intent="code-generation", user_input=f"cg_{i}", response_content=f"resp_{i}",
                provider="deepseek", model="deepseek-chat",
                quality_score=80,
            ))
            collector.record(CaseRecord(
                intent="quick-response", user_input=f"qr_{i}", response_content=f"resp_{i}",
                provider="ollama", model="qwen2.5",
                quality_score=70,
            ))
        miner = PatternMiner()
        patterns = miner.mine(min_samples=10)
        assert len(patterns) == 2

    def test_get_model_ranking_by_intent(self, scribe_db):
        collector = CaseCollector()
        for i in range(3):
            collector.record(CaseRecord(
                intent="code-generation", user_input=f"cg_{i}", response_content=f"resp_{i}",
                provider="deepseek", model="deepseek-chat",
                quality_score=90,
            ))
            collector.record(CaseRecord(
                intent="quick-response", user_input=f"qr_{i}", response_content=f"resp_{i}",
                provider="ollama", model="qwen2.5",
                quality_score=60,
            ))
        miner = PatternMiner()
        ranking = miner.get_model_ranking(intent="code-generation")
        assert len(ranking) == 1
        assert ranking[0]["model"] == "deepseek-chat"
        assert ranking[0]["calls"] == 3

    def test_get_model_ranking_global(self, scribe_db):
        collector = CaseCollector()
        collector.record(CaseRecord(
            intent="code-gen", user_input="a", response_content="b",
            provider="p1", model="m1", quality_score=80,
        ))
        collector.record(CaseRecord(
            intent="quick-chat", user_input="c", response_content="d",
            provider="p2", model="m2", quality_score=70,
        ))
        miner = PatternMiner()
        ranking = miner.get_model_ranking()
        assert len(ranking) == 2

    def test_get_model_ranking_limit(self, scribe_db):
        collector = CaseCollector()
        for i in range(5):
            collector.record(CaseRecord(
                intent="test", user_input=f"inp_{i}", response_content=f"resp_{i}",
                provider="p", model=f"m{i}", quality_score=80,
            ))
        miner = PatternMiner()
        ranking = miner.get_model_ranking(limit=3)
        assert len(ranking) == 3

    def test_health_check_returns_true(self, scribe_db):
        collector = CaseCollector()
        collector.record(CaseRecord(
            intent="test", user_input="hi", response_content="hello",
        ))
        miner = PatternMiner()
        result = asyncio.run(miner.health_check())
        assert result is True
