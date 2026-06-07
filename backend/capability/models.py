"""能力中心 Pydantic 数据模型"""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class CapabilityDef(BaseModel):
    """能力定义"""
    id: str = ""
    name: str
    display_name: str = ""
    capability_type: str = ""
    version: str = ""
    description: str = ""
    deploy_type: str = "remote_api"  # docker | process | remote_api
    endpoint_url: str = ""
    health_check_url: str = ""
    health_check_interval: int = 30
    resource_requirements: dict = Field(default_factory=dict)
    deploy_config: dict = Field(default_factory=dict)
    status: str = "offline"  # online | offline | degraded | error
    last_health_check_at: str = ""
    consecutive_failures: int = 0
    model_name: str = ""
    model_version: str = ""
    owner: str = ""
    docs_url: str = ""
    created_at: str = ""
    updated_at: str = ""


class CapabilityCall(BaseModel):
    """能力调用记录"""
    id: int = 0
    capability_id: str = ""
    capability_name: str = ""
    capability_type: str = ""
    request_body: str = ""  # JSON
    response_body: str = ""  # JSON
    status_code: int = 0
    error_message: str = ""
    duration_ms: int = 0
    input_size: int = 0
    output_size: int = 0
    cost: float = 0.0
    caller: str = ""
    source: str = "api"
    scribe_case_id: Optional[int] = None
    created_at: str = ""


class CapabilityHealthLog(BaseModel):
    """健康检查历史记录"""
    id: int = 0
    capability_id: str = ""
    status: str = ""  # online | offline | degraded
    response_time_ms: int = 0
    error_message: str = ""
    detail: str = "{}"  # JSON
    checked_at: str = ""


class CapabilityInvokeRequest(BaseModel):
    """能力调用请求"""
    input: dict[str, Any] = Field(default_factory=dict)
    params: Optional[dict[str, Any]] = None
    timeout_ms: int = 30000
    caller: str = ""


class CapabilityInvokeData(BaseModel):
    """能力调用返回数据"""
    result: dict[str, Any] = Field(default_factory=dict)
    meta: dict[str, Any] = Field(default_factory=dict)


class CapabilityInvokeResponse(BaseModel):
    """能力调用统一响应"""
    success: bool = False
    data: Optional[CapabilityInvokeData] = None
    error: Optional[dict[str, str]] = None


class CapabilityStats(BaseModel):
    """能力统计"""
    total_capabilities: int = 0
    online_count: int = 0
    offline_count: int = 0
    error_count: int = 0
    total_calls: int = 0
    total_cost: float = 0.0
    avg_duration_ms: float = 0.0
    by_type: dict[str, int] = Field(default_factory=dict)


class CapabilityCallQuery(BaseModel):
    """调用记录查询参数"""
    capability_id: Optional[str] = None
    capability_name: Optional[str] = None
    limit: int = 50
    offset: int = 0
