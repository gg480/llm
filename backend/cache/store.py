"""SQLite 缓存存储 — Prompt 缓存持久化层

使用 ~/.llm-router/cache.db 存储缓存条目。
提供 get/set/delete/stats 基本操作。
"""
import json
import os
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


CACHE_DB_PATH = os.path.expanduser("~/.llm-router/cache.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS prompt_cache (
    key TEXT PRIMARY KEY,
    response_json TEXT NOT NULL,
    model TEXT NOT NULL,
    created_at REAL NOT NULL,
    ttl_seconds INTEGER DEFAULT 3600,
    access_count INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_prompt_cache_model ON prompt_cache(model);
CREATE INDEX IF NOT EXISTS idx_prompt_cache_created ON prompt_cache(created_at);
"""


@dataclass
class CacheEntry:
    """缓存条目结构"""
    key: str
    response_json: str
    model: str
    created_at: float
    ttl_seconds: int = 3600
    access_count: int = 0


class CacheStore:
    """SQLite 缓存存储层

    线程安全、自动建表、惰性初始化。
    """

    def __init__(self, db_path: str = CACHE_DB_PATH):
        parent = Path(db_path).parent
        parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self._init_db()

    def _init_db(self):
        self.conn.executescript(SCHEMA)

    def get(self, key: str) -> Optional[CacheEntry]:
        """按 key 查询缓存条目，同时更新访问计数"""
        row = self.conn.execute(
            "SELECT * FROM prompt_cache WHERE key = ?",
            (key,),
        ).fetchone()
        if row is None:
            return None
        # 更新访问计数
        self.conn.execute(
            "UPDATE prompt_cache SET access_count = access_count + 1 WHERE key = ?",
            (key,),
        )
        self.conn.commit()
        return CacheEntry(
            key=row["key"],
            response_json=row["response_json"],
            model=row["model"],
            created_at=row["created_at"],
            ttl_seconds=row["ttl_seconds"],
            access_count=row["access_count"] + 1,
        )

    def set(self, key: str, response_json: str, model: str, ttl: int = 3600):
        """设置缓存条目（INSERT OR REPLACE）"""
        now = time.time()
        self.conn.execute(
            """INSERT OR REPLACE INTO prompt_cache
               (key, response_json, model, created_at, ttl_seconds, access_count)
               VALUES (?, ?, ?, ?, ?, 0)""",
            (key, response_json, model, now, ttl),
        )
        self.conn.commit()

    def delete(self, key: str) -> bool:
        """删除指定缓存条目，返回是否删除成功"""
        cursor = self.conn.execute("DELETE FROM prompt_cache WHERE key = ?", (key,))
        self.conn.commit()
        return cursor.rowcount > 0

    def delete_expired(self) -> int:
        """删除所有过期条目，返回删除数量"""
        now = time.time()
        cursor = self.conn.execute(
            "DELETE FROM prompt_cache WHERE (created_at + ttl_seconds) < ?",
            (now,),
        )
        self.conn.commit()
        return cursor.rowcount

    def stats(self) -> dict:
        """返回缓存统计信息"""
        total = self.conn.execute("SELECT COUNT(*) as c FROM prompt_cache").fetchone()["c"]
        expired = self.conn.execute(
            "SELECT COUNT(*) as c FROM prompt_cache WHERE (created_at + ttl_seconds) < ?",
            (time.time(),),
        ).fetchone()["c"]
        total_access = self.conn.execute(
            "SELECT COALESCE(SUM(access_count), 0) as c FROM prompt_cache"
        ).fetchone()["c"]
        return {
            "total_entries": total,
            "expired_entries": expired,
            "total_access_count": total_access,
        }

    def clear(self):
        """清空所有缓存"""
        self.conn.execute("DELETE FROM prompt_cache")
        self.conn.commit()

    def close(self):
        """关闭数据库连接"""
        self.conn.close()
