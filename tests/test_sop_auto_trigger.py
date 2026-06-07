"""SOP 自动触发引擎单元测试

覆盖 AutoTrigger 类：
- should_trigger: task_id/intent_label/不匹配/禁用
- match_template: 模板名匹配
- try_trigger: 实际创建 SOP 实例
"""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from backend.sop.auto_trigger import AutoTrigger
from backend.sop.schema import SOPDefinition, SOPStep, SOPState, StepStatus


class TestAutoTriggerShouldTrigger:
    """测试 AutoTrigger.should_trigger()"""

    def test_should_trigger_exact_match(self):
        """task_id 精确匹配时返回 True"""
        trigger = AutoTrigger(rules=[
            {"task_id": "deep-thinking", "template": "new-feature"},
            {"task_id": "code-generation", "template": "new-feature"},
        ], enabled=True)

        assert trigger.should_trigger("deep-thinking") is True
        assert trigger.should_trigger("code-generation") is True

    def test_should_trigger_intent_label(self):
        """intent_label 精确匹配时返回 True（优先级低于 task_id）"""
        trigger = AutoTrigger(rules=[
            {"task_id": "deep-thinking", "template": "new-feature"},
        ], enabled=True)

        # intent_label 匹配
        assert trigger.should_trigger("", "deep-thinking") is True

    def test_should_trigger_no_match(self):
        """task_id 和 intent_label 都不匹配时返回 False"""
        trigger = AutoTrigger(rules=[
            {"task_id": "deep-thinking", "template": "new-feature"},
        ], enabled=True)

        assert trigger.should_trigger("quick-response") is False
        assert trigger.should_trigger("quick-response", "code-generation") is False
        assert trigger.should_trigger("", "unknown-intent") is False

    def test_should_trigger_disabled(self):
        """enabled=False 时不触发"""
        trigger = AutoTrigger(rules=[
            {"task_id": "deep-thinking", "template": "new-feature"},
        ], enabled=False)

        assert trigger.should_trigger("deep-thinking") is False
        # 即使 task_id 匹配，disabled 时也不触发
        assert trigger.should_trigger("deep-thinking", "") is False

    def test_should_trigger_empty_args(self):
        """task_id 和 intent_label 都为空时返回 False"""
        trigger = AutoTrigger(enabled=True)
        assert trigger.should_trigger("") is False
        assert trigger.should_trigger("", "") is False


class TestAutoTriggerMatchTemplate:
    """测试 AutoTrigger.match_template()"""

    def test_match_template_returns_correct_name(self):
        """匹配成功时返回正确的模板名"""
        trigger = AutoTrigger(rules=[
            {"task_id": "deep-thinking", "template": "new-feature"},
            {"task_id": "code-generation", "template": "bug-fix"},
        ], enabled=True)

        assert trigger.match_template("deep-thinking") == "new-feature"
        assert trigger.match_template("code-generation") == "bug-fix"

    def test_match_template_intent_label_fallback(self):
        """intent_label 匹配时返回模板名（task_id 优先）"""
        trigger = AutoTrigger(rules=[
            {"task_id": "deep-thinking", "template": "new-feature"},
            {"task_id": "code-generation", "template": "bug-fix"},
        ], enabled=True)

        # task_id 优先匹配
        assert trigger.match_template("deep-thinking", "code-generation") == "new-feature"
        # task_id 不匹配时，fallback 到 intent_label
        assert trigger.match_template("quick-response", "deep-thinking") == "new-feature"

    def test_match_template_no_match_returns_none(self):
        """不匹配时返回 None"""
        trigger = AutoTrigger(rules=[
            {"task_id": "deep-thinking", "template": "new-feature"},
        ], enabled=True)

        assert trigger.match_template("quick-response") is None
        assert trigger.match_template("") is None
        assert trigger.match_template("quick-response", "") is None

    def test_match_template_empty_rules(self):
        """空规则列表时返回 None"""
        trigger = AutoTrigger(rules=[], enabled=True)

        assert trigger.match_template("deep-thinking") is None
        assert trigger.match_template("", "deep-thinking") is None


class TestAutoTriggerTryTrigger:
    """测试 AutoTrigger.try_trigger()"""

    @pytest.mark.asyncio
    async def test_try_trigger_success(self, tmp_path):
        """成功创建 SOP 实例时返回 sop_id 和 template"""
        # 准备 mock SOPEngine
        mock_sop_engine = MagicMock()
        mock_state = MagicMock()
        mock_state.sop_id = "new-feature-abc12345"
        mock_sop_engine.create.return_value = mock_state

        # mock load 返回一个有效的 SOPDefinition
        mock_definition = SOPDefinition(
            name="新功能开发",
            steps=[SOPStep(name="s1", id="s1")],
        )
        mock_sop_engine.load.return_value = mock_definition

        trigger = AutoTrigger(rules=[
            {"task_id": "deep-thinking", "template": "new-feature"},
        ], enabled=True)

        result = await trigger.try_trigger("deep-thinking", "", mock_sop_engine)

        assert result is not None
        assert result["sop_id"] == "new-feature-abc12345"
        assert result["template"] == "new-feature"
        mock_sop_engine.load.assert_called_once_with("new-feature")
        mock_sop_engine.create.assert_called_once_with(mock_definition)

    @pytest.mark.asyncio
    async def test_try_trigger_disabled(self, tmp_path):
        """disabled 时不触发"""
        mock_sop_engine = MagicMock()
        trigger = AutoTrigger(rules=[
            {"task_id": "deep-thinking", "template": "new-feature"},
        ], enabled=False)

        result = await trigger.try_trigger("deep-thinking", "", mock_sop_engine)
        assert result is None
        mock_sop_engine.load.assert_not_called()
        mock_sop_engine.create.assert_not_called()

    @pytest.mark.asyncio
    async def test_try_trigger_no_match(self, tmp_path):
        """task_id 不匹配时不触发"""
        mock_sop_engine = MagicMock()
        trigger = AutoTrigger(rules=[
            {"task_id": "deep-thinking", "template": "new-feature"},
        ], enabled=True)

        result = await trigger.try_trigger("quick-response", "", mock_sop_engine)
        assert result is None
        mock_sop_engine.load.assert_not_called()
        mock_sop_engine.create.assert_not_called()

    @pytest.mark.asyncio
    async def test_try_trigger_engine_none(self, tmp_path):
        """sop_engine 为 None 时不触发"""
        trigger = AutoTrigger(rules=[
            {"task_id": "deep-thinking", "template": "new-feature"},
        ], enabled=True)

        result = await trigger.try_trigger("deep-thinking", "", None)
        assert result is None

    @pytest.mark.asyncio
    async def test_try_trigger_exception_caught(self, tmp_path):
        """load 或 create 抛异常时返回 None（不阻塞）"""
        mock_sop_engine = MagicMock()
        mock_sop_engine.load.side_effect = FileNotFoundError("模板不存在")

        trigger = AutoTrigger(rules=[
            {"task_id": "deep-thinking", "template": "new-feature"},
        ], enabled=True)

        result = await trigger.try_trigger("deep-thinking", "", mock_sop_engine)
        assert result is None  # 异常被捕获，返回 None
        mock_sop_engine.load.assert_called_once_with("new-feature")

    @pytest.mark.asyncio
    async def test_try_trigger_with_intent_label(self, tmp_path):
        """通过 intent_label 触发成功"""
        mock_sop_engine = MagicMock()
        mock_state = MagicMock()
        mock_state.sop_id = "new-feature-def67890"
        mock_sop_engine.create.return_value = mock_state

        mock_definition = SOPDefinition(
            name="新功能开发",
            steps=[SOPStep(name="s1", id="s1")],
        )
        mock_sop_engine.load.return_value = mock_definition

        trigger = AutoTrigger(rules=[
            {"task_id": "deep-thinking", "template": "new-feature"},
        ], enabled=True)

        # task_id 不匹配，但 intent_label 匹配
        result = await trigger.try_trigger("quick-response", "deep-thinking", mock_sop_engine)

        assert result is not None
        assert result["sop_id"] == "new-feature-def67890"
        assert result["template"] == "new-feature"
        mock_sop_engine.load.assert_called_once_with("new-feature")
