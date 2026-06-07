from .store import CallStore


def format_cost(cost: float) -> str:
    if cost < 0.01:
        return f"{cost * 100:.2f}分"
    return f"¥{cost:.4f}"


def print_cost_summary(store: CallStore):
    costs = store.get_cost_by_provider()
    total = sum(c["total"] for c in costs)

    lines = ["成本汇总\n"]
    lines.append(f"{'Provider':<20} {'调用次数':<10} {'总成本':<12}")
    lines.append("-" * 45)
    for c in costs:
        lines.append(
            f"{c['provider']:<20} {c['calls']:<10} {format_cost(c['total']):<12}"
        )
    lines.append("-" * 45)
    lines.append(f"{'总计':<20} {'':<10} {format_cost(total):<12}")
    return "\n".join(lines)


def print_cost_trend(store: CallStore, days: int = 7):
    trends = store.get_cost_by_date(days)
    lines = [f"最近 {days} 天成本趋势\n"]
    for t in trends:
        lines.append(f"  {t['date']}: {format_cost(t['total'])}")
    return "\n".join(lines)
