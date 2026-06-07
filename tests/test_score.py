"""评估模块单元测试：评分函数全覆盖。"""

import pytest

from backend.evaluator.score import (
    score_latency,
    score_token_efficiency,
    compute_error_penalty,
    evaluate_response,
    QualityMetrics,
    LATENCY_THRESHOLDS,
)
from backend.providers.base import LLMResponse


class TestScoreLatency:
    def test_quick_response_fast(self):
        assert score_latency(100, "quick-response") == 100.0

    def test_quick_response_warning_threshold(self):
        assert score_latency(4000, "quick-response") == 100.0
        assert score_latency(5000, "quick-response") == 80.0

    def test_quick_response_critical_threshold(self):
        assert score_latency(10000, "quick-response") == 50.0

    def test_quick_response_exceed_critical(self):
        assert score_latency(20000, "quick-response") == 20.0

    def test_deep_thinking_latency(self):
        assert score_latency(10000, "deep-thinking") == 100.0
        assert score_latency(20000, "deep-thinking") == 80.0
        assert score_latency(40000, "deep-thinking") == 50.0
        assert score_latency(70000, "deep-thinking") == 20.0

    def test_fallback_default_thresholds(self):
        assert score_latency(5000) == 100.0
        assert score_latency(20000) == 50.0
        assert score_latency(50000) == 20.0

    def test_code_generation_thresholds(self):
        assert score_latency(5000, "code-generation") == 100.0
        assert score_latency(10000, "code-generation") == 80.0
        assert score_latency(20000, "code-generation") == 50.0
        assert score_latency(35000, "code-generation") == 20.0

    # --- 新增边界用例 ---

    def test_latency_zero(self):
        """延迟为 0 时应得满分。"""
        assert score_latency(0) == 100.0
        assert score_latency(0, "deep-thinking") == 100.0

    def test_latency_exact_warning_half(self):
        """恰好等于 warning*0.5 边界。"""
        assert score_latency(15000, "deep-thinking") == 100.0  # 30000*0.5

    def test_latency_exact_warning(self):
        """恰好等于 warning 阈值。"""
        assert score_latency(30000, "deep-thinking") == 80.0

    def test_latency_exact_critical(self):
        """恰好等于 critical 阈值。"""
        assert score_latency(60000, "deep-thinking") == 50.0

    def test_latency_unknown_task_id(self):
        """未知 task_id 应回退到 fallback 阈值（warning=15000, critical=30000）。"""
        assert score_latency(5000, "unknown-task") == 100.0   # <= 7500(15000*0.5)
        assert score_latency(10000, "unknown-task") == 80.0   # <= 15000
        assert score_latency(20000, "unknown-task") == 50.0   # <= 30000
        assert score_latency(50000, "unknown-task") == 20.0   # > 30000

    def test_latency_all_task_types_have_defaults(self):
        """所有 LATENCY_THRESHOLDS 中定义的任务类型均有阈值。"""
        for task_id in LATENCY_THRESHOLDS:
            assert score_latency(1, task_id) == 100.0
            assert score_latency(999999, task_id) == 20.0

    def test_latency_local_only_thresholds(self):
        """local-only 使用 depth-thinking 的阈值（30000/60000）。"""
        assert score_latency(10000, "local-only") == 100.0
        assert score_latency(20000, "local-only") == 80.0
        assert score_latency(40000, "local-only") == 50.0
        assert score_latency(70000, "local-only") == 20.0


class TestScoreTokenEfficiency:
    def test_zero_tokens(self):
        assert score_token_efficiency(0, 0) == 60.0

    def test_low_output_ratio(self):
        assert score_token_efficiency(1000, 50) == 40.0

    def test_medium_output_ratio(self):
        assert score_token_efficiency(1000, 200) == 60.0

    def test_good_output_ratio(self):
        assert score_token_efficiency(1000, 800) == 80.0

    def test_high_output_ratio(self):
        assert score_token_efficiency(100, 300) == 90.0

    def test_very_high_output_ratio(self):
        assert score_token_efficiency(100, 800) == 100.0

    # --- 新增边界用例 ---

    def test_input_zero_output_positive(self):
        """input_tokens=0 时不应除零崩溃，output 远大于 input 应高分。"""
        score = score_token_efficiency(0, 500)
        # max(input_tokens, 1) = 1, ratio=500/1=500, >=5.0 → 100.0
        assert score == 100.0

    def test_output_zero_large_input(self):
        """output_tokens=0 时 ratio=0，返回最低分。"""
        assert score_token_efficiency(1000, 0) == 40.0

    def test_both_zero_tokens(self):
        """input=0, output=0 → total=0 → 返回 60.0（已覆盖但显式验证）。"""
        assert score_token_efficiency(0, 0) == 60.0

    def test_ratio_at_lower_boundary(self):
        """ratio 恰好在各区间边界。"""
        assert score_token_efficiency(100, 9) == 40.0   # ratio=0.09 < 0.1
        assert score_token_efficiency(100, 10) == 60.0  # ratio=0.1 → 进入 [0.1, 0.3)
        assert score_token_efficiency(100, 29) == 60.0  # ratio=0.29 < 0.3
        assert score_token_efficiency(100, 30) == 80.0  # ratio=0.3 → 进入 [0.3, 1.0)
        assert score_token_efficiency(100, 99) == 80.0  # ratio=0.99 < 1.0
        assert score_token_efficiency(100, 100) == 90.0 # ratio=1.0 → 进入 [1.0, 5.0)
        assert score_token_efficiency(100, 499) == 90.0 # ratio=4.99 < 5.0
        assert score_token_efficiency(100, 500) == 100.0# ratio=5.0 → >= 5.0


class TestComputeErrorPenalty:
    def test_no_error(self):
        assert compute_error_penalty(None) == 0.0

    def test_rate_limit_error(self):
        assert compute_error_penalty("Rate limit exceeded") == 30.0
        assert compute_error_penalty("429 Too Many Requests") == 30.0

    def test_timeout_error(self):
        assert compute_error_penalty("Request timed out") == 40.0
        assert compute_error_penalty("timeout after 30s") == 40.0

    def test_auth_error(self):
        assert compute_error_penalty("Authentication failed") == 50.0
        assert compute_error_penalty("401 Unauthorized") == 50.0
        assert compute_error_penalty("403 Forbidden") == 50.0

    def test_other_error(self):
        assert compute_error_penalty("Some random error") == 20.0

    # --- 新增边界用例 ---

    def test_empty_string_error(self):
        """空字符串被当作 falsy 值，应返回 0.0。"""
        assert compute_error_penalty("") == 0.0

    def test_case_insensitivity_rate_limit(self):
        """rate limit 匹配不区分大小写。"""
        assert compute_error_penalty("RATE LIMIT EXCEEDED") == 30.0
        assert compute_error_penalty("Rate Limit Exceeded") == 30.0

    def test_case_insensitivity_timeout(self):
        """timeout 匹配不区分大小写。"""
        assert compute_error_penalty("TIMEOUT OCCURRED") == 40.0

    def test_429_mixed_format(self):
        """429 状态码各种变体。"""
        assert compute_error_penalty("status 429") == 30.0
        assert compute_error_penalty("HTTP 429") == 30.0

    def test_auth_variants(self):
        """各种认证错误变体。"""
        assert compute_error_penalty("401 Unauthorized access") == 50.0
        assert compute_error_penalty("403 Forbidden resource") == 50.0
        assert compute_error_penalty("authentication token expired") == 50.0

    def test_error_substring_matches_first(self):
        """错误消息匹配到多个规则时，优先匹配先出现的条件。"""
        # "rate limit" 在 if 判断中先于 "timeout"
        assert compute_error_penalty("rate limit timeout") == 30.0


class TestEvaluateResponse:
    def _make_response(self, latency_ms=100, input_tokens=100, output_tokens=200, error=None):
        return LLMResponse(
            content="test",
            model="deepseek-chat",
            provider="deepseek",
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost=0.01,
            latency_ms=latency_ms,
            error=error,
        )

    def test_perfect_response(self):
        quality = evaluate_response(self._make_response(), "quick-response")
        assert quality.overall_score > 80.0
        assert quality.score_breakdown != ""
        assert quality.error_penalty == 0.0

    def test_slow_response_penalized(self):
        fast = evaluate_response(self._make_response(latency_ms=100), "quick-response")
        slow = evaluate_response(self._make_response(latency_ms=20000), "quick-response")
        assert fast.overall_score > slow.overall_score

    def test_error_response_penalized(self):
        ok = evaluate_response(self._make_response(), "quick-response")
        err = evaluate_response(self._make_response(error="timeout"), "quick-response")
        assert ok.overall_score > err.overall_score
        assert err.error_penalty > 0

    def test_score_range(self):
        for task_id in ["deep-thinking", "code-generation", "quick-response", "local-only", "fallback"]:
            quality = evaluate_response(self._make_response(latency_ms=10000), task_id)
            assert 0 <= quality.overall_score <= 100

    def test_score_breakdown_format(self):
        quality = evaluate_response(self._make_response(latency_ms=1000, input_tokens=50, output_tokens=200))
        parts = quality.score_breakdown.split("; ")
        assert len(parts) == 3
        assert "延迟分" in parts[0]
        assert "Token效率分" in parts[1]
        assert "错误扣分" in parts[2]

    # --- 新增边界用例 ---

    def test_zero_latency_response(self):
        """延迟为 0 的场景。"""
        quality = evaluate_response(self._make_response(latency_ms=0), "quick-response")
        assert quality.latency_score == 100.0
        assert quality.overall_score > 80.0

    def test_max_penalty_response(self):
        """最大惩罚场景：高延迟 + 输出极少 + 严重错误。"""
        quality = evaluate_response(
            self._make_response(latency_ms=999999, input_tokens=1000, output_tokens=0, error="401 Unauthorized"),
            "quick-response",
        )
        assert quality.latency_score == 20.0
        assert quality.token_efficiency_score == 40.0
        assert quality.error_penalty == 50.0
        # overall = 20*0.4 + 40*0.2 + (100-50)*0.4 = 8 + 8 + 20 = 36
        assert quality.overall_score == 36.0

    def test_exact_score_known_calculation(self):
        """验证已知输入的精确计算值。"""
        quality = evaluate_response(
            self._make_response(latency_ms=100, input_tokens=100, output_tokens=200, error=None),
            "quick-response",
        )
        # latency: 100 <= 4000 → 100
        # token: 200/100=2.0 → ratio 1.0~5.0 → 90
        # error_penalty: None → 0, base=100
        # overall = 100*0.4 + 90*0.2 + 100*0.4 = 40 + 18 + 40 = 98
        assert quality.latency_score == 100.0
        assert quality.token_efficiency_score == 90.0
        assert quality.error_penalty == 0.0
        assert quality.overall_score == 98.0

    def test_score_clamp_upper_bound(self):
        """综合得分被限制在 100 以内。"""
        # 构造一个极其优异的场景：理论上超过 100，但应该被 clamp
        quality = evaluate_response(
            self._make_response(latency_ms=0, input_tokens=1, output_tokens=1000, error=None),
            "quick-response",
        )
        assert quality.overall_score <= 100.0

    def test_score_clamp_lower_bound(self):
        """综合得分被限制在 0 以上。"""
        quality = evaluate_response(
            self._make_response(latency_ms=999999, input_tokens=0, output_tokens=0, error="timeout fatal"),
            "quick-response",
        )
        assert 0 <= quality.overall_score <= 100

    def test_quality_metrics_dataclass_fields(self):
        """验证 QualityMetrics 数据类字段完整。"""
        quality = evaluate_response(self._make_response(), "fallback")
        assert isinstance(quality, QualityMetrics)
        assert isinstance(quality.overall_score, float)
        assert isinstance(quality.latency_score, float)
        assert isinstance(quality.token_efficiency_score, float)
        assert isinstance(quality.error_penalty, float)
        assert isinstance(quality.score_breakdown, str)

    def test_different_task_ids_affect_latency_score_only(self):
        """不同 task_id 应只影响延迟分，不影响 Token 效率和错误扣分。"""
        base = self._make_response(latency_ms=20000, input_tokens=100, output_tokens=200)
        q_fast = evaluate_response(base, "quick-response")
        q_deep = evaluate_response(base, "deep-thinking")

        # quick-response: 20000 > critical(15000) → 20
        # deep-thinking: 20000 < warning(30000) → 80
        assert q_fast.latency_score == 20.0
        assert q_deep.latency_score == 80.0

        # Token 效率和错误扣分应相同
        assert q_fast.token_efficiency_score == q_deep.token_efficiency_score
        assert q_fast.error_penalty == q_deep.error_penalty
