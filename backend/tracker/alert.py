"""用量告警检查器

检查以下阈值：
1. 日成本超过阈值（默认 $1/天）
2. 缓存命中率低于阈值（默认 < 20%）
3. Provider 不可用次数超过阈值（默认 5 次/小时）
"""
import logging
from datetime import datetime, timezone

logger = logging.getLogger("llm-router.alert")


class AlertChecker:
    """用量告警检查器"""

    def __init__(self, call_store=None, cache_manager=None):
        self.call_store = call_store
        self.cache_manager = cache_manager

    def check_daily_cost(self, threshold: float = 7.0) -> dict:
        """检查当日总成本（人民币）是否超过阈值"""
        if not self.call_store:
            return {"alert": False, "type": "daily_cost", "error": "call_store 未初始化"}
        try:
            costs = self.call_store.get_cost_by_date(1)
            today_cost = 0.0
            if costs:
                today_cost = costs[0].get("total", 0) or 0
            if today_cost > threshold:
                return {
                    "alert": True,
                    "type": "daily_cost",
                    "value": round(today_cost, 4),
                    "threshold": threshold,
                }
            return {"alert": False, "type": "daily_cost", "value": round(today_cost, 4), "threshold": threshold}
        except Exception as e:
            logger.warning("检查日成本失败: %s", e)
            return {"alert": False, "type": "daily_cost", "error": str(e)}

    def check_cache_hit_rate(self, threshold: float = 0.2) -> dict:
        """检查缓存命中率是否低于阈值"""
        if not self.cache_manager:
            return {"alert": False, "type": "cache_hit_rate", "error": "cache_manager 未初始化"}
        try:
            stats = self.cache_manager.stats()
            hit_rate = stats.get("hit_rate", 0) or 0
            if hit_rate < threshold:
                return {
                    "alert": True,
                    "type": "cache_hit_rate",
                    "value": hit_rate,
                    "threshold": threshold,
                }
            return {"alert": False, "type": "cache_hit_rate", "value": hit_rate, "threshold": threshold}
        except Exception as e:
            logger.warning("检查缓存命中率失败: %s", e)
            return {"alert": False, "type": "cache_hit_rate", "error": str(e)}

    def check_provider_errors(self, threshold: int = 5) -> dict:
        """检查最近 1 小时内的 provider 错误数是否超过阈值"""
        try:
            from ..tracker.request_log import query_failures

            failures = query_failures(days=1)
            now = datetime.now(timezone.utc).timestamp()
            recent_count = 0
            for f in failures:
                try:
                    ts = f.get("timestamp", "")
                    if ts:
                        from datetime import datetime as dt

                        ft = dt.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
                        if (now - ft) <= 3600:
                            recent_count += 1
                except Exception:
                    continue
            if recent_count > threshold:
                return {
                    "alert": True,
                    "type": "provider_errors",
                    "value": recent_count,
                    "threshold": threshold,
                }
            return {"alert": False, "type": "provider_errors", "value": recent_count, "threshold": threshold}
        except Exception as e:
            logger.warning("检查 provider 错误数失败: %s", e)
            return {"alert": False, "type": "provider_errors", "error": str(e)}

    def check_all(self, daily_cost_threshold: float = 7.0,
                  cache_hit_rate_threshold: float = 0.2,
                  provider_errors_threshold: int = 5) -> list[dict]:
        """执行所有检查，返回告警列表"""
        alerts = []
        for check, threshold in [
            (self.check_daily_cost(daily_cost_threshold), None),
            (self.check_cache_hit_rate(cache_hit_rate_threshold), None),
            (self.check_provider_errors(provider_errors_threshold), None),
        ]:
            if check.get("alert"):
                alerts.append(check)
        return alerts
