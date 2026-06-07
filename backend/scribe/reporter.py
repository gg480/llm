"""复盘报告生成器 — 每日/周度复盘"""

from datetime import datetime, timedelta
from .interfaces import ScribeSkill, ScribeMetrics, ReviewReport
from .collector import _get_db
from .miner import PatternMiner


class ReviewReporter(ScribeSkill):
    name = "review-reporter"
    version = "1.0.0"
    description = "Three-Part 复盘报告：数据摘要 → 质量评分 → 优化建议"

    def __init__(self):
        self._miner = PatternMiner()
        self._reports = 0

    async def health_check(self) -> bool:
        return True

    def get_metrics(self) -> ScribeMetrics:
        return ScribeMetrics(
            skill_name=self.name,
            records_processed=self._reports,
        )

    def generate_daily(self, date_str: str | None = None) -> ReviewReport:
        """生成单日复盘报告"""
        if date_str is None:
            date_str = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

        conn = _get_db()

        row = conn.execute(
            """SELECT COUNT(*) as total, SUM(cost) as total_cost
               FROM cases WHERE date(created_at) = ?""",
            (date_str,),
        ).fetchone()

        if not row or row["total"] == 0:
            conn.close()
            return ReviewReport(
                date=date_str, total_calls=0, total_cost=0, total_saved=0,
                quality_distribution={}, top_models=[], patterns_found=[], suggestions=["今日无调用记录"]
            )

        # 质量分布
        quality_rows = conn.execute(
            """SELECT
                COUNT(CASE WHEN quality_score >= 80 THEN 1 END) as excellent,
                COUNT(CASE WHEN quality_score >= 60 AND quality_score < 80 THEN 1 END) as good,
                COUNT(CASE WHEN quality_score >= 40 AND quality_score < 60 THEN 1 END) as fair,
                COUNT(CASE WHEN quality_score < 40 THEN 1 END) as poor
               FROM cases WHERE date(created_at) = ?""",
            (date_str,),
        ).fetchone()

        # 常用模型 Top-3
        model_rows = conn.execute(
            "SELECT model, COUNT(*) as cnt FROM cases WHERE date(created_at) = ? GROUP BY model ORDER BY cnt DESC LIMIT 3",
            (date_str,),
        ).fetchall()

        # 省钱统计
        saved_row = conn.execute(
            "SELECT SUM(cost) as saved FROM cases WHERE provider = 'ollama' AND date(created_at) = ?",
            (date_str,),
        ).fetchone()

        conn.close()

        # 模式挖掘
        patterns = self._miner.mine(min_samples=3)

        suggestions = self._generate_suggestions(patterns, quality_rows, row["total_cost"] or 0)

        self._reports += 1
        return ReviewReport(
            date=date_str,
            total_calls=row["total"] or 0,
            total_cost=round(row["total_cost"] or 0, 4),
            total_saved=round(saved_row["saved"] or 0, 4) if saved_row else 0,
            quality_distribution={
                "excellent": quality_rows["excellent"] if quality_rows else 0,
                "good": quality_rows["good"] if quality_rows else 0,
                "fair": quality_rows["fair"] if quality_rows else 0,
                "poor": quality_rows["poor"] if quality_rows else 0,
            },
            top_models=[(r["model"], r["cnt"]) for r in model_rows],
            patterns_found=patterns,
            suggestions=suggestions,
        )

    def _generate_suggestions(self, patterns, quality_rows, total_cost) -> list[str]:
        suggestions = []
        if quality_rows:
            vals = [quality_rows[k] for k in ("excellent", "good", "fair", "poor")]
            total = sum(vals)
            if total > 0:
                poor = quality_rows["poor"] or 0
                poor_rate = poor / total * 100
                if poor_rate > 30:
                    suggestions.append(f"低质量调用占比 {poor_rate:.0f}%，建议检查模型选择策略")
                if total_cost > 5:
                    suggestions.append(f"今日云端 API 花费 ${total_cost:.2f}，考虑将简单任务切换到本地模型")

        if patterns:
            top = patterns[0]
            suggestions.append(f"建议：{top.intent} 任务优先使用 {top.recommended_model}（{top.sample_count}次验证，质量 {top.confidence*100:.0f}%）")

        if not suggestions:
            suggestions.append("今日表现正常，无需特别优化")
        return suggestions
