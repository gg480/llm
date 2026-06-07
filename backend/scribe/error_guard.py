"""错误预防卫士 — 决策追踪 + 幻觉预警"""

import sqlite3
from datetime import datetime
from pathlib import Path
from .interfaces import ScribeSkill, ScribeMetrics
from .collector import _get_db


class ErrorGuard(ScribeSkill):
    name = "error-guard"
    version = "1.0.0"
    description = "追踪每次重大决策的假设→验证→结果，防止基于错误假设的代码投入"

    def __init__(self):
        self._init_schema()
        self._decisions = 0

    def _init_schema(self):
        conn = _get_db()
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS decision_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sprint TEXT NOT NULL,
                decision TEXT NOT NULL,
                assumption TEXT NOT NULL,
                verification_method TEXT,
                verification_result TEXT,
                was_correct BOOLEAN,
                effort_wasted_hours REAL DEFAULT 0,
                created_at TEXT DEFAULT (datetime('now','localtime'))
            );
            CREATE INDEX IF NOT EXISTS idx_decision_sprint ON decision_log(sprint);
        """)
        conn.commit()
        conn.close()

    async def health_check(self) -> bool:
        return True

    def get_metrics(self) -> ScribeMetrics:
        return ScribeMetrics(
            skill_name=self.name,
            records_processed=self._decisions,
        )

    def log_decision(
        self,
        sprint: str,
        decision: str,
        assumption: str,
        verification_method: str = "",
        verification_result: str = "",
    ) -> int:
        """记录一次决策，返回 id"""
        conn = _get_db()
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor = conn.execute(
            """INSERT INTO decision_log
               (sprint, decision, assumption, verification_method, verification_result, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (sprint, decision, assumption, verification_method, verification_result, now),
        )
        conn.commit()
        did = cursor.lastrowid
        conn.close()
        self._decisions += 1
        return did

    def verify_decision(self, decision_id: int, was_correct: bool, wasted_hours: float = 0) -> None:
        """事后验证一个决策是否正确"""
        conn = _get_db()
        conn.execute(
            "UPDATE decision_log SET was_correct = ?, effort_wasted_hours = ? WHERE id = ?",
            (was_correct, wasted_hours, decision_id),
        )
        conn.commit()
        conn.close()

    def get_sprint_accuracy(self, sprint: str) -> dict:
        """获取某 Sprint 的决策吻合率"""
        conn = _get_db()
        row = conn.execute(
            """SELECT COUNT(*) as total,
                      SUM(CASE WHEN was_correct = 1 THEN 1 ELSE 0 END) as correct,
                      SUM(CASE WHEN was_correct IS NULL THEN 1 ELSE 0 END) as unverified,
                      SUM(effort_wasted_hours) as total_wasted
               FROM decision_log WHERE sprint = ?""",
            (sprint,),
        ).fetchone()
        conn.close()

        total = row["total"] or 0
        correct = row["correct"] or 0
        unverified = row["unverified"] or 0
        verified_total = total - unverified

        return {
            "sprint": sprint,
            "total_decisions": total,
            "unverified_decisions": unverified,
            "verified_decisions": verified_total,
            "correct_decisions": correct,
            "accuracy": round(correct / verified_total * 100, 1) if verified_total > 0 else 0,
            "total_wasted_hours": round(row["total_wasted"] or 0, 1),
            "alert_level": self._alert_level(total, unverified, verified_total, correct),
        }

    def _alert_level(self, total: int, unverified: int, verified: int, correct: int) -> str:
        if total == 0:
            return "green"
        if unverified > total * 0.5:
            return "orange"
        if verified == 0:
            return "yellow"
        accuracy = correct / verified * 100
        if accuracy >= 90:
            return "green"
        elif accuracy >= 70:
            return "yellow"
        else:
            return "red"

    def get_unverified_decisions(self) -> list[dict]:
        """获取所有未验证的决策"""
        conn = _get_db()
        rows = conn.execute(
            "SELECT * FROM decision_log WHERE verification_result IS NULL OR verification_result = '' ORDER BY created_at DESC"
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]
