"""能力中心 SQLite 持久化层"""

import json
import logging
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from .models import CapabilityDef, CapabilityCall, CapabilityHealthLog, CapabilityStats

logger = logging.getLogger("llm-router.capability.store")

DB_DIR = Path.home() / ".llm-router"
DB_PATH = DB_DIR / "capability.db"


def _get_db() -> sqlite3.Connection:
    """获取数据库连接（与 scribe/collector.py 相同的 _get_db 模式）"""
    DB_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def _init_schema():
    """初始化数据库表结构"""
    conn = _get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS capabilities (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL UNIQUE,
            display_name TEXT NOT NULL,
            capability_type TEXT NOT NULL,
            version TEXT NOT NULL,
            description TEXT DEFAULT '',
            deploy_type TEXT NOT NULL,
            endpoint_url TEXT NOT NULL,
            health_check_url TEXT DEFAULT '',
            health_check_interval INTEGER DEFAULT 30,
            resource_requirements TEXT DEFAULT '{}',
            deploy_config TEXT DEFAULT '{}',
            status TEXT DEFAULT 'offline',
            last_health_check_at TEXT,
            consecutive_failures INTEGER DEFAULT 0,
            model_name TEXT DEFAULT '',
            model_version TEXT DEFAULT '',
            owner TEXT DEFAULT '',
            docs_url TEXT DEFAULT '',
            created_at TEXT,
            updated_at TEXT
        );

        CREATE TABLE IF NOT EXISTS capability_calls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            capability_id TEXT NOT NULL,
            capability_name TEXT NOT NULL,
            capability_type TEXT NOT NULL,
            request_body TEXT NOT NULL,
            response_body TEXT,
            status_code INTEGER DEFAULT 0,
            error_message TEXT DEFAULT '',
            duration_ms INTEGER DEFAULT 0,
            input_size INTEGER DEFAULT 0,
            output_size INTEGER DEFAULT 0,
            cost REAL DEFAULT 0.0,
            caller TEXT DEFAULT '',
            source TEXT DEFAULT 'api',
            scribe_case_id INTEGER DEFAULT NULL,
            created_at TEXT,
            FOREIGN KEY(capability_id) REFERENCES capabilities(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS capability_health_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            capability_id TEXT NOT NULL,
            status TEXT NOT NULL,
            response_time_ms INTEGER DEFAULT 0,
            error_message TEXT DEFAULT '',
            detail TEXT DEFAULT '{}',
            checked_at TEXT,
            FOREIGN KEY(capability_id) REFERENCES capabilities(id) ON DELETE CASCADE
        );

        -- 索引
        CREATE INDEX IF NOT EXISTS idx_cap_calls_capability ON capability_calls(capability_id);
        CREATE INDEX IF NOT EXISTS idx_cap_calls_type ON capability_calls(capability_type);
        CREATE INDEX IF NOT EXISTS idx_cap_calls_created ON capability_calls(created_at);
        CREATE INDEX IF NOT EXISTS idx_cap_health_capability ON capability_health_logs(capability_id);
        CREATE INDEX IF NOT EXISTS idx_cap_health_checked ON capability_health_logs(checked_at);
    """)
    # 兼容性迁移：为旧表添加新列
    _migrate_schema(conn)
    conn.commit()
    conn.close()


def _migrate_schema(conn):
    """增量迁移：添加新字段（如果列不存在）"""
    migrations = [
        "ALTER TABLE capabilities ADD COLUMN deploy_config TEXT DEFAULT '{}'",
    ]
    for sql in migrations:
        try:
            conn.execute(sql)
        except sqlite3.OperationalError:
            pass  # 列已存在，忽略


class CapabilityStore:
    """能力中心持久化操作"""

    def __init__(self):
        _init_schema()

    # ========== 能力 CRUD ==========

    def create_capability(self, cap: CapabilityDef) -> CapabilityDef:
        """创建能力记录"""
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cap_id = cap.id or f"cap-{uuid.uuid4().hex[:8]}"
        conn = _get_db()
        try:
            conn.execute(
                """INSERT INTO capabilities
                   (id, name, display_name, capability_type, version, description,
                    deploy_type, endpoint_url, health_check_url, health_check_interval,
                    resource_requirements, deploy_config, status, model_name, model_version,
                    owner, docs_url, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    cap_id, cap.name, cap.display_name, cap.capability_type, cap.version,
                    cap.description, cap.deploy_type, cap.endpoint_url,
                    cap.health_check_url, cap.health_check_interval,
                    json.dumps(cap.resource_requirements, ensure_ascii=False),
                    json.dumps(cap.deploy_config, ensure_ascii=False),
                    cap.status, cap.model_name, cap.model_version,
                    cap.owner, cap.docs_url, now, now,
                ),
            )
            conn.commit()
            cap.id = cap_id
            cap.created_at = now
            cap.updated_at = now
            return cap
        except sqlite3.IntegrityError:
            raise ValueError(f"能力 '{cap.name}' 已存在")
        finally:
            conn.close()

    def get_capability(self, name: str) -> Optional[CapabilityDef]:
        """按名称获取能力"""
        conn = _get_db()
        row = conn.execute(
            "SELECT * FROM capabilities WHERE name = ?", (name,)
        ).fetchone()
        conn.close()
        if not row:
            return None
        return self._row_to_capability(row)

    def get_capability_by_id(self, cap_id: str) -> Optional[CapabilityDef]:
        """按ID获取能力"""
        conn = _get_db()
        row = conn.execute(
            "SELECT * FROM capabilities WHERE id = ?", (cap_id,)
        ).fetchone()
        conn.close()
        if not row:
            return None
        return self._row_to_capability(row)

    def list_capabilities(self) -> list[CapabilityDef]:
        """列出所有能力"""
        conn = _get_db()
        rows = conn.execute(
            "SELECT * FROM capabilities ORDER BY created_at DESC"
        ).fetchall()
        conn.close()
        return [self._row_to_capability(r) for r in rows]

    def update_capability(self, name: str, **kwargs) -> Optional[CapabilityDef]:
        """更新能力字段"""
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        allowed_fields = {
            "display_name", "capability_type", "version", "description",
            "deploy_type", "endpoint_url", "health_check_url", "health_check_interval",
            "resource_requirements", "deploy_config", "status", "last_health_check_at",
            "consecutive_failures", "model_name", "model_version",
            "owner", "docs_url",
        }
        updates = []
        params = []
        for k, v in kwargs.items():
            if k in allowed_fields:
                if k in ("resource_requirements", "deploy_config") and isinstance(v, dict):
                    v = json.dumps(v, ensure_ascii=False)
                updates.append(f"{k} = ?")
                params.append(v)
        if not updates:
            return self.get_capability(name)
        updates.append("updated_at = ?")
        params.append(now)
        params.append(name)
        conn = _get_db()
        conn.execute(
            f"UPDATE capabilities SET {', '.join(updates)} WHERE name = ?",
            params,
        )
        conn.commit()
        conn.close()
        return self.get_capability(name)

    def delete_capability(self, name: str) -> bool:
        """删除能力"""
        conn = _get_db()
        cursor = conn.execute("DELETE FROM capabilities WHERE name = ?", (name,))
        conn.commit()
        deleted = cursor.rowcount > 0
        conn.close()
        return deleted

    def upsert_capability(self, cap: CapabilityDef) -> CapabilityDef:
        """创建或更新能力"""
        existing = self.get_capability(cap.name)
        if existing:
            self.update_capability(
                cap.name,
                display_name=cap.display_name,
                capability_type=cap.capability_type,
                version=cap.version,
                description=cap.description,
                deploy_type=cap.deploy_type,
                endpoint_url=cap.endpoint_url,
                health_check_url=cap.health_check_url,
                health_check_interval=cap.health_check_interval,
                resource_requirements=cap.resource_requirements,
                deploy_config=cap.deploy_config,
                model_name=cap.model_name,
                model_version=cap.model_version,
                owner=cap.owner,
                docs_url=cap.docs_url,
            )
            return self.get_capability(cap.name)
        return self.create_capability(cap)

    # ========== 调用记录 ==========

    def record_call(self, call: CapabilityCall) -> int:
        """记录能力调用，返回记录ID"""
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn = _get_db()
        cursor = conn.execute(
            """INSERT INTO capability_calls
               (capability_id, capability_name, capability_type,
                request_body, response_body, status_code, error_message,
                duration_ms, input_size, output_size, cost,
                caller, source, scribe_case_id, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                call.capability_id, call.capability_name, call.capability_type,
                call.request_body, call.response_body, call.status_code,
                call.error_message, call.duration_ms, call.input_size,
                call.output_size, call.cost, call.caller, call.source,
                call.scribe_case_id, now,
            ),
        )
        conn.commit()
        call_id = cursor.lastrowid
        conn.close()
        return call_id

    def list_calls(self, capability_id: Optional[str] = None,
                   capability_name: Optional[str] = None,
                   limit: int = 50, offset: int = 0) -> list[CapabilityCall]:
        """查询调用记录"""
        conn = _get_db()
        conditions = []
        params = []
        if capability_id:
            conditions.append("capability_id = ?")
            params.append(capability_id)
        if capability_name:
            conditions.append("capability_name = ?")
            params.append(capability_name)
        where = ""
        if conditions:
            where = "WHERE " + " AND ".join(conditions)
        rows = conn.execute(
            f"SELECT * FROM capability_calls {where} ORDER BY id DESC LIMIT ? OFFSET ?",
            params + [limit, offset],
        ).fetchall()
        conn.close()
        return [self._row_to_call(r) for r in rows]

    def count_calls(self, capability_id: Optional[str] = None,
                    capability_name: Optional[str] = None) -> int:
        """统计调用记录数"""
        conn = _get_db()
        conditions = []
        params = []
        if capability_id:
            conditions.append("capability_id = ?")
            params.append(capability_id)
        if capability_name:
            conditions.append("capability_name = ?")
            params.append(capability_name)
        where = ""
        if conditions:
            where = "WHERE " + " AND ".join(conditions)
        row = conn.execute(
            f"SELECT COUNT(*) as cnt FROM capability_calls {where}", params
        ).fetchone()
        conn.close()
        return row["cnt"] or 0

    # ========== 健康日志 ==========

    def record_health_log(self, log: CapabilityHealthLog) -> int:
        """记录健康检查日志，返回记录ID"""
        conn = _get_db()
        cursor = conn.execute(
            """INSERT INTO capability_health_logs
               (capability_id, status, response_time_ms, error_message, detail, checked_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                log.capability_id, log.status, log.response_time_ms,
                log.error_message, log.detail, log.checked_at,
            ),
        )
        conn.commit()
        log_id = cursor.lastrowid
        conn.close()
        return log_id

    def get_recent_health_logs(self, capability_id: str, limit: int = 10) -> list[CapabilityHealthLog]:
        """获取最近健康检查记录"""
        conn = _get_db()
        rows = conn.execute(
            "SELECT * FROM capability_health_logs WHERE capability_id = ? ORDER BY id DESC LIMIT ?",
            (capability_id, limit),
        ).fetchall()
        conn.close()
        return [self._row_to_health_log(r) for r in rows]

    # ========== 统计 ==========

    def get_stats(self) -> CapabilityStats:
        """获取能力中心统计"""
        conn = _get_db()
        # 能力统计
        cap_count = conn.execute("SELECT COUNT(*) as cnt FROM capabilities").fetchone()
        online_count = conn.execute(
            "SELECT COUNT(*) as cnt FROM capabilities WHERE status = 'online'"
        ).fetchone()
        offline_count = conn.execute(
            "SELECT COUNT(*) as cnt FROM capabilities WHERE status = 'offline'"
        ).fetchone()
        error_count = conn.execute(
            "SELECT COUNT(*) as cnt FROM capabilities WHERE status = 'error'"
        ).fetchone()

        # 按类型分组
        type_rows = conn.execute(
            "SELECT capability_type, COUNT(*) as cnt FROM capabilities GROUP BY capability_type"
        ).fetchall()

        # 调用统计
        call_row = conn.execute(
            "SELECT COUNT(*) as total, COALESCE(SUM(cost), 0) as total_cost, "
            "COALESCE(AVG(duration_ms), 0) as avg_dur FROM capability_calls"
        ).fetchone()

        conn.close()

        return CapabilityStats(
            total_capabilities=cap_count["cnt"] or 0,
            online_count=online_count["cnt"] or 0,
            offline_count=offline_count["cnt"] or 0,
            error_count=error_count["cnt"] or 0,
            total_calls=call_row["total"] or 0,
            total_cost=round(call_row["total_cost"] or 0, 4),
            avg_duration_ms=round(call_row["avg_dur"] or 0, 1),
            by_type={r["capability_type"]: r["cnt"] for r in type_rows},
        )

    # ========== 辅助方法 ==========

    def _row_to_capability(self, row: sqlite3.Row) -> CapabilityDef:
        deploy_config_raw = row["deploy_config"] if "deploy_config" in row.keys() else "{}"
        return CapabilityDef(
            id=row["id"],
            name=row["name"],
            display_name=row["display_name"],
            capability_type=row["capability_type"],
            version=row["version"],
            description=row["description"] or "",
            deploy_type=row["deploy_type"],
            endpoint_url=row["endpoint_url"],
            health_check_url=row["health_check_url"] or "",
            health_check_interval=row["health_check_interval"] or 30,
            resource_requirements=json.loads(row["resource_requirements"]) if isinstance(row["resource_requirements"], str) else {},
            deploy_config=json.loads(deploy_config_raw) if isinstance(deploy_config_raw, str) else {},
            status=row["status"],
            last_health_check_at=row["last_health_check_at"] or "",
            consecutive_failures=row["consecutive_failures"] or 0,
            model_name=row["model_name"] or "",
            model_version=row["model_version"] or "",
            owner=row["owner"] or "",
            docs_url=row["docs_url"] or "",
            created_at=row["created_at"] or "",
            updated_at=row["updated_at"] or "",
        )

    def _row_to_call(self, row: sqlite3.Row) -> CapabilityCall:
        return CapabilityCall(
            id=row["id"],
            capability_id=row["capability_id"],
            capability_name=row["capability_name"],
            capability_type=row["capability_type"],
            request_body=row["request_body"],
            response_body=row["response_body"] or "",
            status_code=row["status_code"] or 0,
            error_message=row["error_message"] or "",
            duration_ms=row["duration_ms"] or 0,
            input_size=row["input_size"] or 0,
            output_size=row["output_size"] or 0,
            cost=row["cost"] or 0.0,
            caller=row["caller"] or "",
            source=row["source"] or "api",
            scribe_case_id=row["scribe_case_id"],
            created_at=row["created_at"] or "",
        )

    def _row_to_health_log(self, row: sqlite3.Row) -> CapabilityHealthLog:
        return CapabilityHealthLog(
            id=row["id"],
            capability_id=row["capability_id"],
            status=row["status"],
            response_time_ms=row["response_time_ms"] or 0,
            error_message=row["error_message"] or "",
            detail=row["detail"] or "{}",
            checked_at=row["checked_at"] or "",
        )
