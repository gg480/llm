from dataclasses import dataclass
from typing import Optional
from ..providers.base import LLMResponse


@dataclass
class QualityMetrics:
    overall_score: float
    latency_score: float
    token_efficiency_score: float
    error_penalty: float
    score_breakdown: str


LATENCY_THRESHOLDS = {
    "deep-thinking": {"warning": 30000, "critical": 60000},
    "code-generation": {"warning": 15000, "critical": 30000},
    "quick-response": {"warning": 8000, "critical": 15000},
    "local-only": {"warning": 30000, "critical": 60000},
    "fallback": {"warning": 15000, "critical": 30000},
}


def score_latency(latency_ms: float, task_id: str = "fallback") -> float:
    thresholds = LATENCY_THRESHOLDS.get(task_id, LATENCY_THRESHOLDS["fallback"])
    if latency_ms <= thresholds["warning"] * 0.5:
        return 100.0
    if latency_ms <= thresholds["warning"]:
        return 80.0
    if latency_ms <= thresholds["critical"]:
        return 50.0
    return 20.0


def score_token_efficiency(input_tokens: int, output_tokens: int) -> float:
    total = input_tokens + output_tokens
    if total == 0:
        return 60.0
    ratio = output_tokens / max(input_tokens, 1)
    if ratio < 0.1:
        return 40.0
    if ratio < 0.3:
        return 60.0
    if ratio < 1.0:
        return 80.0
    if ratio < 5.0:
        return 90.0
    return 100.0


def compute_error_penalty(error: Optional[str]) -> float:
    if not error:
        return 0.0
    error_lower = error.lower()
    if "rate limit" in error_lower or "429" in error_lower:
        return 30.0
    if "timeout" in error_lower or "timed out" in error_lower:
        return 40.0
    if "authentication" in error_lower or "401" in error_lower or "403" in error_lower:
        return 50.0
    return 20.0


def evaluate_response(
    response: LLMResponse,
    task_id: str = "fallback",
) -> QualityMetrics:
    latency_score = score_latency(response.latency_ms, task_id)
    token_score = score_token_efficiency(response.input_tokens, response.output_tokens)
    error_penalty = compute_error_penalty(response.error)

    base_score = 100.0 - error_penalty
    overall = latency_score * 0.4 + token_score * 0.2 + base_score * 0.4
    overall = max(0, min(100, overall))

    parts = [
        f"延迟分={latency_score:.0f}(权重0.4)",
        f"Token效率分={token_score:.0f}(权重0.2)",
        f"错误扣分={error_penalty:.0f}(权重0.4)",
    ]
    return QualityMetrics(
        overall_score=round(overall, 1),
        latency_score=round(latency_score, 1),
        token_efficiency_score=round(token_score, 1),
        error_penalty=error_penalty,
        score_breakdown="; ".join(parts),
    )
