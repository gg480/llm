"""Skill 派发器 — 统一调度入口"""

from .collector import CaseCollector
from .retriever import CaseRetriever
from .miner import PatternMiner
from .reporter import ReviewReporter
from .error_guard import ErrorGuard
from .interfaces import CaseRecord, ScribeMetrics


class SkillRouter:
    """书记员 Skill 统一派发器"""

    def __init__(self):
        self.collector = CaseCollector()
        self.retriever = CaseRetriever()
        self.miner = PatternMiner()
        self.reporter = ReviewReporter()
        self.error_guard = ErrorGuard()

    async def dispatch(self, action: str, params: dict = None) -> dict:
        params = params or {}
        match action:
            case "record_call":
                case = CaseRecord(**params)
                return {"id": self.collector.record(case)}
            case "delete_case":
                return {"deleted": self.collector.delete(params["id"])}
            case "search_cases":
                return {"results": self.retriever.search(params.get("q", ""), params.get("tags"))}
            case "mine_patterns":
                return {"patterns": self.miner.mine()}
            case "generate_review":
                return {"report": self.reporter.generate_daily(params.get("date"))}
            case "log_decision":
                return {"id": self.error_guard.log_decision(**params)}
            case "get_accuracy":
                return self.error_guard.get_sprint_accuracy(params.get("sprint", ""))
            case "health":
                return await self._health_check()
            case _:
                raise ValueError(f"Unknown action: {action}")

    async def _health_check(self) -> dict[str, bool]:
        results = {}
        for name, skill in [
            ("collector", self.collector),
            ("retriever", self.retriever),
            ("miner", self.miner),
            ("reporter", self.reporter),
            ("error_guard", self.error_guard),
        ]:
            try:
                results[name] = await skill.health_check()
            except Exception:
                results[name] = False
        return results
