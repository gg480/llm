"""SOP Schema 单元测试

覆盖 StepStatus 枚举、SOPStep/SOPDefinition/SOPState 创建、
progress_percentage 计算、get_current_step。
"""
import pytest

from backend.sop.schema import SOPStep, SOPDefinition, SOPState, StepStatus


class TestStepStatus:
    def test_enum_values(self):
        assert StepStatus.PENDING.value == "pending"
        assert StepStatus.IN_PROGRESS.value == "in_progress"
        assert StepStatus.COMPLETED.value == "completed"
        assert StepStatus.BLOCKED.value == "blocked"

    def test_string_comparison(self):
        assert StepStatus.PENDING == "pending"

    def test_all_members(self):
        assert len(StepStatus) == 5


class TestSOPStep:
    def test_minimal_creation(self):
        step = SOPStep(name="测试步骤")
        assert step.name == "测试步骤"
        assert step.id == ""
        assert step.agent == "assistant"
        assert step.depends_on == []
        assert step.description == ""
        assert step.status == StepStatus.PENDING

    def test_full_creation(self):
        step = SOPStep(
            name="代码审查",
            id="code-review",
            agent="架构师",
            depends_on=["fix-development"],
            description="审查代码质量",
            status=StepStatus.IN_PROGRESS,
        )
        assert step.name == "代码审查"
        assert step.id == "code-review"
        assert step.agent == "架构师"
        assert step.depends_on == ["fix-development"]
        assert step.description == "审查代码质量"
        assert step.status == StepStatus.IN_PROGRESS

    def test_default_depends_on_is_empty_list(self):
        """depends_on 默认为空列表，不共享引用"""
        step1 = SOPStep(name="s1")
        step2 = SOPStep(name="s2")
        step1.depends_on.append("something")
        assert step2.depends_on == []


class TestSOPDefinition:
    def test_minimal_creation(self):
        definition = SOPDefinition(name="测试 SOP")
        assert definition.name == "测试 SOP"
        assert definition.steps == []
        assert definition.description == ""

    def test_with_steps(self):
        steps = [
            SOPStep(name="需求分析", id="req"),
            SOPStep(name="开发", id="dev", depends_on=["req"]),
        ]
        definition = SOPDefinition(name="新功能开发", steps=steps, description="标准流程")
        assert definition.name == "新功能开发"
        assert len(definition.steps) == 2
        assert definition.description == "标准流程"

    def test_step_order_preserved(self):
        steps = [
            SOPStep(name="第一步", id="s1"),
            SOPStep(name="第二步", id="s2"),
            SOPStep(name="第三步", id="s3"),
        ]
        definition = SOPDefinition(name="有序测试", steps=steps)
        assert definition.steps[0].name == "第一步"
        assert definition.steps[1].name == "第二步"
        assert definition.steps[2].name == "第三步"


class TestSOPState:
    def test_minimal_creation(self):
        # SOPDefinition 的 name 是必填字段，需要显式传入
        state = SOPState(definition=SOPDefinition(name="empty"))
        assert state.sop_id == ""
        assert state.current_step_index == 0
        assert state.step_statuses == {}
        assert state.block_reasons == {}

    def test_progress_percentage_empty(self):
        state = SOPState(definition=SOPDefinition(name="empty"))
        assert state.progress_percentage == 0.0

    def test_progress_percentage_no_steps(self):
        state = SOPState(definition=SOPDefinition(name="empty"))
        assert state.progress_percentage == 0.0

    def test_progress_percentage_all_pending(self):
        steps = [SOPStep(name="s1"), SOPStep(name="s2"), SOPStep(name="s3")]
        definition = SOPDefinition(name="test", steps=steps)
        state = SOPState(definition=definition, step_statuses={
            "s1": StepStatus.PENDING,
            "s2": StepStatus.PENDING,
            "s3": StepStatus.PENDING,
        })
        assert state.progress_percentage == 0.0

    def test_progress_percentage_half_done(self):
        steps = [SOPStep(name="s1"), SOPStep(name="s2"), SOPStep(name="s3"), SOPStep(name="s4")]
        definition = SOPDefinition(name="test", steps=steps)
        state = SOPState(definition=definition, step_statuses={
            "s1": StepStatus.COMPLETED,
            "s2": StepStatus.COMPLETED,
            "s3": StepStatus.PENDING,
            "s4": StepStatus.PENDING,
        })
        assert state.progress_percentage == 50.0

    def test_progress_percentage_all_completed(self):
        steps = [SOPStep(name="s1"), SOPStep(name="s2")]
        definition = SOPDefinition(name="test", steps=steps)
        state = SOPState(definition=definition, step_statuses={
            "s1": StepStatus.COMPLETED,
            "s2": StepStatus.COMPLETED,
        })
        assert state.progress_percentage == 100.0

    def test_progress_percentage_no_steps_definition(self):
        """没有 step 的 definition 进度 0"""
        definition = SOPDefinition(name="empty")
        state = SOPState(definition=definition)
        assert state.progress_percentage == 0.0

    def test_get_current_step_valid(self):
        steps = [SOPStep(name="第一步"), SOPStep(name="第二步")]
        definition = SOPDefinition(name="test", steps=steps)
        state = SOPState(definition=definition, current_step_index=0)
        step = state.get_current_step()
        assert step is not None
        assert step.name == "第一步"

    def test_get_current_step_out_of_bounds(self):
        steps = [SOPStep(name="第一步")]
        definition = SOPDefinition(name="test", steps=steps)
        state = SOPState(definition=definition, current_step_index=5)
        step = state.get_current_step()
        assert step is None

    def test_get_current_step_negative_index(self):
        """负索引时 Python 负索引规则生效，返回最后一个步骤"""
        steps = [SOPStep(name="第一步"), SOPStep(name="第二步")]
        state = SOPState(definition=SOPDefinition(name="test", steps=steps), current_step_index=-1)
        step = state.get_current_step()
        # Python 中 -1 >= len(steps) 为 False（-1 >= 2 为 False），所以返回 steps[-1]
        assert step is not None
        assert step.name == "第二步"

    def test_progress_percentage_with_blocked(self):
        """BLOCKED 不计入 completed"""
        steps = [SOPStep(name="s1"), SOPStep(name="s2"), SOPStep(name="s3")]
        definition = SOPDefinition(name="test", steps=steps)
        state = SOPState(definition=definition, step_statuses={
            "s1": StepStatus.COMPLETED,
            "s2": StepStatus.BLOCKED,
            "s3": StepStatus.PENDING,
        })
        assert state.progress_percentage == pytest.approx(33.3, abs=0.2)

    def test_sop_id_custom(self):
        state = SOPState(sop_id="custom-id-1234", definition=SOPDefinition(name="test"))
        assert state.sop_id == "custom-id-1234"

    def test_block_reasons_storage(self):
        state = SOPState(
            block_reasons={"step-1": "依赖未就绪"},
            definition=SOPDefinition(name="test"),
        )
        assert state.block_reasons["step-1"] == "依赖未就绪"

    def test_step_statuses_dict(self):
        state = SOPState(
            step_statuses={
                "step-1": StepStatus.IN_PROGRESS,
                "step-2": StepStatus.PENDING,
            },
            definition=SOPDefinition(name="test"),
        )
        assert state.step_statuses["step-1"] == StepStatus.IN_PROGRESS
        assert state.step_statuses["step-2"] == StepStatus.PENDING

    def test_full_sop_with_definition_and_state(self):
        """完整创建 SOPDefinition + SOPState 的集成场景"""
        steps = [
            SOPStep(name="需求分析", id="req", agent="产品经理"),
            SOPStep(name="开发", id="dev", agent="后端工程师", depends_on=["req"]),
            SOPStep(name="测试", id="test", agent="测试工程师", depends_on=["dev"]),
        ]
        definition = SOPDefinition(name="完整流程", steps=steps, description="端到端流程")
        state = SOPState(
            sop_id="full-flow-abc123",
            definition=definition,
            current_step_index=1,
            step_statuses={
                "req": StepStatus.COMPLETED,
                "dev": StepStatus.IN_PROGRESS,
                "test": StepStatus.PENDING,
            },
        )
        assert state.sop_id == "full-flow-abc123"
        assert state.progress_percentage == pytest.approx(33.3, abs=0.2)
        current = state.get_current_step()
        assert current is not None
        assert current.name == "开发"

    def test_progress_rounding(self):
        """保证进度四舍五入到一位小数"""
        steps = [SOPStep(name=f"s{i}") for i in range(7)]
        definition = SOPDefinition(name="test", steps=steps)
        state = SOPState(definition=definition, step_statuses={
            f"s{i}": StepStatus.COMPLETED for i in range(2)
        })
        # 2/7 = 28.57... -> 28.6
        assert state.progress_percentage == 28.6
