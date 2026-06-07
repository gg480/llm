import json
import uuid
import sqlite3
from datetime import datetime
from typing import Optional

from ..scribe.collector import _get_db


def _init_project_schema():
    conn = _get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS projects (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT DEFAULT '',
            status TEXT DEFAULT 'active',
            baseline_version TEXT DEFAULT '',
            data_source TEXT DEFAULT 'autorunning_scribe',
            created_at TEXT,
            updated_at TEXT
        );

        CREATE TABLE IF NOT EXISTS baselines (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL,
            version TEXT,
            snapshot TEXT,
            created_at TEXT,
            FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS sessions (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL,
            started_at TEXT,
            ended_at TEXT DEFAULT '',
            total_prompts INTEGER DEFAULT 0,
            status TEXT DEFAULT 'active',
            FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS prompts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            sequence INTEGER NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            model TEXT DEFAULT '',
            intent TEXT DEFAULT '',
            decision_source TEXT DEFAULT '',
            input_tokens INTEGER DEFAULT 0,
            output_tokens INTEGER DEFAULT 0,
            latency_ms INTEGER DEFAULT 0,
            has_tool_calls INTEGER DEFAULT 0,
            created_at TEXT,
            FOREIGN KEY(session_id) REFERENCES sessions(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS file_changes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            prompt_id INTEGER NOT NULL,
            file_path TEXT NOT NULL,
            change_type TEXT NOT NULL,
            diff_summary TEXT DEFAULT '',
            created_at TEXT,
            FOREIGN KEY(prompt_id) REFERENCES prompts(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS lifeline_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id TEXT NOT NULL,
            session_id TEXT DEFAULT '',
            prompt_id INTEGER DEFAULT NULL,
            event_type TEXT NOT NULL,
            description TEXT NOT NULL,
            detail TEXT DEFAULT '{}',
            source TEXT DEFAULT 'manual',
            timestamp TEXT,
            FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_baselines_project ON baselines(project_id);
        CREATE INDEX IF NOT EXISTS idx_sessions_project ON sessions(project_id);
        CREATE INDEX IF NOT EXISTS idx_prompts_session ON prompts(session_id);
        CREATE INDEX IF NOT EXISTS idx_file_changes_prompt ON file_changes(prompt_id);
        CREATE INDEX IF NOT EXISTS idx_lifeline_events_project ON lifeline_events(project_id);
        CREATE INDEX IF NOT EXISTS idx_lifeline_events_type ON lifeline_events(event_type);

        -- instructions 表
        CREATE TABLE IF NOT EXISTS instructions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id TEXT NOT NULL,
            session_id TEXT NOT NULL,
            sequence INTEGER NOT NULL,
            summary TEXT NOT NULL,
            full_input TEXT NOT NULL DEFAULT '',
            prompt_count INTEGER DEFAULT 0,
            file_change_count INTEGER DEFAULT 0,
            before_state TEXT DEFAULT '{}',
            after_state TEXT DEFAULT '{}',
            state_diff TEXT DEFAULT '{}',
            phase_id INTEGER DEFAULT NULL,
            created_at TEXT,
            FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE,
            FOREIGN KEY(session_id) REFERENCES sessions(id) ON DELETE CASCADE
        );

        -- phases 表
        CREATE TABLE IF NOT EXISTS phases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id TEXT NOT NULL,
            name TEXT NOT NULL,
            sequence INTEGER NOT NULL,
            status TEXT DEFAULT 'pending',
            milestone_event_id INTEGER DEFAULT NULL,
            instruction_count INTEGER DEFAULT 0,
            started_at TEXT,
            completed_at TEXT DEFAULT NULL,
            FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_instructions_project ON instructions(project_id);
        CREATE INDEX IF NOT EXISTS idx_instructions_session ON instructions(session_id);
        CREATE INDEX IF NOT EXISTS idx_instructions_phase ON instructions(phase_id);
        CREATE INDEX IF NOT EXISTS idx_phases_project ON phases(project_id);
    """)

    # ALTER TABLE 扩展 lifeline_events（SQLite 不支持 IF NOT EXISTS，用 try/except 绕过）
    for col in ("instruction_id", "phase_id"):
        try:
            conn.execute(f"ALTER TABLE lifeline_events ADD COLUMN {col} INTEGER DEFAULT NULL")
        except sqlite3.OperationalError:
            pass  # 列已存在，忽略

    for col in ("instruction_id", "phase_id"):
        idx_name = f"idx_lifeline_events_{col}"
        try:
            conn.execute(f"CREATE INDEX IF NOT EXISTS {idx_name} ON lifeline_events({col})")
        except sqlite3.OperationalError:
            pass

    conn.commit()
    conn.close()


def _make_project_id() -> str:
    return f"proj-{uuid.uuid4().hex[:8]}"


def _make_baseline_id() -> str:
    return f"bl-{uuid.uuid4().hex[:8]}"


def list_projects(status: Optional[str] = None) -> list[dict]:
    conn = _get_db()
    if status:
        rows = conn.execute(
            "SELECT * FROM projects WHERE status = ? ORDER BY created_at DESC",
            (status,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM projects ORDER BY created_at DESC"
        ).fetchall()
    # 附加每个项目的统计指标
    result = []
    for r in rows:
        d = dict(r)
        d["session_count"] = conn.execute(
            "SELECT COUNT(*) FROM sessions WHERE project_id=?", (d["id"],)
        ).fetchone()[0]
        d["instruction_count"] = conn.execute(
            "SELECT COUNT(*) FROM instructions WHERE project_id=?", (d["id"],)
        ).fetchone()[0]
        d["prompt_count"] = conn.execute(
            """SELECT COUNT(*) FROM prompts p
               JOIN sessions s ON p.session_id = s.id
               WHERE s.project_id = ?""", (d["id"],)
        ).fetchone()[0]
        result.append(d)
    conn.close()
    return result


def get_project(project_id: str) -> Optional[dict]:
    conn = _get_db()
    row = conn.execute(
        "SELECT * FROM projects WHERE id = ?", (project_id,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def create_project(name: str, description: str = "", status: str = "active",
                   baseline_version: str = "", data_source: str = "autorunning_scribe") -> dict:
    project_id = _make_project_id()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = _get_db()
    conn.execute(
        """INSERT INTO projects (id, name, description, status, baseline_version, data_source, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (project_id, name, description, status, baseline_version, data_source, now, now),
    )
    conn.commit()
    conn.close()
    row = get_project(project_id)
    return row


def update_project(project_id: str, **kwargs) -> Optional[dict]:
    allowed = {"name", "description", "status", "baseline_version", "data_source"}
    updates = {k: v for k, v in kwargs.items() if k in allowed and v is not None}
    if not updates:
        return get_project(project_id)
    updates["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    set_clause = ", ".join(f"{k} = ?" for k in updates)
    values = list(updates.values()) + [project_id]
    conn = _get_db()
    conn.execute(
        f"UPDATE projects SET {set_clause} WHERE id = ?", values
    )
    conn.commit()
    conn.close()
    return get_project(project_id)


def delete_project(project_id: str) -> bool:
    conn = _get_db()
    cursor = conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
    conn.commit()
    deleted = cursor.rowcount > 0
    conn.close()
    return deleted


def list_events(project_id: str, event_type: Optional[str] = None,
                limit: int = 50) -> list[dict]:
    conn = _get_db()
    if event_type:
        rows = conn.execute(
            "SELECT * FROM project_events WHERE project_id = ? AND event_type = ? ORDER BY id DESC LIMIT ?",
            (project_id, event_type, limit),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM project_events WHERE project_id = ? ORDER BY id DESC LIMIT ?",
            (project_id, limit),
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_event(project_id: str, event_type: str, description: str,
              source: str = "manual", session_id: str = "",
              prompt_id: int = None, detail: dict = None) -> dict:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    detail_json = json.dumps(detail or {}, ensure_ascii=False)
    conn = _get_db()
    cursor = conn.execute(
        """INSERT INTO lifeline_events (project_id, session_id, prompt_id, event_type, description, detail, source, timestamp)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (project_id, session_id, prompt_id, event_type, description, detail_json, source, now),
    )
    conn.commit()
    event_id = cursor.lastrowid
    conn.close()
    return {"id": event_id, "project_id": project_id, "session_id": session_id,
            "prompt_id": prompt_id, "event_type": event_type, "description": description,
            "detail": detail or {}, "source": source, "timestamp": now}


def get_lifeline(project_id: str, limit: int = 200) -> list[dict]:
    """获取项目完整生命线（事件+关联的提示词）"""
    conn = _get_db()
    rows = conn.execute(
        """SELECT e.*, p.content as prompt_content, p.intent as prompt_intent,
                  p.model as prompt_model, p.decision_source
           FROM lifeline_events e
           LEFT JOIN prompts p ON e.prompt_id = p.id
           WHERE e.project_id = ?
           ORDER BY e.id DESC LIMIT ?""",
        (project_id, limit),
    ).fetchall()
    conn.close()
    result = []
    for r in rows:
        item = dict(r)
        if isinstance(item.get("detail"), str):
            item["detail"] = json.loads(item["detail"])
        result.append(item)
    return result


# ─── Sessions ───

def create_session(project_id: str) -> dict:
    import uuid
    session_id = f"ses-{uuid.uuid4().hex[:8]}"
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = _get_db()
    conn.execute(
        """INSERT INTO sessions (id, project_id, started_at, status) VALUES (?, ?, ?, ?)""",
        (session_id, project_id, now, "active"),
    )
    conn.commit()
    conn.close()
    return {"id": session_id, "project_id": project_id, "started_at": now,
            "ended_at": "", "total_prompts": 0, "status": "active"}


def end_session(session_id: str) -> bool:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = _get_db()
    cursor = conn.execute(
        """UPDATE sessions SET ended_at = ?, status = ? WHERE id = ?""",
        (now, "completed", session_id),
    )
    conn.commit()
    conn.close()
    return cursor.rowcount > 0


def list_sessions(project_id: str, limit: int = 50) -> list[dict]:
    conn = _get_db()
    rows = conn.execute(
        "SELECT * FROM sessions WHERE project_id = ? ORDER BY started_at DESC LIMIT ?",
        (project_id, limit),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_active_session(project_id: str) -> Optional[dict]:
    conn = _get_db()
    row = conn.execute(
        "SELECT * FROM sessions WHERE project_id = ? AND status = ? ORDER BY started_at DESC LIMIT 1",
        (project_id, "active"),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


# ─── Prompts ───

def record_prompt(session_id: str, sequence: int, role: str, content: str,
                  model: str = "", intent: str = "", decision_source: str = "",
                  input_tokens: int = 0, output_tokens: int = 0,
                  latency_ms: int = 0, has_tool_calls: bool = False) -> int:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = _get_db()
    cursor = conn.execute(
        """INSERT INTO prompts (session_id, sequence, role, content, model, intent,
           decision_source, input_tokens, output_tokens, latency_ms, has_tool_calls, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (session_id, sequence, role, content, model, intent,
         decision_source, input_tokens, output_tokens, latency_ms,
         1 if has_tool_calls else 0, now),
    )
    conn.execute(
        "UPDATE sessions SET total_prompts = total_prompts + 1 WHERE id = ?",
        (session_id,),
    )
    conn.commit()
    prompt_id = cursor.lastrowid
    conn.close()
    return prompt_id


def list_prompts(session_id: str, limit: int = 200) -> list[dict]:
    conn = _get_db()
    rows = conn.execute(
        "SELECT * FROM prompts WHERE session_id = ? ORDER BY sequence ASC LIMIT ?",
        (session_id, limit),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_prompt(prompt_id: int) -> Optional[dict]:
    conn = _get_db()
    row = conn.execute("SELECT * FROM prompts WHERE id = ?", (prompt_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


# ─── File Changes ───

def record_file_change(prompt_id: int, file_path: str, change_type: str,
                       diff_summary: str = "") -> int:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = _get_db()
    cursor = conn.execute(
        """INSERT INTO file_changes (prompt_id, file_path, change_type, diff_summary, created_at)
           VALUES (?, ?, ?, ?, ?)""",
        (prompt_id, file_path, change_type, diff_summary, now),
    )
    conn.commit()
    change_id = cursor.lastrowid
    conn.close()
    return change_id


def list_file_changes(prompt_id: int = None, session_id: str = None, limit: int = 200) -> list[dict]:
    conn = _get_db()
    if prompt_id:
        rows = conn.execute(
            "SELECT * FROM file_changes WHERE prompt_id = ? ORDER BY created_at DESC LIMIT ?",
            (prompt_id, limit),
        ).fetchall()
    elif session_id:
        rows = conn.execute(
            """SELECT fc.* FROM file_changes fc
               JOIN prompts p ON fc.prompt_id = p.id
               WHERE p.session_id = ?
               ORDER BY fc.created_at DESC LIMIT ?""",
            (session_id, limit),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM file_changes ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def list_baselines(project_id: str) -> list[dict]:
    conn = _get_db()
    rows = conn.execute(
        "SELECT * FROM baselines WHERE project_id = ? ORDER BY created_at DESC",
        (project_id,),
    ).fetchall()
    conn.close()
    result = []
    for r in rows:
        item = dict(r)
        if isinstance(item.get("snapshot"), str):
            item["snapshot"] = json.loads(item["snapshot"])
        else:
            item["snapshot"] = {}
        result.append(item)
    return result


def create_baseline(project_id: str, version: str,
                    snapshot: dict = None) -> Optional[dict]:
    baseline_id = _make_baseline_id()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    snapshot_json = json.dumps(snapshot or {}, ensure_ascii=False)
    conn = _get_db()
    try:
        conn.execute(
            """INSERT INTO baselines (id, project_id, version, snapshot, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            (baseline_id, project_id, version, snapshot_json, now),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return None
    conn.close()
    return {"id": baseline_id, "project_id": project_id, "version": version,
            "snapshot": snapshot or {}, "created_at": now}


# ─── 聚合函数（委托到 aggregator 模块）───

from .aggregator import (
    aggregate_instructions,
    compute_project_state,
    compute_state_diff,
    record_instruction,
    get_instructions,
)
