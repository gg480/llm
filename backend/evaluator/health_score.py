"""项目健康度评分引擎 — 多维度综合评估"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

logger = logging.getLogger("llm-router.health")


@dataclass
class HealthScore:
    """健康度评分结果"""
    overall_score: float           # 总分 0~100
    dimensions: dict[str, float]   # 各维度分
    warnings: list[str] = field(default_factory=list)
    trend: str = "stable"          # improving / declining / stable
    calculated_at: str = ""
    placeholder_dimensions: list[str] = field(default_factory=list)


class HealthScorer:
    """项目健康度评分引擎

    五维度加权评分：
    - 需求吻合度 (Requirement Fidelity): 近期产出的平均 fidelity_score
    - 路由准确率 (Routing Accuracy): 正确路由的比例
    - 错误复现率 (Error Recurrence): 同类错误重复出现率（越低越好）
    - 标注满意度 (Annotation Satisfaction): 用户标注的好评率
    - 模式沉淀率 (Pattern Adoption Rate): PatternMiner 规则的采纳率
    """

    WEIGHTS = {
        "requirement_fidelity": 0.25,
        "routing_accuracy": 0.25,
        "error_recurrence": 0.20,
        "annotation_satisfaction": 0.15,
        "pattern_adoption": 0.15,
    }

    def __init__(self, call_store=None):
        self.call_store = call_store

    def _compute_fidelity_score(self, days: int = 7) -> float:
        """需求吻合度评分（0~100）——从近期 deviation 记录汇总"""
        if not self.call_store:
            return 75.0
        try:
            calls = self.call_store.get_recent_calls(200)
            if not calls:
                return 75.0
            scores = [c.get("fidelity_score", 75.0) for c in calls if "fidelity_score" in c]
            return round(sum(scores) / len(scores) * 100, 1) if scores else 75.0
        except Exception:
            return 75.0

    def _compute_routing_accuracy(self, days: int = 7) -> float:
        """路由准确率评分（0~100）"""
        if not self.call_store:
            return 80.0
        try:
            calls = self.call_store.get_recent_calls(500)
            if not calls:
                return 80.0
            successful = sum(1 for c in calls if c.get("status") == "success")
            return round(successful / len(calls) * 100, 1) if calls else 80.0
        except Exception:
            return 80.0

    def _compute_error_recurrence(self, days: int = 7) -> float:
        """错误复现率评分（0~100，越高表示错误复现越少越好）"""
        if not self.call_store:
            return 85.0
        try:
            from ..tracker.request_log import query_failures
            failures = query_failures(days)
            if not failures:
                return 100.0
            # 按错误类型去重统计
            error_types = {}
            for f in failures:
                path = f.get("path", "unknown")
                status = f.get("status_code", 0)
                key = f"{status}:{path}"
                error_types[key] = error_types.get(key, 0) + 1
            # 如果单种错误出现超过 3 次说明有复现
            recurring = sum(1 for count in error_types.values() if count > 3)
            score = max(0, 100 - recurring * 15)
            return float(score)
        except Exception:
            return 85.0

    def _compute_annotation_satisfaction(self) -> float:
        """标注满意度评分（0~100）"""
        return 80.0

    def _compute_pattern_adoption(self) -> float:
        """模式沉淀采纳率评分（0~100）"""
        return 70.0

    def score(self, days: int = 7) -> HealthScore:
        """计算综合健康度评分"""
        dims = {
            "requirement_fidelity": self._compute_fidelity_score(days),
            "routing_accuracy": self._compute_routing_accuracy(days),
            "error_recurrence": self._compute_error_recurrence(days),
            "annotation_satisfaction": self._compute_annotation_satisfaction(),
            "pattern_adoption": self._compute_pattern_adoption(),
        }

        overall = sum(dims[k] * self.WEIGHTS[k] for k in dims)

        # 趋势判断（简单版本：对比前后半段）
        trend = "stable"
        sorted_dims = sorted(dims.values())
        if len(sorted_dims) >= 4:
            first_half = sum(sorted_dims[:2]) / 2
            second_half = sum(sorted_dims[-2:]) / 2
            diff = second_half - first_half
            if diff > 5:
                trend = "improving"
            elif diff < -5:
                trend = "declining"

        # 警告
        warnings = []
        if dims["error_recurrence"] < 60:
            warnings.append(f"错误复现率过低 ({dims['error_recurrence']})，建议检查重复错误模式")
        if dims["requirement_fidelity"] < 60:
            warnings.append(f"需求吻合度偏低 ({dims['requirement_fidelity']})，建议回顾需求锚定流程")
        if overall < 50:
            warnings.append(f"综合健康度过低 ({overall})，建议暂停新功能开发，集中修复")

        return HealthScore(
            overall_score=round(overall, 1),
            dimensions=dims,
            warnings=warnings,
            trend=trend,
            calculated_at=datetime.utcnow().isoformat(),
            placeholder_dimensions=["annotation_satisfaction", "pattern_adoption"],
        )
