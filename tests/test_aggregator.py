"""测试指令聚合器 — T-1703"""

import json
from datetime import datetime

from backend.project_manager import store
from backend.project_manager.aggregator import (
    aggregate_instructions,
    compute_project_state,
    compute_state_diff,
    record_instruction,
    get_instructions,
    get_session_sequence,
)
from backend.scribe.collector import _get_db


def _init_schema():
    """初始化项目表结构"""
    store._init_project_schema()


def _create_test_project(scribe_db) -> str:
    """创建测试项目并返回 project_id"""
    _init_schema()
    proj = store.create_project(
        name="测试项目",
        description="聚合器测试",
        data_source="test",
    )
    return proj["id"]


def _create_session_with_prompts(scribe_db, project_id: str,
                                 prompts_data: list[dict]) -> str:
    """创建 session 并添加 prompts，返回 session_id"""
    session = store.create_session(project_id)
    session_id = session["id"]

    for i, p in enumerate(prompts_data, 1):
        pid = store.record_prompt(
            session_id=session_id,
            sequence=i,
            role=p.get("role", "user"),
            content=p.get("content", ""),
            model=p.get("model", ""),
            intent=p.get("intent", ""),
            decision_source=p.get("decision_source", ""),
            input_tokens=p.get("input_tokens", 0),
            output_tokens=p.get("output_tokens", 0),
            latency_ms=p.get("latency_ms", 0),
            has_tool_calls=p.get("has_tool_calls", False),
        )
        # 如果有 file_changes，添加
        for fc in p.get("file_changes", []):
            store.record_file_change(
                prompt_id=pid,
                file_path=fc["file_path"],
                change_type=fc["change_type"],
                diff_summary=fc.get("diff_summary", ""),
            )

    return session_id


class TestComputeProjectState:
    """测试 compute_project_state"""

    def test_empty_project(self, scribe_db):
        """空项目应返回全零状态"""
        _init_schema()
        proj = store.create_project(name="空项目", data_source="test")
        state = compute_project_state(proj["id"])
        assert state["total_files"] == 0
        assert state["total_instructions"] == 0
        assert state["total_file_changes"] == 0
        assert state["module_distribution"] == {}
        assert state["feature_inventory"] == []
        assert state["change_stats"] == {"added": 0, "modified": 0, "deleted": 0}
        assert state["phase_status"]["completed_phases"] == 0
        assert state["phase_status"]["active_phase"] is None
        assert state["phase_status"]["total_phases"] == 0

    def test_with_data(self, scribe_db):
        """有数据时应返回正确统计"""
        proj_id = _create_test_project(scribe_db)
        session_id = _create_session_with_prompts(scribe_db, proj_id, [
            {
                "role": "user", "content": "添加用户登录功能",
                "file_changes": [
                    {"file_path": "src/auth/auth.py", "change_type": "added"},
                    {"file_path": "src/pages/login.tsx", "change_type": "added"},
                ],
            },
            {
                "role": "assistant", "content": "已完成登录功能",
                "file_changes": [
                    {"file_path": "src/auth/auth.py", "change_type": "modified"},
                ],
            },
        ])

        state = compute_project_state(proj_id)
        assert state["total_files"] == 2  # auth.py + login.tsx
        assert state["total_file_changes"] == 3  # 2 added + 1 modified
        assert "src/" in state["module_distribution"]
        assert state["module_distribution"]["src/"]["files"] == 2
        assert state["change_stats"]["added"] == 2
        assert state["change_stats"]["modified"] == 1

    def test_module_distribution(self, scribe_db):
        """模块分布应正确分组"""
        proj_id = _create_test_project(scribe_db)
        session_id = _create_session_with_prompts(scribe_db, proj_id, [
            {
                "role": "user", "content": "创建多个文件",
                "file_changes": [
                    {"file_path": "backend/api/routes.py", "change_type": "added"},
                    {"file_path": "backend/models/user.py", "change_type": "added"},
                    {"file_path": "frontend/pages/home.tsx", "change_type": "added"},
                ],
            },
        ])

        state = compute_project_state(proj_id)
        assert "backend/" in state["module_distribution"]
        assert "frontend/" in state["module_distribution"]
        assert state["module_distribution"]["backend/"]["files"] == 2
        assert state["module_distribution"]["frontend/"]["files"] == 1


class TestComputeStateDiff:
    """测试 compute_state_diff"""

    def test_empty_to_something(self):
        """从空状态到有数据"""
        before = {
            "total_files": 0, "total_instructions": 0, "total_file_changes": 0,
            "module_distribution": {}, "feature_inventory": [],
            "change_stats": {"added": 0, "modified": 0, "deleted": 0},
            "phase_status": {"completed_phases": 0, "active_phase": None, "total_phases": 0},
        }
        after = {
            "total_files": 3, "total_instructions": 1, "total_file_changes": 3,
            "module_distribution": {"src/auth/": {"files": 2, "changes": 2}},
            "feature_inventory": [{"name": "用户登录", "status": "completed", "files": ["auth.py"]}],
            "change_stats": {"added": 3, "modified": 0, "deleted": 0},
            "phase_status": {"completed_phases": 0, "active_phase": None, "total_phases": 0},
        }
        diff = compute_state_diff(before, after)
        assert len(diff["added_files"]) > 0
        assert len(diff["modified_files"]) > 0  # 0 modified diff
        assert diff["deleted_files"] == []
        assert "用户登录" in diff["feature_changes"]

    def test_no_change(self):
        """前后状态相同应返回空 diff"""
        state = {
            "total_files": 3, "total_instructions": 1, "total_file_changes": 3,
            "module_distribution": {"src/": {"files": 3, "changes": 3}},
            "feature_inventory": [{"name": "登录", "status": "completed", "files": ["auth.py"]}],
            "change_stats": {"added": 3, "modified": 0, "deleted": 0},
            "phase_status": {"completed_phases": 1, "active_phase": None, "total_phases": 1},
        }
        diff = compute_state_diff(state, state)
        assert diff["added_files"] == ["(0 个文件新增)"]
        assert diff["feature_changes"] == []

    def test_with_deletions(self):
        """有删除时应包含 deleted_files"""
        before = {
            "total_files": 5, "total_instructions": 2, "total_file_changes": 10,
            "module_distribution": {}, "feature_inventory": [],
            "change_stats": {"added": 5, "modified": 3, "deleted": 2},
            "phase_status": {"completed_phases": 0, "active_phase": None, "total_phases": 0},
        }
        after = {
            "total_files": 3, "total_instructions": 3, "total_file_changes": 12,
            "module_distribution": {}, "feature_inventory": [],
            "change_stats": {"added": 1, "modified": 5, "deleted": 6},
            "phase_status": {"completed_phases": 0, "active_phase": None, "total_phases": 0},
        }
        diff = compute_state_diff(before, after)
        # after.deleted(6) - before.deleted(2) = 4
        assert len(diff["deleted_files"]) > 0


class TestAggregateInstructions:
    """测试 aggregate_instructions"""

    def test_single_session_single_prompt(self, scribe_db):
        """单个 session 单个 prompt 应正确聚合"""
        proj_id = _create_test_project(scribe_db)
        session_id = _create_session_with_prompts(scribe_db, proj_id, [
            {"role": "user", "content": "创建 README 文件"},
        ])

        result = aggregate_instructions(proj_id)
        assert len(result) == 1
        ins = result[0]
        assert ins["project_id"] == proj_id
        assert ins["session_id"] == session_id
        assert ins["summary"] == "创建 README 文件"
        assert ins["full_input"] == "创建 README 文件"
        assert ins["prompt_count"] == 1
        assert ins["file_change_count"] == 0
        assert ins["sequence"] == 1

    def test_multi_turn_session(self, scribe_db):
        """多轮对话应聚合成 1 个 instruction"""
        proj_id = _create_test_project(scribe_db)
        session_id = _create_session_with_prompts(scribe_db, proj_id, [
            {"role": "user", "content": "添加用户登录功能"},
            {"role": "assistant", "content": "好的，我来实现"},
            {"role": "user", "content": "请加上 JWT 验证"},
            {"role": "assistant", "content": "已添加 JWT"},
        ])

        result = aggregate_instructions(proj_id)
        assert len(result) == 1
        ins = result[0]
        assert ins["summary"] == "添加用户登录功能"
        assert ins["prompt_count"] == 4

    def test_with_file_changes(self, scribe_db):
        """有文件变更时 file_change_count 应正确"""
        proj_id = _create_test_project(scribe_db)
        session_id = _create_session_with_prompts(scribe_db, proj_id, [
            {
                "role": "user", "content": "创建 API",
                "file_changes": [
                    {"file_path": "api/routes.py", "change_type": "added"},
                ],
            },
            {
                "role": "assistant", "content": "已完成",
                "file_changes": [
                    {"file_path": "api/routes.py", "change_type": "modified"},
                    {"file_path": "api/models.py", "change_type": "added"},
                ],
            },
        ])

        result = aggregate_instructions(proj_id)
        assert len(result) == 1
        ins = result[0]
        assert ins["file_change_count"] == 3
        assert ins["prompt_count"] == 2

    def test_idempotent(self, scribe_db):
        """重复调用不产生重复 instruction"""
        proj_id = _create_test_project(scribe_db)
        _create_session_with_prompts(scribe_db, proj_id, [
            {"role": "user", "content": "测试幂等性"},
        ])

        result1 = aggregate_instructions(proj_id)
        assert len(result1) == 1

        result2 = aggregate_instructions(proj_id)
        assert len(result2) == 0  # 没有新的 instruction

        # 验证数据库中只有 1 条
        ins_data = get_instructions(proj_id)
        assert ins_data["total"] == 1

    def test_multiple_sessions(self, scribe_db):
        """多个 session 应生成多个 instruction"""
        proj_id = _create_test_project(scribe_db)
        _create_session_with_prompts(scribe_db, proj_id, [
            {"role": "user", "content": "第一个指令"},
        ])
        _create_session_with_prompts(scribe_db, proj_id, [
            {"role": "user", "content": "第二个指令"},
        ])

        result = aggregate_instructions(proj_id)
        assert len(result) == 2
        assert result[0]["sequence"] == 1
        assert result[1]["sequence"] == 2
        assert result[0]["summary"] == "第一个指令"
        assert result[1]["summary"] == "第二个指令"

    def test_state_before_after(self, scribe_db):
        """instruction 应有 before_state 和 after_state"""
        proj_id = _create_test_project(scribe_db)
        _create_session_with_prompts(scribe_db, proj_id, [
            {
                "role": "user", "content": "创建文件",
                "file_changes": [
                    {"file_path": "src/main.py", "change_type": "added"},
                ],
            },
        ])

        result = aggregate_instructions(proj_id)
        assert len(result) == 1
        ins = result[0]
        assert "before_state" in ins
        assert "after_state" in ins
        assert "state_diff" in ins
        # before_state 应该是空（没有 instruction 前）
        assert ins["before_state"]["total_instructions"] == 0
        # after_state 应包含本 instruction
        assert ins["after_state"]["total_instructions"] == 1
        assert ins["after_state"]["total_files"] == 1

    def test_lifeline_events_updated(self, scribe_db):
        """聚合后 lifeline_events 的 instruction_id 应被更新"""
        proj_id = _create_test_project(scribe_db)
        session_id = _create_session_with_prompts(scribe_db, proj_id, [
            {"role": "user", "content": "测试事件更新"},
        ])
        # 添加一个 lifeline_event
        store.add_event(
            project_id=proj_id,
            event_type="note",
            description="测试事件",
            source="test",
            session_id=session_id,
        )

        aggregate_instructions(proj_id)

        conn = _get_db()
        row = conn.execute(
            "SELECT instruction_id FROM lifeline_events WHERE project_id = ? AND session_id = ?",
            (proj_id, session_id),
        ).fetchone()
        conn.close()
        assert row is not None
        assert row["instruction_id"] is not None


class TestRecordInstruction:
    """测试 record_instruction"""

    def test_record_new_session(self, scribe_db):
        """新 session 应成功记录"""
        proj_id = _create_test_project(scribe_db)
        session_id = _create_session_with_prompts(scribe_db, proj_id, [
            {"role": "user", "content": "新指令"},
        ])

        ins = record_instruction(proj_id, session_id)
        assert ins is not None
        assert ins["session_id"] == session_id
        assert ins["summary"] == "新指令"

    def test_record_existing_session(self, scribe_db):
        """已记录的 session 应返回 None"""
        proj_id = _create_test_project(scribe_db)
        session_id = _create_session_with_prompts(scribe_db, proj_id, [
            {"role": "user", "content": "已有指令"},
        ])

        ins1 = record_instruction(proj_id, session_id)
        assert ins1 is not None

        ins2 = record_instruction(proj_id, session_id)
        assert ins2 is None


class TestGetInstructions:
    """测试 get_instructions"""

    def test_empty_project(self, scribe_db):
        """空项目应返回空列表"""
        proj_id = _create_test_project(scribe_db)
        result = get_instructions(proj_id)
        assert result["project_id"] == proj_id
        assert result["total"] == 0
        assert result["items"] == []

    def test_with_data(self, scribe_db):
        """有数据时应返回正确分页"""
        proj_id = _create_test_project(scribe_db)
        _create_session_with_prompts(scribe_db, proj_id, [
            {"role": "user", "content": "指令1"},
        ])
        _create_session_with_prompts(scribe_db, proj_id, [
            {"role": "user", "content": "指令2"},
        ])
        aggregate_instructions(proj_id)

        result = get_instructions(proj_id)
        assert result["total"] == 2
        assert len(result["items"]) == 2
        assert result["items"][0]["summary"] == "指令1"
        assert result["items"][1]["summary"] == "指令2"

    def test_pagination(self, scribe_db):
        """分页应正确"""
        proj_id = _create_test_project(scribe_db)
        for i in range(5):
            _create_session_with_prompts(scribe_db, proj_id, [
                {"role": "user", "content": f"指令{i+1}"},
            ])
        aggregate_instructions(proj_id)

        result = get_instructions(proj_id, limit=2, offset=0)
        assert result["total"] == 5
        assert len(result["items"]) == 2

        result2 = get_instructions(proj_id, limit=2, offset=2)
        assert len(result2["items"]) == 2
        assert result2["items"][0]["summary"] == "指令3"
