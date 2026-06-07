"""
LLM-Router 后端

模块结构:
  - api/          REST API 层
  - scribe/       书记员模块（案例采集、检索、模式挖掘、复盘）
  - providers/    LLM Provider 适配器
  - tracker/      调用记录与成本追踪
  - evaluator/    质量评估
"""

from .scribe.interfaces import CaseRecord, SearchResult, Pattern, ReviewReport
from .scribe.router import SkillRouter

__all__ = ["SkillRouter", "CaseRecord", "SearchResult", "Pattern", "ReviewReport"]
