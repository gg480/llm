from ..tracker.store import CallStore


def report_quality_summary(store: CallStore, limit: int = 100) -> str:
    calls = store.get_recent_calls(limit)
    if not calls:
        return "暂无调用记录，无法生成质量报告"

    from .score import score_latency, score_token_efficiency, compute_error_penalty

    task_groups: dict[str, dict] = {}
    model_groups: dict[str, dict] = {}

    for c in calls:
        task_id = c["task_id"]
        model_key = f"{c['provider']}/{c['model']}"
        latency = c["latency_ms"]
        inp = c["input_tokens"]
        out = c["output_tokens"]
        err = c["error"]
        status = c["status"]

        latency_score = score_latency(latency, task_id)
        token_score = score_token_efficiency(inp, out)
        error_penalty = compute_error_penalty(err)
        base = 100.0 - error_penalty
        quality = latency_score * 0.4 + token_score * 0.2 + base * 0.4

        for groups, key in [(task_groups, task_id), (model_groups, model_key)]:
            if key not in groups:
                groups[key] = {"total": 0, "score_sum": 0, "errors": 0, "latency_sum": 0}
            g = groups[key]
            g["total"] += 1
            g["score_sum"] += quality
            g["latency_sum"] += latency
            if status == "error":
                g["errors"] += 1

    lines = ["质量报告\n"]

    lines.append("按任务聚合:")
    lines.append(f"{'任务':<20} {'调用数':<8} {'平均分':<8} {'错误率':<8} {'平均延迟':<10}")
    lines.append("-" * 55)
    for task_id, g in sorted(task_groups.items(), key=lambda x: x[1]["score_sum"] / x[1]["total"]):
        avg_score = g["score_sum"] / g["total"]
        error_rate = g["errors"] / g["total"] * 100
        avg_latency = g["latency_sum"] / g["total"]
        lines.append(
            f"{task_id:<20} {g['total']:<8} {avg_score:<8.1f} {error_rate:<7.1f}% {avg_latency:<10.0f}ms"
        )

    lines.append("")
    lines.append("按模型聚合:")
    lines.append(f"{'模型':<30} {'调用数':<8} {'平均分':<8} {'错误率':<8} {'平均延迟':<10}")
    lines.append("-" * 65)
    for model_key, g in sorted(model_groups.items(), key=lambda x: x[1]["score_sum"] / x[1]["total"]):
        avg_score = g["score_sum"] / g["total"]
        error_rate = g["errors"] / g["total"] * 100
        avg_latency = g["latency_sum"] / g["total"]
        lines.append(
            f"{model_key:<30} {g['total']:<8} {avg_score:<8.1f} {error_rate:<7.1f}% {avg_latency:<10.0f}ms"
        )

    return "\n".join(lines)
