import asyncio

from backend.scribe.collector import CaseCollector
from backend.scribe.retriever import CaseRetriever
from backend.scribe.interfaces import CaseRecord


class TestCaseRetriever:
    def _setup_data(self, collector: CaseCollector):
        cases = [
            CaseRecord(
                intent="code-generation",
                user_input="写一个快速排序算法",
                response_content="def quick_sort(arr): ...",
                provider="deepseek", model="deepseek-chat",
                quality_score=90, tags=["python", "sort"],
            ),
            CaseRecord(
                intent="quick-response",
                user_input="今天的天气怎么样",
                response_content="今天天气晴朗",
                provider="ollama", model="qwen2.5",
                quality_score=70, tags=["weather"],
            ),
            CaseRecord(
                intent="code-generation",
                user_input="写一个二分查找",
                response_content="def binary_search(arr, target): ...",
                provider="deepseek", model="deepseek-chat",
                quality_score=85, tags=["python", "search"],
            ),
        ]
        for c in cases:
            collector.record(c)

    def test_search_returns_matching_results(self, scribe_db):
        collector = CaseCollector()
        self._setup_data(collector)
        retriever = CaseRetriever()
        results = retriever.search("binary")
        assert len(results) > 0
        assert any("search" in r.tags for r in results)

    def test_search_no_match_returns_empty(self, scribe_db):
        collector = CaseCollector()
        self._setup_data(collector)
        retriever = CaseRetriever()
        results = retriever.search("zzzznotexistkeywordxxxx")
        assert results == []

    def test_search_with_tags(self, scribe_db):
        collector = CaseCollector()
        self._setup_data(collector)
        retriever = CaseRetriever()
        results = retriever.search("", tags=["python"])
        assert len(results) >= 2

    def test_search_fts_error_tolerance(self, scribe_db):
        collector = CaseCollector()
        self._setup_data(collector)
        retriever = CaseRetriever()
        results = retriever.search("binary")
        assert isinstance(results, list)

    def test_list_recent_returns_ordered(self, scribe_db):
        collector = CaseCollector()
        self._setup_data(collector)
        retriever = CaseRetriever()
        recent = retriever.list_recent(10)
        assert len(recent) == 3
        dates = [r["created_at"] for r in recent]
        assert dates == sorted(dates, reverse=True)

    def test_list_recent_limit(self, scribe_db):
        collector = CaseCollector()
        for i in range(10):
            collector.record(CaseRecord(
                intent="test", user_input=f"inp_{i}", response_content=f"resp_{i}",
            ))
        retriever = CaseRetriever()
        assert len(retriever.list_recent(3)) == 3
        assert len(retriever.list_recent(100)) == 10

    def test_health_check_returns_true(self, scribe_db):
        collector = CaseCollector()
        collector.record(CaseRecord(
            intent="test", user_input="hi", response_content="hello",
        ))
        retriever = CaseRetriever()
        result = asyncio.run(retriever.health_check())
        assert result is True

    def test_health_check_empty_db(self, scribe_db):
        collector = CaseCollector()
        retriever = CaseRetriever()
        result = asyncio.run(retriever.health_check())
        assert result is True
