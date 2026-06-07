from datetime import datetime

from backend.scribe.collector import CaseCollector
from backend.scribe.reporter import ReviewReporter
from backend.scribe.interfaces import CaseRecord


class TestReviewReporter:
    def test_generate_daily_no_data(self, scribe_db):
        CaseCollector()
        reporter = ReviewReporter()
        report = reporter.generate_daily("2099-01-01")
        assert report.total_calls == 0
        assert report.suggestions == ["今日无调用记录"]

    def test_generate_daily_with_data(self, scribe_db):
        collector = CaseCollector()
        today = datetime.now().strftime("%Y-%m-%d")
        collector.record(CaseRecord(
            intent="code-gen", user_input="a", response_content="b",
            provider="deepseek", model="deepseek-chat",
            cost=0.01, quality_score=85,
        ))
        collector.record(CaseRecord(
            intent="quick-chat", user_input="c", response_content="d",
            provider="ollama", model="qwen2.5",
            cost=0.0, quality_score=70,
        ))
        reporter = ReviewReporter()
        report = reporter.generate_daily(today)
        assert report.total_calls == 2
        assert report.total_cost > 0
        assert "deepseek-chat" in [m[0] for m in report.top_models]

    def test_generate_daily_ollama_saved(self, scribe_db):
        collector = CaseCollector()
        today = datetime.now().strftime("%Y-%m-%d")
        collector.record(CaseRecord(
            intent="test", user_input="a", response_content="b",
            provider="ollama", model="qwen2.5",
            cost=0.0, quality_score=80,
        ))
        reporter = ReviewReporter()
        report = reporter.generate_daily(today)
        assert report.total_saved >= 0

    def test_generate_daily_quality_distribution(self, scribe_db):
        collector = CaseCollector()
        today = datetime.now().strftime("%Y-%m-%d")
        collector.record(CaseRecord(intent="t1", user_input="a", response_content="b",
                                     quality_score=85))
        collector.record(CaseRecord(intent="t2", user_input="c", response_content="d",
                                     quality_score=65))
        collector.record(CaseRecord(intent="t3", user_input="e", response_content="f",
                                     quality_score=45))
        collector.record(CaseRecord(intent="t4", user_input="g", response_content="h",
                                     quality_score=25))
        reporter = ReviewReporter()
        report = reporter.generate_daily(today)
        assert report.quality_distribution["excellent"] == 1
        assert report.quality_distribution["good"] == 1
        assert report.quality_distribution["fair"] == 1
        assert report.quality_distribution["poor"] == 1

    def test_generate_daily_with_patterns(self, scribe_db):
        collector = CaseCollector()
        today = datetime.now().strftime("%Y-%m-%d")
        for i in range(10):
            collector.record(CaseRecord(
                intent="code-gen", user_input=f"a{i}", response_content=f"b{i}",
                provider="deepseek", model="deepseek-chat",
                quality_score=80,
            ))
        reporter = ReviewReporter()
        report = reporter.generate_daily(today)
        assert report.total_calls >= 10

    def test_generate_suggestions_cost_trigger(self, scribe_db):
        collector = CaseCollector()
        today = datetime.now().strftime("%Y-%m-%d")
        for _ in range(3):
            collector.record(CaseRecord(intent="t1", user_input="a", response_content="b",
                                         provider="deepseek", cost=2.0, quality_score=80))
        reporter = ReviewReporter()
        report = reporter.generate_daily(today)
        cost_suggestions = [s for s in report.suggestions if "花费" in s]
        assert len(cost_suggestions) >= 1

    def test_generate_suggestions_normal(self, scribe_db):
        collector = CaseCollector()
        today = datetime.now().strftime("%Y-%m-%d")
        collector.record(CaseRecord(intent="t1", user_input="a", response_content="b",
                                     quality_score=90))
        reporter = ReviewReporter()
        report = reporter.generate_daily(today)
        assert len(report.suggestions) >= 1
        assert any("今日表现正常" in s or "无需特别优化" in s for s in report.suggestions)
