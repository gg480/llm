"""SOPEngine 单元测试

覆盖 load YAML, create state, advance, block, get_status, list,
DAG 依赖检查、持久化和加载。
"""
import json
import os
import tempfile
from pathlib import Path

import pytest
import yaml

from backend.sop.engine import SOPEngine
from backend.sop.schema import SOPDefinition, SOPStep, SOPState, StepStatus


SAMPLE_YAML = """
name: 测试流程
description: 测试用 SOP

steps:
  - name: 第一步
    id: step-1
    agent: 测试工程师
    description: 第一步描述
    depends_on: []

  - name: 第二步
    id: step-2
    agent: 后端工程师
    description: 依赖第一步
    depends_on:
      - step-1

  - name: 第三步
    id: step-3
    agent: 架构师
    description: 依赖第二步
    depends_on:
      - step-2
"""


class TestSOPEngine:
    def test_load_yaml(self, tmp_path):
        """从 YAML 文件加载 SOP 定义"""
        yaml_path = tmp_path / "test-sop.yaml"
        yaml_path.write_text(SAMPLE_YAML, encoding="utf-8")

        engine = SOPEngine(state_dir=str(tmp_path))
        definition = engine.load(str(yaml_path))
        assert definition.name == "测试流程"
        assert definition.description == "测试用 SOP"
        assert len(definition.steps) == 3
        assert definition.steps[0].name == "第一步"
        assert definition.steps[0].id == "step-1"
        assert definition.steps[2].depends_on == ["step-2"]

    def test_load_nonexistent_yaml_raises(self, tmp_path):
        engine = SOPEngine(state_dir=str(tmp_path))
        with pytest.raises(FileNotFoundError):
            engine.load("non-existent-file.yaml")

    def test_load_with_template_name(self, tmp_path):
        """可以通过模板名加载，不需要 .yaml 后缀"""
        engine = SOPEngine(state_dir=str(tmp_path))
        # 指向真实的模板目录
        definition = engine.load("bug-fix")
        assert definition.name == "Bug 修复"
        assert len(definition.steps) == 8

    def test_create_and_save_state(self, tmp_path):
        """create 创建新 SOP 状态并持久化"""
        engine = SOPEngine(state_dir=str(tmp_path))
        definition = SOPDefinition(
            name="测试创建",
            steps=[
                SOPStep(name="第一步", id="s1"),
                SOPStep(name="第二步", id="s2"),
            ],
        )
        state = engine.create(definition)
        assert state.sop_id.startswith("测试创建-")
        assert state.current_step_index == 0
        assert state.step_statuses["s1"] == StepStatus.IN_PROGRESS  # 第一个步骤自动 IN_PROGRESS
        assert state.step_statuses["s2"] == StepStatus.PENDING

        # 验证持久化
        state_file = Path(tmp_path) / f"{state.sop_id}.json"
        assert state_file.exists()

    def test_load_state(self, tmp_path):
        """从磁盘加载已保存的 SOP 状态"""
        engine = SOPEngine(state_dir=str(tmp_path))
        definition = SOPDefinition(
            name="加载测试",
            steps=[SOPStep(name="s1", id="s1")],
        )
        state = engine.create(definition)

        loaded = engine.load_state(state.sop_id)
        assert loaded is not None
        assert loaded.sop_id == state.sop_id
        assert loaded.definition.name == "加载测试"
        assert len(loaded.definition.steps) == 1

    def test_load_state_nonexistent(self, tmp_path):
        engine = SOPEngine(state_dir=str(tmp_path))
        loaded = engine.load_state("nonexistent-id")
        assert loaded is None

    def test_advance_normal(self, tmp_path):
        """advance 正常推进到下一步"""
        engine = SOPEngine(state_dir=str(tmp_path))
        steps = [
            SOPStep(name="第 1 步", id="s1"),
            SOPStep(name="第 2 步", id="s2"),
            SOPStep(name="第 3 步", id="s3"),
        ]
        definition = SOPDefinition(name="推进测试", steps=steps)
        state = engine.create(definition)

        # 推进 s1
        state = engine.advance(state, "s1")
        assert state.step_statuses["s1"] == StepStatus.REQUIREMENT_VERIFY
        # 验证通过
        state = engine.verify_step(state, "s1", passed=True)
        assert state.step_statuses["s1"] == StepStatus.COMPLETED
        assert state.step_statuses["s2"] == StepStatus.IN_PROGRESS
        assert state.current_step_index == 1

        # 推进 s2
        state = engine.advance(state, "s2")
        state = engine.verify_step(state, "s2", passed=True)
        assert state.step_statuses["s2"] == StepStatus.COMPLETED
        assert state.step_statuses["s3"] == StepStatus.IN_PROGRESS
        assert state.current_step_index == 2

    def test_advance_all_completed(self, tmp_path):
        """advance 到最后一个步骤"""
        engine = SOPEngine(state_dir=str(tmp_path))
        steps = [SOPStep(name="s1", id="s1"), SOPStep(name="s2", id="s2")]
        definition = SOPDefinition(name="完成测试", steps=steps)
        state = engine.create(definition)

        state = engine.advance(state, "s1")
        state = engine.verify_step(state, "s1", passed=True)
        state = engine.advance(state, "s2")
        state = engine.verify_step(state, "s2", passed=True)
        assert state.step_statuses["s2"] == StepStatus.COMPLETED
        assert state.current_step_index == 2  # len(steps)

    def test_advance_nonexistent_step(self, tmp_path):
        """advance 不存在的步骤抛出 ValueError"""
        engine = SOPEngine(state_dir=str(tmp_path))
        steps = [SOPStep(name="s1", id="s1")]
        definition = SOPDefinition(name="错误测试", steps=steps)
        state = engine.create(definition)

        with pytest.raises(ValueError, match="不存在"):
            engine.advance(state, "nonexistent")

    def test_block_normal(self, tmp_path):
        """block 标记步骤为阻塞"""
        engine = SOPEngine(state_dir=str(tmp_path))
        steps = [SOPStep(name="s1", id="s1"), SOPStep(name="s2", id="s2")]
        definition = SOPDefinition(name="阻塞测试", steps=steps)
        state = engine.create(definition)

        state = engine.block(state, "s1", "外部依赖未就绪")
        assert state.step_statuses["s1"] == StepStatus.BLOCKED
        assert state.block_reasons["s1"] == "外部依赖未就绪"

    def test_block_nonexistent_step(self, tmp_path):
        """block 不存在的步骤抛出 ValueError"""
        engine = SOPEngine(state_dir=str(tmp_path))
        steps = [SOPStep(name="s1", id="s1")]
        definition = SOPDefinition(name="错误测试", steps=steps)
        state = engine.create(definition)

        with pytest.raises(ValueError, match="不存在"):
            engine.block(state, "nonexistent", "reason")

    def test_get_status(self, tmp_path):
        """get_status 返回执行状态摘要"""
        engine = SOPEngine(state_dir=str(tmp_path))
        steps = [
            SOPStep(name="s1", id="s1", agent="测试工程师"),
            SOPStep(name="s2", id="s2"),
        ]
        definition = SOPDefinition(name="状态测试", steps=steps)
        state = engine.create(definition)

        status = engine.get_status(state)
        assert status["sop_id"] == state.sop_id
        assert status["name"] == "状态测试"
        assert status["total_steps"] == 2
        assert status["current_step_index"] == 0
        assert status["current_step"]["id"] == "s1"
        assert status["current_step"]["agent"] == "测试工程师"
        assert status["step_statuses"]["s1"] == "in_progress"
        assert status["step_statuses"]["s2"] == "pending"
        assert status["blocked_items"] == []

    def test_get_status_with_blocked(self, tmp_path):
        """get_status 包含阻塞信息"""
        engine = SOPEngine(state_dir=str(tmp_path))
        steps = [SOPStep(name="s1", id="s1")]
        definition = SOPDefinition(name="阻塞状态", steps=steps)
        state = engine.create(definition)
        state = engine.block(state, "s1", "资源不足")

        status = engine.get_status(state)
        assert len(status["blocked_items"]) == 1
        assert status["blocked_items"][0]["step_id"] == "s1"
        assert status["blocked_items"][0]["reason"] == "资源不足"

    def test_get_current_step(self, tmp_path):
        """get_current_step 返回当前 SOPStep"""
        engine = SOPEngine(state_dir=str(tmp_path))
        steps = [SOPStep(name="s1", id="s1"), SOPStep(name="s2", id="s2")]
        definition = SOPDefinition(name="当前步骤测试", steps=steps)
        state = engine.create(definition)

        step = engine.get_current_step(state)
        assert step is not None
        assert step.name == "s1"

    def test_list_empty(self, tmp_path):
        """空状态目录返回空列表"""
        engine = SOPEngine(state_dir=str(tmp_path / "empty-dir"))
        assert engine.list() == []

    def test_list_with_states(self, tmp_path):
        """list 返回所有 SOP 实例"""
        engine = SOPEngine(state_dir=str(tmp_path))
        d1 = SOPDefinition(name="SOP-A", steps=[SOPStep(name="s1", id="s1")])
        d2 = SOPDefinition(name="SOP-B", steps=[SOPStep(name="s1", id="s1")])
        engine.create(d1)
        engine.create(d2)

        items = engine.list()
        assert len(items) == 2
        names = {i["name"] for i in items}
        assert names == {"SOP-A", "SOP-B"}

    def test_advance_with_dependencies(self, tmp_path):
        """带 DAG 依赖的 advance"""
        engine = SOPEngine(state_dir=str(tmp_path))
        steps = [
            SOPStep(name="需求分析", id="req"),
            SOPStep(name="后端开发", id="backend", depends_on=["req"]),
            SOPStep(name="前端开发", id="frontend", depends_on=["req"]),
            SOPStep(name="联调", id="integration", depends_on=["backend", "frontend"]),
        ]
        definition = SOPDefinition(name="DAG 测试", steps=steps)
        state = engine.create(definition)

        # 推进 req
        state = engine.advance(state, "req")
        state = engine.verify_step(state, "req", passed=True)
        assert state.step_statuses["backend"] == StepStatus.IN_PROGRESS  # 第一个无依赖的后端

        # 推进 backend
        state = engine.advance(state, "backend")
        state = engine.verify_step(state, "backend", passed=True)
        assert state.step_statuses["frontend"] == StepStatus.IN_PROGRESS  # 下一个无依赖的前端

        # 推进 frontend
        state = engine.advance(state, "frontend")
        state = engine.verify_step(state, "frontend", passed=True)
        assert state.step_statuses["integration"] == StepStatus.IN_PROGRESS  # 依赖都完成了

        # 推进 integration
        state = engine.advance(state, "integration")
        state = engine.verify_step(state, "integration", passed=True)
        assert state.current_step_index == len(steps)  # 全部完成

    def test_advance_blocked_prevents_progress(self, tmp_path):
        """BLOCKED 步骤跳过，不会设为 IN_PROGRESS"""
        engine = SOPEngine(state_dir=str(tmp_path))
        steps = [
            SOPStep(name="s1", id="s1"),
            SOPStep(name="s2", id="s2"),
            SOPStep(name="s3", id="s3"),
        ]
        definition = SOPDefinition(name="阻塞跳过", steps=steps)
        state = engine.create(definition)
        state = engine.block(state, "s2", "阻塞中")

        # 推进 s1
        state = engine.advance(state, "s1")
        state = engine.verify_step(state, "s1", passed=True)
        # s2 被阻塞了，应该跳过到 s3
        assert state.step_statuses["s3"] == StepStatus.IN_PROGRESS
        assert state.step_statuses["s2"] == StepStatus.BLOCKED

    def test_create_auto_persists_and_loadable(self, tmp_path):
        """create 后可以从磁盘加载"""
        engine = SOPEngine(state_dir=str(tmp_path))
        definition = SOPDefinition(
            name="持久化测试",
            steps=[SOPStep(name="s1", id="s1"), SOPStep(name="s2", id="s2")],
        )
        state = engine.create(definition)

        # 新建引擎实例，加载状态
        engine2 = SOPEngine(state_dir=str(tmp_path))
        loaded = engine2.load_state(state.sop_id)
        assert loaded is not None
        assert loaded.definition.name == "持久化测试"
        assert loaded.step_statuses["s1"] == StepStatus.IN_PROGRESS
        assert loaded.step_statuses["s2"] == StepStatus.PENDING

    def test_advance_persists_state(self, tmp_path):
        """advance 后状态持久化到磁盘"""
        engine = SOPEngine(state_dir=str(tmp_path))
        definition = SOPDefinition(
            name="持久推进",
            steps=[SOPStep(name="s1", id="s1"), SOPStep(name="s2", id="s2")],
        )
        state = engine.create(definition)
        state = engine.advance(state, "s1")

        # 重新加载验证 - 持久化的是 REQUIREMENT_VERIFY 状态
        engine2 = SOPEngine(state_dir=str(tmp_path))
        loaded = engine2.load_state(state.sop_id)
        assert loaded.step_statuses["s1"] == StepStatus.REQUIREMENT_VERIFY
        assert loaded.step_statuses["s2"] == StepStatus.PENDING

    def test_list_sorted_by_recent(self, tmp_path):
        """list 按文件时间倒序"""
        engine = SOPEngine(state_dir=str(tmp_path))
        d1 = SOPDefinition(name="AAA", steps=[SOPStep(name="s1", id="s1")])
        d2 = SOPDefinition(name="BBB", steps=[SOPStep(name="s1", id="s1")])
        engine.create(d1)
        engine.create(d2)

        items = engine.list()
        assert items[0]["name"] == "BBB"  # 后创建的在前

    def test_state_dir_auto_created(self, tmp_path):
        """如果 state_dir 不存在，自动创建"""
        new_dir = tmp_path / "auto-create" / "subdir"
        engine = SOPEngine(state_dir=str(new_dir))
        assert new_dir.exists()

    def test_get_current_step_completed_sop(self, tmp_path):
        """SOP 全部完成后 get_current_step 返回 None"""
        engine = SOPEngine(state_dir=str(tmp_path))
        definition = SOPDefinition(
            name="完成",
            steps=[SOPStep(name="s1", id="s1")],
        )
        state = engine.create(definition)
        state = engine.advance(state, "s1")
        state = engine.verify_step(state, "s1", passed=True)
        step = engine.get_current_step(state)
        assert step is None

    def test_create_with_no_steps(self, tmp_path):
        """没有步骤的 definition 仍可创建"""
        engine = SOPEngine(state_dir=str(tmp_path))
        definition = SOPDefinition(name="空流程")
        state = engine.create(definition)
        assert state.sop_id.startswith("空流程-")
        assert state.current_step_index == 0

    def test_list_with_corrupted_file(self, tmp_path):
        """损坏的状态文件被跳过"""
        engine = SOPEngine(state_dir=str(tmp_path))
        # 创建有效状态
        definition = SOPDefinition(
            name="有效",
            steps=[SOPStep(name="s1", id="s1")],
        )
        state = engine.create(definition)

        # 写入一个损坏的文件
        bad_file = Path(tmp_path) / "corrupted.json"
        bad_file.write_text("not valid json", encoding="utf-8")

        items = engine.list()
        assert len(items) == 1  # 只有有效的那一个
        assert items[0]["sop_id"] == state.sop_id

    def test_load_with_bad_json_file(self, tmp_path):
        """损坏的 JSON 文件 load_state 返回 None"""
        engine = SOPEngine(state_dir=str(tmp_path))
        bad_file = Path(tmp_path) / "bad-state.json"
        bad_file.write_text("{invalid json", encoding="utf-8")

        result = engine.load_state("bad-state")
        assert result is None

    def test_advance_dag_with_missing_intermediate(self, tmp_path):
        """带复杂 DAG 的推进：中间步骤被阻塞时跳过

        advance 会将指定步骤标记 COMPLETED（即使之前是 BLOCKED），
        然后根据依赖关系推进到下一个可执行的步骤。
        """
        engine = SOPEngine(state_dir=str(tmp_path))
        steps = [
            SOPStep(name="s1", id="s1"),
            SOPStep(name="s2", id="s2", depends_on=["s1"]),
            SOPStep(name="s3", id="s3", depends_on=["s2"]),
        ]
        definition = SOPDefinition(name="复杂 DAG", steps=steps)
        state = engine.create(definition)

        state = engine.advance(state, "s1")  # s1 REQUIREMENT_VERIFY
        state = engine.verify_step(state, "s1", passed=True)  # s1 COMPLETED, 自动 s2 in_progress
        state = engine.block(state, "s2", "阻塞")  # 手动阻塞 s2
        state = engine.advance(state, "s2")  # advance 将已阻塞的 s2 标记 COMPLETED，然后推进到 s3
        assert state.step_statuses["s2"] == StepStatus.COMPLETED
        assert state.step_statuses["s3"] == StepStatus.IN_PROGRESS


# ======================================================================
# Sprint 13: recommend_next 测试
# ======================================================================


class TestRecommendNext:
    """测试 SOPEngine.recommend_next() 方法"""

    @pytest.mark.asyncio
    async def test_recommend_next_returns_dict(self, tmp_path):
        """mock httpx，验证返回结构包含 recommendation/recommended_sop/note"""
        from unittest.mock import patch, AsyncMock, MagicMock

        engine = SOPEngine(state_dir=str(tmp_path))

        # httpx.Response 的 json() 和 raise_for_status() 是同步方法
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "decision_card": {
                "phase": {"id": 2, "cycle": "development"},
                "risk_level": "low",
            },
            "recommended_agents": [
                {"name": "backend-developer", "activation_prompt": "implement feature"}
            ],
            "recommended_skills": [
                {"name": "api-design", "priority": "high"}
            ],
        }

        # client.post() 是 async，返回的 response 对象用 MagicMock
        mock_post = AsyncMock(return_value=mock_response)

        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__.return_value = mock_client
            mock_client.post = mock_post
            mock_client_cls.return_value = mock_client

            result = await engine.recommend_next("llm", "new feature")

        # 验证返回结构
        assert "recommendation" in result
        assert "recommended_sop" in result
        assert "recommended_agents" in result
        assert "recommended_skills" in result
        assert "note" in result

        # 验证 recommendation 字段
        rec = result["recommendation"]
        assert rec["phase"] == 2
        assert rec["cycle"] == "development"
        assert rec["risk_level"] == "low"

        # 验证 recommended_sop 字段
        sop = result["recommended_sop"]
        assert sop["name"] == "新功能开发 SOP"
        assert sop["steps_count"] > 0
        assert len(sop["steps"]) > 0

        # 验证 recommended_agents
        assert len(result["recommended_agents"]) == 1
        assert result["recommended_agents"][0]["name"] == "backend-developer"

        # 验证 recommended_skills
        assert len(result["recommended_skills"]) == 1
        assert result["recommended_skills"][0]["name"] == "api-design"
        assert result["recommended_skills"][0]["priority"] == "high"

        # 验证 note 包含人工确认提示
        assert "人工确认" in result["note"]

    @pytest.mark.asyncio
    async def test_recommend_next_gateway_down_returns_empty(self, tmp_path):
        """决策网关不可用时降级返回空推荐"""
        import httpx
        from unittest.mock import patch, AsyncMock

        engine = SOPEngine(state_dir=str(tmp_path))

        mock_post = AsyncMock(side_effect=httpx.ConnectError("Connection refused"))

        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__.return_value = mock_client
            mock_client.post = mock_post
            mock_client_cls.return_value = mock_client

            result = await engine.recommend_next("llm", "test task")

        # 降级返回空推荐
        assert "recommendation" in result
        assert "recommended_sop" in result
        assert "recommended_agents" in result
        assert "recommended_skills" in result
        assert "note" in result

        # 验证降级字段
        assert result["recommended_sop"]["steps_count"] == 0
        assert result["recommended_agents"] == []
        assert "不可用" in result["note"]

    @pytest.mark.asyncio
    async def test_recommend_next_research_phase(self, tmp_path):
        """Phase 0 推荐 design-research 模板，Phase 1 推荐 research 模板"""
        from unittest.mock import patch, AsyncMock, MagicMock

        engine = SOPEngine(state_dir=str(tmp_path))

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "decision_card": {
                "phase": {"id": 0, "cycle": "research"},
                "risk_level": "medium",
            },
            "recommended_agents": [],
            "recommended_skills": [],
        }

        mock_post = AsyncMock(return_value=mock_response)

        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__.return_value = mock_client
            mock_client.post = mock_post
            mock_client_cls.return_value = mock_client

            result = await engine.recommend_next("llm", "research topic")

        assert result["recommended_sop"]["name"] == "设计研讨 SOP"
        assert result["recommended_sop"]["steps_count"] == 8  # design-research.yaml 有 8 步
        assert result["recommendation"]["phase"] == 0

    @pytest.mark.asyncio
    async def test_recommend_next_refactor_phase(self, tmp_path):
        """Phase 5+ 推荐 refactor 模板"""
        from unittest.mock import patch, AsyncMock, MagicMock

        engine = SOPEngine(state_dir=str(tmp_path))

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "decision_card": {
                "phase": {"id": 5, "cycle": "refactor"},
                "risk_level": "high",
            },
            "recommended_agents": [],
            "recommended_skills": [],
        }

        mock_post = AsyncMock(return_value=mock_response)

        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__.return_value = mock_client
            mock_client.post = mock_post
            mock_client_cls.return_value = mock_client

            result = await engine.recommend_next("llm", "refactor module")

        assert result["recommended_sop"]["name"] == "重构任务 SOP"
        assert result["recommended_sop"]["steps_count"] == 5  # refactor.yaml 有 5 步
        assert result["recommendation"]["phase"] == 5
        assert result["recommendation"]["risk_level"] == "high"
