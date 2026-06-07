"""反馈数据采集路由 — 接收部署项目的操作日志和体验反馈数据"""

import logging
from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field

logger = logging.getLogger("llm-router.feedback")

router = APIRouter(prefix="/api/v2/feedback", tags=["feedback"])


class FeedbackEvent(BaseModel):
    """反馈事件数据结构"""
    project_id: str = Field(..., description="部署项目的ID")
    event_type: str = Field(
        ...,
        description="事件类型：operation_chain（操作链）/ experience_mark（体验标记）/ error_report（错误报告）",
    )
    user_action_sequence: list[dict] = Field(
        default_factory=list, description="用户操作链序列"
    )
    waiting_time_ms: Optional[float] = Field(
        None, description="等待时间（毫秒）"
    )
    context: dict = Field(default_factory=dict, description="上下文信息")


class FeedbackResponse(BaseModel):
    """反馈响应结构"""
    status: str = "received"
    feedback_id: str


class UserAnnotation(BaseModel):
    """用户标注数据结构"""
    project_id: str = Field(..., description="项目ID")
    target_feature: str = Field(..., description="被评价的功能/页面")
    rating: str = Field(..., description="评价：smooth / friction / skip")
    context: dict = Field(default_factory=dict, description="上下文信息")
    source: str = Field("in_app", description="标注来源：in_app / sprint_review / manual")


@router.post("/ops-logs", response_model=FeedbackResponse)
async def receive_ops_logs(event: FeedbackEvent):
    """接收部署项目的操作日志和反馈数据（主动上报）

    后续 Sprint 实现入库到 cases 表，当前仅做日志记录。
    """
    logger.info(
        "收到反馈: project=%s type=%s actions=%d wait_ms=%s",
        event.project_id,
        event.event_type,
        len(event.user_action_sequence),
        event.waiting_time_ms,
    )
    # 使用 id 的 hash 生成简易反馈 ID，后续 Sprint 改为 UUID 入库
    return FeedbackResponse(feedback_id=f"fb-{id(event)}")


@router.post("/annotations", response_model=FeedbackResponse)
async def receive_annotation(annotation: UserAnnotation):
    """接收用户对功能的体验标注"""
    logger.info(
        "收到标注: project=%s feature=%s rating=%s",
        annotation.project_id,
        annotation.target_feature,
        annotation.rating,
    )
    return FeedbackResponse(feedback_id=f"ann-{id(annotation)}")


@router.get("/annotations/summary")
async def annotation_summary(project_id: str = "", days: int = 7):
    """返回标注汇总（后续Sprint实现真实统计）"""
    return {
        "success": True,
        "data": {
            "project_id": project_id,
            "days": days,
            "total_annotations": 0,
            "smooth_rate": 0.0,
            "friction_rate": 0.0,
            "top_friction_features": [],
            "data_available": False,
            "note": "placeholder - real aggregation pending",
        },
    }


@router.get("/health")
async def feedback_health():
    """反馈服务健康检查"""
    return {"status": "ok", "service": "feedback-collector"}
