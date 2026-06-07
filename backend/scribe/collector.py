"""案例采集器 — 数据入口

支持本地模型后台自动标签提取（不阻塞主流程）。
"""

import asyncio
import json
import logging
import sqlite3
from pathlib import Path
from datetime import datetime
from typing import Optional

from .interfaces import ScribeSkill, ScribeMetrics, CaseRecord

logger = logging.getLogger("llm-router.collector")


DB_DIR = Path.home() / ".llm-router"
DB_PATH = DB_DIR / "scribe.db"


def _get_db() -> sqlite3.Connection:
    DB_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def _init_schema():
    conn = _get_db()
    # 主表（含 summary 字段）
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS cases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            intent TEXT NOT NULL,
            user_input TEXT NOT NULL,
            response_content TEXT NOT NULL,
            provider TEXT DEFAULT '',
            model TEXT DEFAULT '',
            input_tokens INTEGER DEFAULT 0,
            output_tokens INTEGER DEFAULT 0,
            cost REAL DEFAULT 0.0,
            latency_ms INTEGER DEFAULT 0,
            quality_score REAL DEFAULT 0,
            tags TEXT DEFAULT '[]',
            summary TEXT DEFAULT '',
            source TEXT DEFAULT 'manual',
            usage_count INTEGER DEFAULT 1,
            created_at TEXT DEFAULT (datetime('now','localtime')),
            updated_at TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE INDEX IF NOT EXISTS idx_cases_intent ON cases(intent);
        CREATE INDEX IF NOT EXISTS idx_cases_quality ON cases(quality_score DESC);
        CREATE INDEX IF NOT EXISTS idx_cases_created ON cases(created_at DESC);

        CREATE VIRTUAL TABLE IF NOT EXISTS cases_fts USING fts5(
            user_input, response_content, tags,
            content='cases', content_rowid='id'
        );

        CREATE TRIGGER IF NOT EXISTS cases_ai AFTER INSERT ON cases BEGIN
            INSERT INTO cases_fts(rowid, user_input, response_content, tags)
            VALUES (new.id, new.user_input, new.response_content, new.tags);
        END;

        CREATE TRIGGER IF NOT EXISTS cases_ad AFTER DELETE ON cases BEGIN
            INSERT INTO cases_fts(cases_fts, rowid, user_input, response_content, tags)
            VALUES ('delete', old.id, old.user_input, old.response_content, old.tags);
        END;

        CREATE TRIGGER IF NOT EXISTS cases_au AFTER UPDATE ON cases BEGIN
            INSERT INTO cases_fts(cases_fts, rowid, user_input, response_content, tags)
            VALUES ('delete', old.id, old.user_input, old.response_content, old.tags);
            INSERT INTO cases_fts(rowid, user_input, response_content, tags)
            VALUES (new.id, new.user_input, new.response_content, new.tags);
        END;
    """)
    conn.commit()
    # 兼容已有数据库：summary 列不存在则添加
    try:
        conn.execute("ALTER TABLE cases ADD COLUMN summary TEXT DEFAULT ''")
        conn.commit()
    except sqlite3.OperationalError:
        pass  # 列已存在
    conn.close()


class CaseCollector(ScribeSkill):
    name = "case-collector"
    version = "1.0.0"
    description = "从手动上报和 LiteLLM 日志采集 LLM 调用记录"

    def __init__(self):
        _init_schema()
        self._processed = 0
        self._errors = 0
        self._last_run: str = ""
        self._worker: Optional["LocalWorker"] = None

    def set_worker(self, worker: "LocalWorker") -> None:
        """注入 LocalWorker 实例，用于后台自动标签提取"""
        self._worker = worker

    async def enrich_case(self, case_id: int, user_input: str, response_content: str) -> None:
        """后台自动提取标签和摘要注入案例（不阻塞主流程）"""
        if not self._worker:
            return
        try:
            # 标签提取
            tags = await self._worker.extract_tags(
                f"用户: {user_input}\n响应: {response_content}"
            )
            if tags:
                self._update_tags(case_id, tags)
                logger.debug("案例 #%d 自动标签: %s", case_id, tags)

            # 摘要生成（结构化的技术摘要，非自由摘要）
            summary = await self._worker.summarize(
                f"用户: {user_input[:200]}\nAI: {response_content[:200]}", max_chars=80
            )
            if summary:
                self._update_summary(case_id, summary)
                logger.debug("案例 #%d 自动摘要: %s", case_id, summary)
        except Exception:
            logger.debug("案例 #%d 增强失败（不阻塞）", case_id, exc_info=True)

    def _update_summary(self, case_id: int, summary: str) -> None:
        """更新案例摘要"""
        try:
            conn = _get_db()
            conn.execute(
                "UPDATE cases SET summary = ?, updated_at = datetime('now','localtime') WHERE id = ?",
                (summary, case_id),
            )
            conn.commit()
            conn.close()
        except Exception:
            pass

    def _update_tags(self, case_id: int, tags: list[str]) -> None:
        """更新案例标签到数据库"""
        try:
            conn = _get_db()
            conn.execute(
                "UPDATE cases SET tags = json(?), updated_at = datetime('now','localtime') WHERE id = ?",
                (json.dumps(tags, ensure_ascii=False), case_id),
            )
            conn.commit()
            conn.close()
        except Exception:
            pass

    async def health_check(self) -> bool:
        try:
            conn = _get_db()
            conn.execute("SELECT 1 FROM cases LIMIT 1")
            conn.close()
            return True
        except Exception:
            return False

    def get_metrics(self) -> ScribeMetrics:
        return ScribeMetrics(
            skill_name=self.name,
            records_processed=self._processed,
            errors_count=self._errors,
            last_run_at=self._last_run,
        )

    def record(self, case: CaseRecord) -> int:
        """手动上报一条调用记录，返回新记录的 id"""
        try:
            conn = _get_db()
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cursor = conn.execute(
                """INSERT INTO cases
                   (intent, user_input, response_content, provider, model,
                    input_tokens, output_tokens, cost, latency_ms,
                    quality_score, tags, source, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    case.intent, case.user_input, case.response_content,
                    case.provider, case.model,
                    case.input_tokens, case.output_tokens, case.cost,
                    case.latency_ms, case.quality_score,
                    json.dumps(case.tags, ensure_ascii=False),
                    case.source, now, now,
                ),
            )
            conn.commit()
            case_id = cursor.lastrowid
            conn.close()
            self._processed += 1
            self._last_run = now
            return case_id
        except Exception as e:
            self._errors += 1
            raise RuntimeError(f"案例记录失败: {e}") from e

    def delete(self, case_id: int) -> bool:
        """删除低质量案例"""
        conn = _get_db()
        cursor = conn.execute("DELETE FROM cases WHERE id = ?", (case_id,))
        conn.commit()
        deleted = cursor.rowcount > 0
        conn.close()
        return deleted

    def count(self) -> int:
        """快速返回案例总数，用于阈值检查"""
        conn = _get_db()
        row = conn.execute("SELECT COUNT(*) as cnt FROM cases").fetchone()
        conn.close()
        return row["cnt"] or 0

    def get_stats(self) -> dict:
        """获取案例库统计"""
        conn = _get_db()
        row = conn.execute(
            "SELECT COUNT(*) as total, AVG(quality_score) as avg_quality, SUM(cost) as total_cost FROM cases"
        ).fetchone()
        conn.close()
        return {
            "total_cases": row["total"] or 0,
            "avg_quality_score": round(row["avg_quality"] or 0, 1),
            "total_cost": round(row["total_cost"] or 0, 4),
        }

    def get_recent(self, tags: list[str] | None = None, limit: int = 10) -> list:
        """返回最近案例（不依赖 FTS5），用于空搜索时的默认展示"""
        from .interfaces import SearchResult
        conn = _get_db()
        if tags:
            conditions = " OR ".join("tags LIKE ?" for _ in tags)
            params = [f"%{t}%" for t in tags]
            rows = conn.execute(
                f"SELECT id, intent, user_input, response_content, provider, model, quality_score, tags, summary, usage_count FROM cases WHERE {conditions} ORDER BY id DESC LIMIT ?",
                params + [limit],
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT id, intent, user_input, response_content, provider, model, quality_score, tags, summary, usage_count FROM cases ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        conn.close()
        return [
            SearchResult(
                id=r["id"], intent=r["intent"] or "",
                user_input=r["user_input"] or "",
                response_content=(r["response_content"] or "")[:500],
                provider=r["provider"] or "",
                model=r["model"] or "",
                quality_score=r["quality_score"] or 0,
                tags=json.loads(r["tags"]) if isinstance(r["tags"], str) else (r["tags"] or []),
                summary=r["summary"] or "",
                relevance_score=1.0,
                usage_count=r["usage_count"] or 0,
            )
            for r in rows
        ]
