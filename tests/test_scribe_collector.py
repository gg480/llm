import asyncio

from backend.scribe.collector import CaseCollector
from backend.scribe.interfaces import CaseRecord


class TestCaseCollector:
    def test_record_returns_valid_id(self, scribe_db):
        collector = CaseCollector()
        case = CaseRecord(
            intent="code-generation",
            user_input="写一个二分查找函数",
            response_content="def binary_search...",
            provider="deepseek",
            model="deepseek-chat",
            input_tokens=100,
            output_tokens=200,
            cost=0.001,
            latency_ms=500,
            quality_score=90,
            tags=["python", "algorithm"],
        )
        case_id = collector.record(case)
        assert isinstance(case_id, int)
        assert case_id > 0

    def test_record_minimal_fields(self, scribe_db):
        collector = CaseCollector()
        case = CaseRecord(
            intent="quick-response",
            user_input="你好",
            response_content="你好！",
        )
        case_id = collector.record(case)
        assert isinstance(case_id, int)
        assert case_id > 0

    def test_delete_existing_case(self, scribe_db):
        collector = CaseCollector()
        case = CaseRecord(
            intent="test",
            user_input="test input",
            response_content="test response",
        )
        case_id = collector.record(case)
        assert collector.delete(case_id) is True

    def test_delete_non_existing_case(self, scribe_db):
        collector = CaseCollector()
        assert collector.delete(99999) is False

    def test_get_stats_empty_db(self, scribe_db):
        collector = CaseCollector()
        stats = collector.get_stats()
        assert stats["total_cases"] == 0
        assert stats["avg_quality_score"] == 0.0
        assert stats["total_cost"] == 0.0

    def test_get_stats_after_records(self, scribe_db):
        collector = CaseCollector()
        collector.record(CaseRecord(
            intent="code", user_input="a", response_content="b",
            provider="deepseek", model="m1", cost=0.01, quality_score=80,
        ))
        collector.record(CaseRecord(
            intent="chat", user_input="c", response_content="d",
            provider="ollama", model="m2", cost=0.0, quality_score=60,
        ))
        stats = collector.get_stats()
        assert stats["total_cases"] == 2
        assert stats["avg_quality_score"] == 70.0
        assert stats["total_cost"] == 0.01

    def test_record_multiple_times(self, scribe_db):
        collector = CaseCollector()
        ids = []
        for i in range(5):
            case = CaseRecord(
                intent="test",
                user_input=f"input_{i}",
                response_content=f"response_{i}",
            )
            ids.append(collector.record(case))
        assert len(set(ids)) == 5
        stats = collector.get_stats()
        assert stats["total_cases"] == 5

    def test_health_check_returns_true(self, scribe_db):
        collector = CaseCollector()
        result = asyncio.run(collector.health_check())
        assert result is True
