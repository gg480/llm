from ..tracker.store import CallStore
from .score import compute_error_penalty


def analyze_and_suggest(store: CallStore, limit: int = 200) -> str:
    calls = store.get_recent_calls(limit)
    if not calls:
        return "暂无数据，无法提供优化建议"

    total = len(calls)
    errors = [c for c in calls if c["status"] == "error"]
    error_calls = len(errors)
    error_rate = error_calls / total * 100

    suggestions: list[str] = []

    if error_rate > 20:
        suggestions.append(
            f"[警告] 错误率 {error_rate:.1f}% 偏高（{error_calls}/{total}），建议检查：\n"
            f"   - API Key 是否有效\n"
            f"   - 网络连接是否稳定\n"
            f"   - 是否触发了 Provider 的速率限制"
        )
    else:
        suggestions.append(f"[通过] 错误率 {error_rate:.1f}%（{error_calls}/{total}），在正常范围")

    error_types: dict[str, int] = {}
    for c in errors:
        err = c.get("error", "unknown") or "unknown"
        if "429" in err or "rate limit" in err.lower():
            error_types["rate_limit"] = error_types.get("rate_limit", 0) + 1
        elif "timeout" in err.lower():
            error_types["timeout"] = error_types.get("timeout", 0) + 1
        elif "401" in err or "auth" in err.lower():
            error_types["auth"] = error_types.get("auth", 0) + 1
        else:
            error_types["other"] = error_types.get("other", 0) + 1

    if error_types:
        suggestions.append("\n错误类型分布:")
        for etype, count in sorted(error_types.items(), key=lambda x: -x[1]):
            suggestions.append(f"   {etype}: {count} 次 ({count/error_calls*100:.1f}%)")

    slow_calls = [c for c in calls if c["latency_ms"] > 15000]
    if slow_calls:
        slow_ratio = len(slow_calls) / total * 100
        suggestions.append(
            f"\n[超时] {len(slow_calls)}/{total} 次调用延迟超过 15s（{slow_ratio:.1f}%）\n"
            f"   如果频繁出现，考虑在 rules.yaml 中调大 timeout_seconds"
        )

    zero_token = [c for c in calls if c["input_tokens"] == 0 and c["output_tokens"] == 0]
    if zero_token:
        suggestions.append(
            f"\n[警告] 存在 {len(zero_token)} 次 Token 为 0 的调用记录，可能是 Provider 返回异常"
        )

    heading = f"基于最近 {total} 次调用的优化建议\n"
    heading += "=" * 45 + "\n"
    return heading + "\n".join(suggestions)
