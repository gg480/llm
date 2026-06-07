"""指令聚合器 — 将扁平的 session + prompt 数据聚合成"指令"单元"""

import json
import sqlite3
from datetime import datetime
from typing import Optional

from ..scribe.collector import _get_db


def get_session_sequence(project_id: str) -> int:
    """获取项目下一个指令序号"""
    conn = _get_db()
    row = conn.execute(
        "SELECT COALESCE(MAX(sequence), 0) + 1 as next_seq FROM instructions WHERE project_id = ?",
        (project_id,),
    ).fetchone()
    conn.close()
    return row["next_seq"] if row else 1


def compute_project_state(project_id: str, conn: Optional[sqlite3.Connection] = None) -> dict:
    """计算项目在当前时间点的状态快照

    返回结构包含 total_files, total_instructions, total_file_changes,
    module_distribution, feature_inventory, change_stats, phase_status。

    可传入已有的数据库连接（conn），用于在事务中查看未提交的数据。
    """
    if conn is None:
        conn = _get_db()
        should_close = True
    else:
        should_close = False

    # total_files: 所有文件变更中涉及的唯一文件路径数
    total_files_row = conn.execute(
        """SELECT COUNT(DISTINCT fc.file_path) as cnt
           FROM file_changes fc
           JOIN prompts p ON fc.prompt_id = p.id
           JOIN sessions s ON p.session_id = s.id
           WHERE s.project_id = ?""",
        (project_id,),
    ).fetchone()
    total_files = total_files_row["cnt"] if total_files_row else 0

    # total_instructions
    total_ins_row = conn.execute(
        "SELECT COUNT(*) as cnt FROM instructions WHERE project_id = ?",
        (project_id,),
    ).fetchone()
    total_instructions = total_ins_row["cnt"] if total_ins_row else 0

    # total_file_changes
    total_fc_row = conn.execute(
        """SELECT COUNT(*) as cnt
           FROM file_changes fc
           JOIN prompts p ON fc.prompt_id = p.id
           JOIN sessions s ON p.session_id = s.id
           WHERE s.project_id = ?""",
        (project_id,),
    ).fetchone()
    total_file_changes = total_fc_row["cnt"] if total_fc_row else 0

    # module_distribution: 按目录前缀分组
    module_rows = conn.execute(
        """SELECT fc.file_path, COUNT(*) as change_count
           FROM file_changes fc
           JOIN prompts p ON fc.prompt_id = p.id
           JOIN sessions s ON p.session_id = s.id
           WHERE s.project_id = ?
           GROUP BY fc.file_path""",
        (project_id,),
    ).fetchall()

    module_dist = {}
    file_paths_in_module = {}
    for r in module_rows:
        path = r["file_path"]
        # 取第一个 / 之前的部分作为模块目录
        idx = path.find("/")
        module = path[:idx] if idx >= 0 else "(root)"
        if module not in module_dist:
            module_dist[module] = {"files": set(), "changes": 0}
        module_dist[module]["files"].add(path)
        module_dist[module]["changes"] += r["change_count"]

    module_distribution = {}
    for mod, info in module_dist.items():
        module_distribution[mod + "/"] = {
            "files": len(info["files"]),
            "changes": info["changes"],
        }

    # change_stats: 按 change_type 分组
    change_rows = conn.execute(
        """SELECT fc.change_type, COUNT(*) as cnt
           FROM file_changes fc
           JOIN prompts p ON fc.prompt_id = p.id
           JOIN sessions s ON p.session_id = s.id
           WHERE s.project_id = ?
           GROUP BY fc.change_type""",
        (project_id,),
    ).fetchall()
    change_stats = {"added": 0, "modified": 0, "deleted": 0}
    for r in change_rows:
        ct = r["change_type"]
        if ct in change_stats:
            change_stats[ct] = r["cnt"]

    # feature_inventory: 从 milestone/decision 事件中提取
    feature_rows = conn.execute(
        """SELECT event_type, description FROM lifeline_events
           WHERE project_id = ? AND event_type IN ('milestone', 'decision')
           ORDER BY id ASC""",
        (project_id,),
    ).fetchall()
    feature_inventory = []
    for r in feature_rows:
        desc = r["description"]
        # 从描述中提取文件名（简单启发式：包含 . 的单词视为文件）
        words = desc.split()
        files = [w for w in words if "." in w and "/" not in w and len(w) < 100]
        feature_inventory.append({
            "name": desc[:80] if len(desc) > 80 else desc,
            "status": "completed" if r["event_type"] == "milestone" else "in_progress",
            "files": files[:5],
        })

    # phase_status: 从 phases 表统计
    phase_rows = conn.execute(
        "SELECT status, name FROM phases WHERE project_id = ? ORDER BY sequence ASC",
        (project_id,),
    ).fetchall()
    completed_phases = sum(1 for r in phase_rows if r["status"] == "completed")
    active_phase = None
    for r in phase_rows:
        if r["status"] == "active":
            active_phase = r["name"]
            break
    total_phases = len(phase_rows)

    # latest_instruction_at
    latest_row = conn.execute(
        "SELECT created_at FROM instructions WHERE project_id = ? ORDER BY created_at DESC LIMIT 1",
        (project_id,),
    ).fetchone()

    if should_close:
        conn.close()

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return {
        "total_files": total_files,
        "total_instructions": total_instructions,
        "total_file_changes": total_file_changes,
        "module_distribution": module_distribution,
        "feature_inventory": feature_inventory,
        "change_stats": change_stats,
        "phase_status": {
            "completed_phases": completed_phases,
            "active_phase": active_phase,
            "total_phases": total_phases,
        },
        "latest_instruction_at": latest_row["created_at"] if latest_row else "",
        "snapshot_at": now,
    }


def compute_state_diff(before: dict, after: dict) -> dict:
    """计算两个状态的差异

    对比 before 和 after 的 module_distribution 中所有文件路径，
    生成 added_files / modified_files / deleted_files / feature_changes。
    """
    # 从 module_distribution 提取文件列表
    before_files = set()
    after_files = set()

    # before: module_distribution 的 keys 是 "module/"，没有文件列表
    # 所以我们从 change_stats 和 total_files 推算
    # 更好的方式：对比 module_distribution 中的 files 数量变化
    # 但 module_distribution 只有计数，没有具体文件名
    # 我们通过 total_files 和 change_stats 来推断 diff

    before_total = before.get("total_files", 0)
    after_total = after.get("total_files", 0)

    before_changes = before.get("change_stats", {})
    after_changes = after.get("change_stats", {})

    # 计算新增的文件数
    added_count = max(0, after_total - before_total)
    modified_count = max(0, after_changes.get("modified", 0) - before_changes.get("modified", 0))
    deleted_count = after_changes.get("deleted", 0) - before_changes.get("deleted", 0)

    # feature_changes: after 中新增的功能
    before_features = {f["name"] for f in before.get("feature_inventory", [])}
    after_features = {f["name"] for f in after.get("feature_inventory", [])}
    new_features = after_features - before_features

    return {
        "added_files": [f"({added_count} 个文件新增)"],
        "modified_files": [f"({modified_count} 个文件修改)"],
        "deleted_files": [f"({deleted_count} 个文件删除)"] if deleted_count > 0 else [],
        "feature_changes": list(new_features),
    }


def aggregate_instructions(project_id: str) -> list[dict]:
    """扫描项目的所有 sessions，按规则聚合成 instruction 记录

    聚合规则：
    - 同一个 session 的第一个 prompt（sequence=1 且 role='user'）→ 指令的 summary
    - 该 session 的 full_input = 第一个 prompt 的完整 content
    - 该 session 后续所有 prompts → prompt_count 计数
    - 该 session 关联的所有 file_changes → file_change_count
    - 记录 instruction 前先计算 before_state，记录后计算 after_state
    - 计算 before 和 after 的 diff → state_diff

    幂等性：如果该 session 已经有 instruction 记录，跳过。
    """
    conn = _get_db()

    # 获取所有已完成或 active 的 sessions
    sessions = conn.execute(
        """SELECT s.* FROM sessions s
           WHERE s.project_id = ?
           ORDER BY s.started_at ASC""",
        (project_id,),
    ).fetchall()

    # 获取已有 instruction 的 session_id 集合（幂等性检查）
    existing = conn.execute(
        "SELECT session_id FROM instructions WHERE project_id = ?",
        (project_id,),
    ).fetchall()
    existing_session_ids = {r["session_id"] for r in existing}

    created_instructions = []

    for session in sessions:
        session_id = session["id"]

        # 幂等性检查
        if session_id in existing_session_ids:
            continue

        # 获取该 session 的所有 prompts，按 sequence 排序
        prompts = conn.execute(
            "SELECT * FROM prompts WHERE session_id = ? ORDER BY sequence ASC",
            (session_id,),
        ).fetchall()

        if not prompts:
            continue

        # 第一个 user prompt 作为指令摘要
        first_prompt = None
        for p in prompts:
            if p["role"] == "user" and p["sequence"] == 1:
                first_prompt = p
                break
        if not first_prompt:
            # 如果没有 sequence=1 的 user prompt，用第一个 prompt
            first_prompt = prompts[0]

        summary = first_prompt["content"][:100]
        full_input = first_prompt["content"]
        prompt_count = len(prompts)

        # 计算该 session 关联的 file_changes 数量
        fc_row = conn.execute(
            """SELECT COUNT(*) as cnt FROM file_changes fc
               JOIN prompts p ON fc.prompt_id = p.id
               WHERE p.session_id = ?""",
            (session_id,),
        ).fetchone()
        file_change_count = fc_row["cnt"] if fc_row else 0

        # 计算 before_state（当前项目状态，不含本 instruction）
        before_state = compute_project_state(project_id)

        # 获取序号
        sequence = get_session_sequence(project_id)

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # 写入 instruction 记录
        conn.execute(
            """INSERT INTO instructions
               (project_id, session_id, sequence, summary, full_input,
                prompt_count, file_change_count, before_state, after_state,
                state_diff, phase_id, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                project_id, session_id, sequence, summary, full_input,
                prompt_count, file_change_count,
                json.dumps(before_state, ensure_ascii=False),
                json.dumps({}, ensure_ascii=False),  # after_state 暂为空
                json.dumps({}, ensure_ascii=False),  # state_diff 暂为空
                None, now,
            ),
        )

        # 提交事务，确保 after_state 能看到刚写入的 instruction
        conn.commit()

        # 计算 after_state（写入 instruction 后，使用同一连接）
        after_state = compute_project_state(project_id, conn=conn)
        state_diff = compute_state_diff(before_state, after_state)

        # 回填 after_state 和 state_diff
        conn.execute(
            """UPDATE instructions SET after_state = ?, state_diff = ?
               WHERE project_id = ? AND session_id = ?""",
            (
                json.dumps(after_state, ensure_ascii=False),
                json.dumps(state_diff, ensure_ascii=False),
                project_id, session_id,
            ),
        )

        # 更新 lifeline_events 中该 session 对应的 instruction_id
        ins_row = conn.execute(
            "SELECT id FROM instructions WHERE project_id = ? AND session_id = ?",
            (project_id, session_id),
        ).fetchone()
        instruction_id = ins_row["id"] if ins_row else None

        if instruction_id:
            conn.execute(
                """UPDATE lifeline_events SET instruction_id = ?
                   WHERE project_id = ? AND session_id = ? AND instruction_id IS NULL""",
                (instruction_id, project_id, session_id),
            )

        conn.commit()

        created_instructions.append({
            "id": instruction_id,
            "project_id": project_id,
            "session_id": session_id,
            "sequence": sequence,
            "summary": summary,
            "full_input": full_input,
            "prompt_count": prompt_count,
            "file_change_count": file_change_count,
            "before_state": before_state,
            "after_state": after_state,
            "state_diff": state_diff,
            "phase_id": None,
            "created_at": now,
        })

    conn.close()
    return created_instructions


def record_instruction(project_id: str, session_id: str) -> Optional[dict]:
    """session 结束时自动触发指令记录

    调用 aggregate_instructions 并返回新创建的 instruction。
    如果该 session 已有 instruction，返回 None。
    """
    conn = _get_db()
    existing = conn.execute(
        "SELECT id FROM instructions WHERE project_id = ? AND session_id = ?",
        (project_id, session_id),
    ).fetchone()
    conn.close()

    if existing:
        return None

    created = aggregate_instructions(project_id)
    for ins in created:
        if ins["session_id"] == session_id:
            return ins
    return None


def get_instructions(project_id: str, limit: int = 50, offset: int = 0) -> dict:
    """获取指令列表，含分页"""
    conn = _get_db()

    # 总数
    total_row = conn.execute(
        "SELECT COUNT(*) as cnt FROM instructions WHERE project_id = ?",
        (project_id,),
    ).fetchone()
    total = total_row["cnt"] if total_row else 0

    # 分页查询
    rows = conn.execute(
        """SELECT i.*, p.name as phase_name
           FROM instructions i
           LEFT JOIN phases p ON i.phase_id = p.id
           WHERE i.project_id = ?
           ORDER BY i.sequence ASC
           LIMIT ? OFFSET ?""",
        (project_id, limit, offset),
    ).fetchall()

    items = []
    for r in rows:
        item = dict(r)
        # 解析 JSON 字段
        for json_field in ("before_state", "after_state", "state_diff"):
            if isinstance(item.get(json_field), str):
                try:
                    item[json_field] = json.loads(item[json_field])
                except (json.JSONDecodeError, TypeError):
                    item[json_field] = {}
        items.append(item)

    conn.close()
    return {
        "project_id": project_id,
        "total": total,
        "items": items,
    }
