"""MIP 数据持久化层 — SQLite 存储

使用独立的 mip.db（~/.llm-router/mip.db），不与 scribe.db 混用。
"""

import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from .models import (
    MIPEvent,
    MIPErrorPattern,
    MIPInvocation,
    MIPProject,
    MIPProjectCreate,
    MIPProjectUpdate,
    MIPScanResult,
)

# 当前 UTC 时间字符串
def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

# 生成短 ID
def _short_id() -> str:
    return "mip-" + uuid.uuid4().hex[:8]

SCHEMA = """
CREATE TABLE IF NOT EXISTS mip_projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT DEFAULT '',
    project_path TEXT NOT NULL UNIQUE,
    start_command TEXT DEFAULT '',
    port INTEGER,
    secondary_ports TEXT DEFAULT '[]',
    auto_detected INTEGER DEFAULT 0,
    health_check_url TEXT DEFAULT '',
    fingerprint TEXT DEFAULT '',
    understood INTEGER DEFAULT 0,
    last_call_time TEXT,
    created_at TEXT,
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS mip_invocations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_path TEXT NOT NULL,
    project_name TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'manual',
    intent TEXT DEFAULT '',
    call_time TEXT,
    duration_ms INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS mip_error_patterns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id TEXT NOT NULL,
    error_signature TEXT NOT NULL,
    count INTEGER DEFAULT 1,
    first_seen TEXT,
    last_seen TEXT,
    sample_messages TEXT DEFAULT '[]',
    status TEXT DEFAULT 'active',
    FOREIGN KEY(project_id) REFERENCES mip_projects(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS mip_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    detail TEXT DEFAULT '{}',
    created_at TEXT,
    FOREIGN KEY(project_id) REFERENCES mip_projects(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_mip_invocations_path ON mip_invocations(project_path);
CREATE INDEX IF NOT EXISTS idx_mip_errors_project ON mip_error_patterns(project_id);
CREATE INDEX IF NOT EXISTS idx_mip_events_project ON mip_events(project_id);
CREATE INDEX IF NOT EXISTS idx_mip_events_type ON mip_events(event_type);
CREATE INDEX IF NOT EXISTS idx_mip_events_time ON mip_events(created_at);
"""


class MIPStore:
    """MIP 数据持久化层"""

    def __init__(self, db_path: str = "~/.llm-router/mip.db"):
        expanded = os.path.expanduser(db_path)
        Path(expanded).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(expanded, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self):
        self.conn.executescript(SCHEMA)

    # ── 辅助 ──

    def _row_to_project(self, row: sqlite3.Row) -> MIPProject:
        return MIPProject(
            id=row["id"],
            name=row["name"],
            description=row["description"],
            project_path=row["project_path"],
            start_command=row["start_command"],
            port=row["port"],
            secondary_ports=json.loads(row["secondary_ports"] or "[]"),
            auto_detected=bool(row["auto_detected"]),
            health_check_url=row["health_check_url"] or "",
            fingerprint=row["fingerprint"] or "",
            understood=bool(row["understood"]),
            last_call_time=row["last_call_time"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    # ── 项目 CRUD ──

    def list_projects(self) -> list[MIPProject]:
        rows = self.conn.execute(
            "SELECT * FROM mip_projects ORDER BY name"
        ).fetchall()
        return [self._row_to_project(r) for r in rows]

    def get_project(self, project_id: str) -> Optional[MIPProject]:
        row = self.conn.execute(
            "SELECT * FROM mip_projects WHERE id = ?", (project_id,)
        ).fetchone()
        return self._row_to_project(row) if row else None

    def get_project_by_path(self, project_path: str) -> Optional[MIPProject]:
        row = self.conn.execute(
            "SELECT * FROM mip_projects WHERE project_path = ?", (project_path,)
        ).fetchone()
        return self._row_to_project(row) if row else None

    def create_project(self, data: MIPProjectCreate) -> MIPProject:
        now = _now()
        project_id = _short_id()
        self.conn.execute(
            """INSERT INTO mip_projects
               (id, name, description, project_path, start_command, port,
                secondary_ports, auto_detected, health_check_url, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                project_id, data.name, data.description, data.project_path,
                data.start_command, data.port,
                json.dumps(data.secondary_ports),
                0, data.health_check_url, now, now,
            ),
        )
        self.conn.commit()
        return self.get_project(project_id)

    def update_project(self, project_id: str, data: MIPProjectUpdate) -> Optional[MIPProject]:
        existing = self.get_project(project_id)
        if not existing:
            return None
        updates = {}
        for field in ("name", "description", "start_command",
                       "health_check_url", "fingerprint"):
            val = getattr(data, field, None)
            if val is not None:
                updates[field] = val
        if data.port is not None:
            updates["port"] = data.port
        if data.secondary_ports is not None:
            updates["secondary_ports"] = json.dumps(data.secondary_ports)
        if not updates:
            return existing
        updates["updated_at"] = _now()
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        values = list(updates.values()) + [project_id]
        self.conn.execute(
            f"UPDATE mip_projects SET {set_clause} WHERE id = ?", values
        )
        self.conn.commit()
        return self.get_project(project_id)

    def delete_project(self, project_id: str) -> bool:
        cur = self.conn.execute("DELETE FROM mip_projects WHERE id = ?", (project_id,))
        self.conn.commit()
        return cur.rowcount > 0

    def delete_project_by_path(self, project_path: str) -> bool:
        cur = self.conn.execute(
            "DELETE FROM mip_projects WHERE project_path = ?", (project_path,)
        )
        self.conn.commit()
        return cur.rowcount > 0

    # ── 调用映射 ──

    def record_invocation(self, project_path: str, project_name: str,
                          source: str = "manual", intent: str = "") -> int:
        now = _now()
        cur = self.conn.execute(
            "INSERT INTO mip_invocations (project_path, project_name, source, intent, call_time) "
            "VALUES (?, ?, ?, ?, ?)",
            (project_path, project_name, source, intent, now),
        )
        # 同时更新项目的 last_call_time
        self.conn.execute(
            "UPDATE mip_projects SET last_call_time = ?, updated_at = ? WHERE project_path = ?",
            (now, now, project_path),
        )
        self.conn.commit()
        return cur.lastrowid

    def list_invocations(self, project_path: Optional[str] = None,
                         limit: int = 50) -> list[MIPInvocation]:
        if project_path:
            rows = self.conn.execute(
                "SELECT * FROM mip_invocations WHERE project_path = ? "
                "ORDER BY call_time DESC LIMIT ?",
                (project_path, limit),
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM mip_invocations ORDER BY call_time DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            MIPInvocation(
                id=r["id"], project_path=r["project_path"],
                project_name=r["project_name"], source=r["source"],
                intent=r["intent"], call_time=r["call_time"],
                duration_ms=r["duration_ms"],
            )
            for r in rows
        ]

    # ── 错误模式 ──

    def find_error_pattern(self, project_id: str, signature: str) -> Optional[dict]:
        row = self.conn.execute(
            "SELECT * FROM mip_error_patterns WHERE project_id = ? AND error_signature = ?",
            (project_id, signature),
        ).fetchone()
        return dict(row) if row else None

    def increment_error(self, pattern_id: int, sample_message: str):
        row = self.conn.execute(
            "SELECT sample_messages, count FROM mip_error_patterns WHERE id = ?",
            (pattern_id,),
        ).fetchone()
        samples = json.loads(row["sample_messages"] or "[]")
        samples.append(sample_message)
        if len(samples) > 10:
            samples = samples[-10:]
        now = _now()
        self.conn.execute(
            "UPDATE mip_error_patterns SET count = ?, last_seen = ?, sample_messages = ? WHERE id = ?",
            (row["count"] + 1, now, json.dumps(samples), pattern_id),
        )
        self.conn.commit()

    def create_error_pattern(self, project_id: str, signature: str,
                              sample_message: str) -> int:
        now = _now()
        cur = self.conn.execute(
            "INSERT INTO mip_error_patterns (project_id, error_signature, count, "
            "first_seen, last_seen, sample_messages) VALUES (?, ?, 1, ?, ?, ?)",
            (project_id, signature, now, now, json.dumps([sample_message])),
        )
        self.conn.commit()
        return cur.lastrowid

    def list_errors(self, project_id: Optional[str] = None,
                    status: Optional[str] = None) -> list[MIPErrorPattern]:
        clauses = []
        params = []
        if project_id:
            clauses.append("project_id = ?")
            params.append(project_id)
        if status:
            clauses.append("status = ?")
            params.append(status)
        where = "WHERE " + " AND ".join(clauses) if clauses else ""
        rows = self.conn.execute(
            f"SELECT * FROM mip_error_patterns {where} ORDER BY count DESC", params
        ).fetchall()
        return [
            MIPErrorPattern(
                id=r["id"], project_id=r["project_id"],
                error_signature=r["error_signature"], count=r["count"],
                first_seen=r["first_seen"], last_seen=r["last_seen"],
                sample_messages=json.loads(r["sample_messages"] or "[]"),
                status=r["status"],
            )
            for r in rows
        ]

    def resolve_error(self, error_id: int) -> bool:
        cur = self.conn.execute(
            "UPDATE mip_error_patterns SET status = 'resolved' WHERE id = ?",
            (error_id,),
        )
        self.conn.commit()
        return cur.rowcount > 0

    # ── 事件日志 ──

    def record_event(self, project_id: str, event_type: str,
                     detail: Optional[dict] = None) -> int:
        now = _now()
        cur = self.conn.execute(
            "INSERT INTO mip_events (project_id, event_type, detail, created_at) "
            "VALUES (?, ?, ?, ?)",
            (project_id, event_type, json.dumps(detail or {}), now),
        )
        self.conn.commit()
        return cur.lastrowid

    def list_events(self, project_id: Optional[str] = None,
                    event_type: Optional[str] = None,
                    limit: int = 50) -> list[MIPEvent]:
        clauses = []
        params = []
        if project_id:
            clauses.append("project_id = ?")
            params.append(project_id)
        if event_type:
            clauses.append("event_type = ?")
            params.append(event_type)
        where = "WHERE " + " AND ".join(clauses) if clauses else ""
        rows = self.conn.execute(
            f"SELECT * FROM mip_events {where} ORDER BY created_at DESC LIMIT ?",
            params + [limit],
        ).fetchall()
        return [
            MIPEvent(
                id=r["id"], project_id=r["project_id"],
                event_type=r["event_type"], detail=r["detail"],
                created_at=r["created_at"],
            )
            for r in rows
        ]

    # ── 跨系统关联 ──

    def get_llm_link(self, project_path: str) -> Optional[dict]:
        """查询项目路径关联的 LLM project_id（跨系统穿透用）"""
        row = self.conn.execute(
            "SELECT id, name FROM mip_projects WHERE project_path = ?",
            (project_path,),
        ).fetchone()
        if row:
            return {"llm_project_id": row["id"], "name": row["name"]}
        return None

    # ── 扫描管理 ──

    def get_all_fingerprints(self) -> dict[str, str]:
        """获取所有项目的指纹字典 {project_path: fingerprint}"""
        rows = self.conn.execute(
            "SELECT project_path, fingerprint FROM mip_projects"
        ).fetchall()
        return {r["project_path"]: r["fingerprint"] for r in rows if r["fingerprint"]}

    def upsert_scanned_project(self, data: MIPProjectCreate,
                                fingerprint: str) -> MIPProject:
        """扫描时创建或更新项目"""
        existing = self.get_project_by_path(data.project_path)
        if existing:
            return self.update_project(existing.id, MIPProjectUpdate(
                name=data.name,
                description=data.description or existing.description,
                start_command=data.start_command or existing.start_command,
                port=data.port or existing.port,
                secondary_ports=data.secondary_ports or [],
                health_check_url=data.health_check_url or existing.health_check_url,
            ))
        now = _now()
        project_id = _short_id()
        self.conn.execute(
            """INSERT INTO mip_projects
               (id, name, description, project_path, start_command, port,
                secondary_ports, auto_detected, health_check_url, fingerprint,
                created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                project_id, data.name, data.description, data.project_path,
                data.start_command, data.port,
                json.dumps(data.secondary_ports),
                1, data.health_check_url, fingerprint, now, now,
            ),
        )
        self.conn.commit()
        return self.get_project(project_id)

    def close(self):
        self.conn.close()
