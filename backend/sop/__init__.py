"""SOP 引擎 — 标准操作流程管理

提供 SOP 定义加载、执行状态管理、进度跟踪等功能。
支持基于 YAML 模板的流程化任务编排。

Public API:
    - SOPEngine: SOP 执行引擎
    - SOPDefinition, SOPStep, SOPState, StepStatus: 数据模型
"""
from .schema import SOPDefinition, SOPStep, SOPState, StepStatus
from .engine import SOPEngine
from .auto_trigger import AutoTrigger

__all__ = [
    "SOPEngine",
    "SOPDefinition",
    "SOPStep",
    "SOPState",
    "StepStatus",
    "AutoTrigger",
]
