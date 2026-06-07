"""书记员模块 - 公共接口与数据类"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ScribeMetrics:
    """Skill 运行指标"""
    skill_name: str
    records_processed: int = 0
    errors_count: int = 0
    avg_latency_ms: float = 0.0
    last_run_at: str = ""


class ScribeSkill(ABC):
    """书记员 Skill 统一接口"""

    name: str = ""
    version: str = "1.0.0"
    description: str = ""

    @abstractmethod
    async def health_check(self) -> bool:
        """可用性检查，返回 True 表示就绪"""
        ...

    @abstractmethod
    def get_metrics(self) -> ScribeMetrics:
        """获取运行指标"""
        ...


@dataclass
class CaseRecord:
    """案例记录"""
    intent: str
    user_input: str
    response_content: str
    provider: str = ""
    model: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    cost: float = 0.0
    latency_ms: int = 0
    quality_score: float = 0.0
    tags: list[str] = field(default_factory=list)
    source: str = "manual"


@dataclass
class SearchResult:
    """检索结果"""
    id: int
    intent: str
    user_input: str
    response_content: str
    provider: str
    model: str
    quality_score: float
    tags: list[str]
    summary: str = ""
    relevance_score: float = 0.0
    usage_count: int = 0


@dataclass
class Pattern:
    """发现的模式"""
    name: str
    intent: str
    description: str
    recommended_model: str
    confidence: float
    sample_count: int


@dataclass
class ReviewReport:
    """复盘报告"""
    date: str
    total_calls: int
    total_cost: float
    total_saved: float
    quality_distribution: dict  # {"excellent": N, "good": N, ...}
    top_models: list[tuple[str, int]]  # (model, count)
    patterns_found: list[Pattern]
    suggestions: list[str]
