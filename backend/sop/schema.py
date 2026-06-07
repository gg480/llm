"""SOP 数据模型 — 标准操作流程定义与状态"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class StepStatus(str, Enum):
    """步骤执行状态"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    BLOCKED = "blocked"
    REQUIREMENT_VERIFY = "requirement_verify"  # 需求验证阶段：开发完成后的暂停态，等待验证结果


@dataclass
class SOPStep:
    """SOP 步骤定义"""
    name: str
    id: str = ""
    agent: str = "assistant"
    depends_on: list[str] = field(default_factory=list)
    description: str = ""
    status: StepStatus = StepStatus.PENDING


@dataclass
class SOPDefinition:
    """SOP 定义"""
    name: str
    steps: list[SOPStep] = field(default_factory=list)
    description: str = ""


@dataclass
class SOPState:
    """SOP 执行状态"""
    sop_id: str = ""
    definition: SOPDefinition = field(default_factory=SOPDefinition)
    current_step_index: int = 0
    step_statuses: dict[str, StepStatus] = field(default_factory=dict)
    block_reasons: dict[str, str] = field(default_factory=dict)

    @property
    def progress_percentage(self) -> float:
        """计算进度百分比"""
        if not self.definition.steps:
            return 0.0
        completed = sum(
            1 for s in self.step_statuses.values()
            if s == StepStatus.COMPLETED
        )
        return round(completed / len(self.definition.steps) * 100, 1)

    def get_current_step(self) -> Optional[SOPStep]:
        """获取当前步骤"""
        if self.current_step_index >= len(self.definition.steps):
            return None
        return self.definition.steps[self.current_step_index]
