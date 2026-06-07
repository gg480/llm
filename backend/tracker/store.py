import sqlite3
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


SCHEMA = """
CREATE TABLE IF NOT EXISTS calls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    task_id TEXT NOT NULL,
    task_name TEXT NOT NULL,
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    input_tokens INTEGER DEFAULT 0,
    output_tokens INTEGER DEFAULT 0,
    cost REAL DEFAULT 0.0,
    latency_ms REAL DEFAULT 0.0,
    first_token_ms REAL DEFAULT 0.0,
    error TEXT,
    status TEXT DEFAULT 'success'
);

CREATE TABLE IF NOT EXISTS cost_summary (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    provider TEXT NOT NULL,
    total_cost REAL DEFAULT 0.0,
    total_calls INTEGER DEFAULT 0,
    total_input_tokens INTEGER DEFAULT 0,
    total_output_tokens INTEGER DEFAULT 0
);
"""


class CallStore:
    def __init__(self, db_path: str = "~/.llm-router/calls.db"):
        expanded = os.path.expanduser(db_path)
        parent = Path(expanded).parent
        parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(expanded, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self):
        self.conn.executescript(SCHEMA)
        # 迁移：为已有表添加新列
        cursor = self.conn.execute("PRAGMA table_info(calls)")
        columns = {row[1] for row in cursor.fetchall()}
        if "first_token_ms" not in columns:
            self.conn.execute("ALTER TABLE calls ADD COLUMN first_token_ms REAL DEFAULT 0.0")
            self.conn.commit()

    def record_call(
        self,
        task_id: str,
        task_name: str,
        provider: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
        cost: float,
        latency_ms: float,
        error: Optional[str] = None,
        first_token_ms: float = 0.0,
    ):
        now = datetime.now(timezone.utc).isoformat()
        status = "error" if error else "success"
        self.conn.execute(
            """INSERT INTO calls
               (timestamp, task_id, task_name, provider, model,
                input_tokens, output_tokens, cost, latency_ms, first_token_ms, error, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (now, task_id, task_name, provider, model,
             input_tokens, output_tokens, cost, latency_ms, first_token_ms, error, status),
        )
        self.conn.commit()

    def get_recent_calls(self, limit: int = 20) -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM calls ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]

    def get_cost_by_provider(self) -> list[dict]:
        rows = self.conn.execute(
            "SELECT provider, SUM(cost) as total, COUNT(*) as calls "
            "FROM calls GROUP BY provider ORDER BY total DESC"
        ).fetchall()
        return [dict(r) for r in rows]

    def get_cost_by_date(self, days: int = 7) -> list[dict]:
        rows = self.conn.execute(
            "SELECT DATE(timestamp) as date, SUM(cost) as total "
            "FROM calls WHERE timestamp >= datetime('now', ? || ' days') "
            "GROUP BY date ORDER BY date",
            (f"-{days}",),
        ).fetchall()
        return [dict(r) for r in rows]

    def close(self):
        self.conn.close()
