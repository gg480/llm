#!/usr/bin/env python3
"""旧数据迁移脚本 — 为已有项目回填 instruction 和 phase 数据

功能：
1. 扫描所有已有项目的所有 sessions
2. 对每个项目调用 aggregate_instructions() 生成 instruction 记录
3. 按 milestone 事件自动划分 phase
4. 更新 phases 表的 instruction_count
5. 更新 lifeline_events 的 phase_id
6. 更新 instructions 表的 phase_id

幂等性：
- 如果某个 session 已经有 instruction 记录，跳过
- 如果 phases 表已有数据，先清空再重建
- 脚本可重复执行，不产生重复数据
"""

import sys
import os
import time
import json
import sqlite3
from datetime import datetime

# 添加项目根目录到 sys.path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from backend.scribe.collector import _get_db
from backend.project_manager.aggregator import aggregate_instructions, compute_project_state


def get_all_projects(conn: sqlite3.Connection) -> list[dict]:
    """获取所有项目"""
    rows = conn.execute("SELECT * FROM projects ORDER BY created_at ASC").fetchall()
    return [dict(r) for r in rows]


def get_all_sessions(conn: sqlite3.Connection, project_id: str) -> list[dict]:
    """获取项目的所有 sessions"""
    rows = conn.execute(
        "SELECT * FROM sessions WHERE project_id = ? ORDER BY started_at ASC",
        (project_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def get_milestone_events(conn: sqlite3.Connection, project_id: str) -> list[dict]:
    """获取项目的所有 milestone 事件，按时间戳升序"""
    try:
        rows = conn.execute(
            """SELECT * FROM lifeline_events
               WHERE project_id = ? AND event_type = 'milestone'
               ORDER BY timestamp ASC, id ASC""",
            (project_id,),
        ).fetchall()
        return [dict(r) for r in rows]
    except (sqlite3.OperationalError, Exception):
        # lifeline_events 表可能没有 timestamp 列
        return []


def clear_phases(conn: sqlite3.Connection, project_id: str):
    """清空项目的 phases 记录（幂等性重建用）"""
    conn.execute("DELETE FROM phases WHERE project_id = ?", (project_id,))


def clear_instructions_phase(conn: sqlite3.Connection, project_id: str):
    """清空 instructions 的 phase_id 关联（幂等性重建用）"""
    conn.execute(
        "UPDATE instructions SET phase_id = NULL WHERE project_id = ?",
        (project_id,),
    )


def clear_lifeline_phase(conn: sqlite3.Connection, project_id: str):
    """清空 lifeline_events 的 phase_id 关联（幂等性重建用）"""
    try:
        conn.execute(
            "UPDATE lifeline_events SET phase_id = NULL WHERE project_id = ?",
            (project_id,),
        )
    except (sqlite3.OperationalError, Exception):
        pass


def build_phases(conn: sqlite3.Connection, project_id: str, session_ids: list[str]) -> list[dict]:
    """按 milestone 事件自动划分 phase

    划分规则：
    - 每个 milestone 作为一个阶段的结束
    - 两个 milestone 之间的事件归入同一个阶段
    - 第一个 milestone 之前的归入 Phase 1
    - 最后一个 milestone 之后的归入"进行中"阶段

    如果没有 milestone 事件，创建一个"进行中"阶段。
    """
    milestones = get_milestone_events(conn, project_id)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    created_phases = []

    if not milestones:
        # 没有 milestone → 单个"进行中"阶段
        phase_id = conn.execute(
            """INSERT INTO phases (project_id, name, sequence, status, milestone_event_id,
               instruction_count, started_at, completed_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (project_id, "进行中", 1, "active", None, 0, now, None),
        ).lastrowid
        created_phases.append({
            "id": phase_id,
            "project_id": project_id,
            "name": "进行中",
            "sequence": 1,
            "status": "active",
            "milestone_event_id": None,
            "instruction_count": 0,
            "started_at": now,
            "completed_at": None,
        })
        return created_phases

    # 有 milestone → 按 milestone 划分阶段
    phases = []
    for i, milestone in enumerate(milestones):
        phase_name = f"Phase {i + 1}"
        phase_seq = i + 1
        phase_status = "completed"
        phase_milestone_id = milestone["id"]

        # 第一个阶段的开始时间是项目最早时间
        # 这里用 milestone 的时间作为阶段完成时间
        started_at = now
        if i > 0:
            started_at = milestones[i - 1].get("timestamp", now)
        else:
            started_at = now  # 第一个阶段开始时间设为当前

        completed_at = milestone.get("timestamp", now)

        phase_id = conn.execute(
            """INSERT INTO phases (project_id, name, sequence, status, milestone_event_id,
               instruction_count, started_at, completed_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (project_id, phase_name, phase_seq, phase_status, phase_milestone_id,
             0, completed_at, completed_at),
        ).lastrowid

        phases.append({
            "id": phase_id,
            "project_id": project_id,
            "name": phase_name,
            "sequence": phase_seq,
            "status": phase_status,
            "milestone_event_id": phase_milestone_id,
            "instruction_count": 0,
            "started_at": completed_at,
            "completed_at": completed_at,
        })

    # 最后一个 milestone 之后 → "进行中"阶段
    last_seq = len(milestones) + 1
    last_milestone_ts = milestones[-1].get("timestamp", now)
    phase_id = conn.execute(
        """INSERT INTO phases (project_id, name, sequence, status, milestone_event_id,
           instruction_count, started_at, completed_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (project_id, "进行中", last_seq, "active", None, 0, last_milestone_ts, None),
    ).lastrowid

    phases.append({
        "id": phase_id,
        "project_id": project_id,
        "name": "进行中",
        "sequence": last_seq,
        "status": "active",
        "milestone_event_id": None,
        "instruction_count": 0,
        "started_at": last_milestone_ts,
        "completed_at": None,
    })

    return phases


def assign_phase_to_instructions(conn: sqlite3.Connection, project_id: str, phases: list[dict]):
    """将 instruction 分配到对应的 phase

    分配规则：
    - 按 instruction 的 created_at 时间戳归属到对应 phase
    - 时间戳在 phase 的 completed_at 之前的归入该 phase
    - 时间戳在所有已完成 phase 之后的归入"进行中"phase
    """
    if not phases:
        return

    # 获取所有 instruction
    instructions = conn.execute(
        "SELECT id, created_at FROM instructions WHERE project_id = ? ORDER BY created_at ASC",
        (project_id,),
    ).fetchall()

    # 分离已完成 phase 和 active phase
    completed_phases = [p for p in phases if p["status"] == "completed"]
    active_phase = [p for p in phases if p["status"] == "active"]

    for ins in instructions:
        ins_id = ins["id"]
        ins_ts = ins["created_at"]

        assigned = False

        # 先尝试归入已完成 phase
        for p in completed_phases:
            p_ts = p.get("completed_at", "")
            if p_ts and ins_ts <= p_ts:
                conn.execute(
                    "UPDATE instructions SET phase_id = ? WHERE id = ?",
                    (p["id"], ins_id),
                )
                assigned = True
                break

        # 未分配则归入 active phase
        if not assigned and active_phase:
            conn.execute(
                "UPDATE instructions SET phase_id = ? WHERE id = ?",
                (active_phase[0]["id"], ins_id),
            )


def assign_phase_to_lifeline_events(conn: sqlite3.Connection, project_id: str, phases: list[dict]):
    """将 lifeline_events 分配到对应的 phase

    分配规则：通过 instruction_id 关联到 instruction 的 phase_id
    """
    if not phases:
        return

    try:
        # 通过 instructions 表的 phase_id 回填 lifeline_events
        conn.execute(
            """UPDATE lifeline_events SET phase_id = (
                   SELECT i.phase_id FROM instructions i
                   WHERE i.id = lifeline_events.instruction_id
               )
               WHERE project_id = ? AND instruction_id IS NOT NULL""",
            (project_id,),
        )
    except (sqlite3.OperationalError, Exception):
        pass


def update_phase_instruction_counts(conn: sqlite3.Connection, project_id: str):
    """更新 phases 表的 instruction_count"""
    phases = conn.execute(
        "SELECT id FROM phases WHERE project_id = ?",
        (project_id,),
    ).fetchall()

    for p in phases:
        cnt = conn.execute(
            "SELECT COUNT(*) as cnt FROM instructions WHERE project_id = ? AND phase_id = ?",
            (project_id, p["id"]),
        ).fetchone()
        if cnt:
            conn.execute(
                "UPDATE phases SET instruction_count = ? WHERE id = ?",
                (cnt["cnt"], p["id"]),
            )


def migrate_project(project_id: str, conn: sqlite3.Connection) -> dict:
    """迁移单个项目的数据

    返回统计信息。
    """
    result = {
        "project_id": project_id,
        "session_count": 0,
        "instruction_count": 0,
        "phase_count": 0,
    }

    # 获取项目的所有 sessions
    sessions = get_all_sessions(conn, project_id)
    if not sessions:
        return result

    result["session_count"] = len(sessions)

    # 1. 聚合 instructions（幂等：已有 instruction 的 session 会跳过）
    created_instructions = aggregate_instructions(project_id)
    result["instruction_count"] = len(created_instructions)

    # 2. 清空旧 phase 数据（幂等性重建）
    clear_phases(conn, project_id)
    clear_instructions_phase(conn, project_id)
    clear_lifeline_phase(conn, project_id)

    # 3. 重建 phases
    session_ids = [s["id"] for s in sessions]
    phases = build_phases(conn, project_id, session_ids)
    result["phase_count"] = len(phases)

    conn.commit()

    # 4. 分配 instruction 到 phase
    assign_phase_to_instructions(conn, project_id, phases)

    # 5. 分配 lifeline_events 到 phase
    assign_phase_to_lifeline_events(conn, project_id, phases)

    # 6. 更新 phase instruction_count
    update_phase_instruction_counts(conn, project_id)

    conn.commit()

    return result


def main():
    """主函数：扫描所有项目并执行迁移"""
    start_time = time.time()

    conn = _get_db()

    # 获取所有项目
    projects = get_all_projects(conn)
    if not projects:
        print("=== 没有需要迁移的项目 ===")
        conn.close()
        return

    total_sessions = 0
    total_instructions = 0
    total_phases = 0

    for project in projects:
        pid = project["id"]
        pname = project["name"]
        print(f"  迁移项目 [{pid}] {pname}...")

        result = migrate_project(pid, conn)
        total_sessions += result["session_count"]
        total_instructions += result["instruction_count"]
        total_phases += result["phase_count"]

        print(f"    → {result['session_count']} 会话, "
              f"{result['instruction_count']} 指令, "
              f"{result['phase_count']} 阶段")

    conn.close()

    elapsed = time.time() - start_time
    print(f"\n=== 迁移完成 ===")
    print(f"项目数: {len(projects)}")
    print(f"会话数: {total_sessions}")
    print(f"生成的指令数: {total_instructions}")
    print(f"生成的阶段数: {total_phases}")
    print(f"耗时: {elapsed:.2f}s")


if __name__ == "__main__":
    main()
