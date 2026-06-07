from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class ConstraintType(str, Enum):
    EXPLICIT = "explicit"   # 用户明确表达的约束
    IMPLICIT = "implicit"   # 推断的约束（标记待验证）


class PainPoint(BaseModel):
    """用户痛点描述"""
    id: str = Field("", description="痛点唯一标识")
    description: str = Field(description="用户痛点描述")
    scenario: str = Field("", description="什么场景下遇到")
    severity: str = Field("medium", description="严重程度：high / medium / low")


class TargetBehavior(BaseModel):
    """用 Given-When-Then 格式描述目标行为"""
    given: str = Field(description="Given 前置条件")
    when: str = Field(description="When 用户动作")
    then: str = Field(description="Then 系统行为")
    value: str = Field("", description="期望的用户价值")


class Constraint(BaseModel):
    """约束条件"""
    type: ConstraintType = ConstraintType.EXPLICIT
    description: str = Field(description="约束描述")
    is_must: bool = Field(True, description="True=MUST NOT, False=建议性约束")
    is_verified: bool = Field(True, description="是否已验证（implicit 约束初始为 False）")
    verified: bool = Field(False, description="推断约束的验证标记，初始为 False")


class NonGoal(BaseModel):
    """明确不做的事"""
    description: str = Field(description="明确不做的事")
    reason: str = Field("", description="为什么不做")


class SuccessCriterion(BaseModel):
    """可验证的验收标准"""
    description: str = Field(description="可验证的验收标准")
    verification_method: str = Field("", description="如何验证")


class RequirementContract(BaseModel):
    """铁锚框架核心数据模型：将用户原始需求结构化为契约"""

    model_config = {"frozen": True}

    id: str = Field(default_factory=lambda: f"req-{uuid.uuid4().hex[:12]}", description="契约唯一标识")
    user_raw_input: str = Field(description="用户原始描述，不可改写（frozen 保护）")
    extracted_pain_points: list[PainPoint] = Field(default_factory=list, description="提取的用户痛点列表")
    target_behaviors: list[TargetBehavior] = Field(default_factory=list, description="Given-When-Then 目标行为定义")
    explicit_constraints: list[Constraint] = Field(default_factory=list, description="用户明确表达的约束条件")
    implicit_constraints: list[Constraint] = Field(default_factory=list, description="推断的约束条件（每条 verified 默认为 False）")
    non_goals: list[NonGoal] = Field(default_factory=list, description="明确不做的事")
    success_criteria: list[SuccessCriterion] = Field(default_factory=list, description="可验证的验收标准")
    mode: str = Field("L3", description="开发模式：L1 / L2 / L3 / L4")
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat(), description="创建时间（ISO 格式）")
    version: int = Field(1, description="契约版本号")
