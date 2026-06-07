"""模式挖掘器 — 从案例库中自动发现模式"""

import json
from .interfaces import ScribeSkill, ScribeMetrics, Pattern
from .collector import _get_db


class PatternMiner(ScribeSkill):
    name = "pattern-miner"
    version = "1.0.0"
    description = "统计案例库，自动发现'什么任务用什么模型效果好'的模式"

    def __init__(self):
        self._mined = 0

    async def health_check(self) -> bool:
        try:
            conn = _get_db()
            conn.execute("SELECT COUNT(*) FROM cases")
            conn.close()
            return True
        except Exception:
            return False

    def get_metrics(self) -> ScribeMetrics:
        return ScribeMetrics(
            skill_name=self.name,
            records_processed=self._mined,
        )

    def mine(self, min_samples: int = 10) -> list[Pattern]:
        """挖掘模式：同一 intent + model 组合至少 min_samples 条数据才输出"""
        conn = _get_db()
        rows = conn.execute(
            """SELECT intent, model,
                   COUNT(*) as cnt,
                   AVG(quality_score) as avg_q,
                   AVG(latency_ms) as avg_latency,
                   AVG(cost) as avg_cost
            FROM cases
            WHERE quality_score > 0
            GROUP BY intent, model
            HAVING cnt >= ?
            ORDER BY avg_q DESC""",
            (min_samples,),
        ).fetchall()
        conn.close()

        patterns = []
        for row in rows:
            patterns.append(
                Pattern(
                    name=f"{row['intent']}→{row['model']}",
                    intent=row["intent"],
                    description=f"avg_quality={row['avg_q']:.0f} avg_latency={row['avg_latency']:.0f}ms avg_cost=${row['avg_cost']:.4f}",
                    recommended_model=row["model"],
                    confidence=min(row["avg_q"] / 100.0, 1.0),
                    sample_count=row["cnt"],
                )
            )
        self._mined = len(patterns)
        return patterns

    def get_model_ranking(self, intent: str | None = None, limit: int = 10) -> list[dict]:
        """获取指定意图的模型排名"""
        conn = _get_db()
        if intent:
            rows = conn.execute(
                """SELECT model, COUNT(*) as calls, AVG(quality_score) as score
                   FROM cases WHERE intent = ? AND quality_score > 0
                   GROUP BY model ORDER BY score DESC LIMIT ?""",
                (intent, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT model, COUNT(*) as calls, AVG(quality_score) as score
                   FROM cases WHERE quality_score > 0
                   GROUP BY model ORDER BY score DESC LIMIT ?""",
                (limit,),
            ).fetchall()
        conn.close()
        return [{"model": r["model"], "calls": r["calls"], "avg_score": round(r["score"] or 0, 1)} for r in rows]
