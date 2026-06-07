"""案例检索器 — FTS5 全文搜索"""

import json
import sqlite3
from pathlib import Path

from .interfaces import ScribeSkill, ScribeMetrics, SearchResult
from .collector import _get_db


class CaseRetriever(ScribeSkill):
    name = "case-retriever"
    version = "1.0.0"
    description = "基于 SQLite FTS5 全文索引 + 标签匹配的案例检索"

    def __init__(self):
        self._searches = 0
        self._errors = 0

    async def health_check(self) -> bool:
        try:
            conn = _get_db()
            conn.execute("SELECT 1 FROM cases_fts LIMIT 1")
            conn.close()
            return True
        except Exception:
            return False

    def get_metrics(self) -> ScribeMetrics:
        return ScribeMetrics(
            skill_name=self.name,
            records_processed=self._searches,
            errors_count=self._errors,
        )

    def search(self, query: str, tags: list[str] | None = None, limit: int = 5) -> list[SearchResult]:
        """搜索相似案例，返回 Top-N"""
        try:
            conn = _get_db()
            results = []

            # 1. FTS5 全文搜索
            try:
                rows = conn.execute(
                    "SELECT rowid, rank FROM cases_fts WHERE cases_fts MATCH ? ORDER BY rank LIMIT ?",
                    (query, limit * 2),
                ).fetchall()
            except Exception:
                rows = []

            fts_scores = {r["rowid"]: r["rank"] for r in rows}

            # 2. 标签精确匹配
            tag_scores = {}
            if tags:
                for tag in tags:
                    tag_rows = conn.execute(
                        "SELECT id FROM cases WHERE tags LIKE ? LIMIT ?",
                        (f"%{tag}%", limit * 2),
                    ).fetchall()
                    for tr in tag_rows:
                        tag_scores[tr["id"]] = tag_scores.get(tr["id"], 0) + 1

            # 3. 合并候选
            all_ids = set(fts_scores.keys()) | set(tag_scores.keys())
            if not all_ids:
                conn.close()
                return []

            placeholders = ",".join("?" * len(all_ids))
            cases = conn.execute(
                f"""SELECT id, intent, user_input, response_content, provider, model,
                    quality_score, tags, summary, usage_count
                    FROM cases WHERE id IN ({placeholders})""",
                list(all_ids),
            ).fetchall()

            # 4. 加权排序
            for case in cases:
                fts_rel = 1.0 / (abs(fts_scores.get(case["id"], 999)) + 1)
                tag_match = tag_scores.get(case["id"], 0) / max(len(tags or [1]), 1)
                quality = (case["quality_score"] or 0) / 100.0
                usage = min(case["usage_count"] or 0, 100) / 100.0

                relevance = (
                    tag_match * 0.4
                    + fts_rel * 0.3
                    + quality * 0.2
                    + usage * 0.1
                )

                results.append(
                    SearchResult(
                        id=case["id"],
                        intent=case["intent"],
                        user_input=case["user_input"],
                        response_content=case["response_content"][:500],
                        provider=case["provider"],
                        model=case["model"],
                        quality_score=case["quality_score"] or 0,
                        tags=json.loads(case["tags"] or "[]"),
                        summary=case["summary"] or "",
                        relevance_score=round(relevance, 3),
                        usage_count=case["usage_count"] or 1,
                    )
                )

            results.sort(key=lambda r: r.relevance_score, reverse=True)

            # 5. 更新 usage_count
            for r in results[:limit]:
                conn.execute(
                    "UPDATE cases SET usage_count = usage_count + 1 WHERE id = ?",
                    (r.id,),
                )
            conn.commit()
            conn.close()

            self._searches += 1
            return results[:limit]

        except Exception as e:
            self._errors += 1
            raise RuntimeError(f"案例检索失败: {e}") from e

    def list_recent(self, limit: int = 20) -> list[dict]:
        """列出最近案例"""
        conn = _get_db()
        rows = conn.execute(
            "SELECT * FROM cases ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]
