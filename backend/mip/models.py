"""MIP 数据模型定义"""

from pydantic import BaseModel
from typing import Optional


class MIPProjectCreate(BaseModel):
    """创建项目请求"""
    name: str
    project_path: str
    description: str = ""
    start_command: str = ""
    port: Optional[int] = None
    secondary_ports: list[int] = []
    health_check_url: str = ""


class MIPProjectUpdate(BaseModel):
    """更新项目请求（所有字段可选）"""
    name: Optional[str] = None
    description: Optional[str] = None
    start_command: Optional[str] = None
    port: Optional[int] = None
    secondary_ports: Optional[list[int]] = None
    health_check_url: Optional[str] = None


class MIPProject(BaseModel):
    """MIP 项目完整数据"""
    id: str
    name: str
    description: str
    project_path: str
    start_command: str
    port: Optional[int] = None
    secondary_ports: list[int] = []
    auto_detected: bool = False
    health_check_url: str = ""
    fingerprint: str = ""
    understood: bool = False
    last_call_time: Optional[str] = None
    created_at: str
    updated_at: str


class MIPProjectStatus(BaseModel):
    """项目运行时状态（不持久化，实时计算）"""
    port_status: str = "stopped"  # running | stopped | error
    pid: Optional[int] = None
    port_conflict: bool = False
    http_healthy: Optional[bool] = None
    last_check_at: Optional[str] = None
    error_message: str = ""


class MIPProjectCard(BaseModel):
    """项目卡片（展示用，含实时状态）"""
    id: str
    name: str
    description: str
    project_path: str
    port_status: str  # running / stopped / error
    start_command: str
    last_call_time: Optional[str]
    has_detail_in_llm: bool
    llm_project_id: Optional[str] = None


class MIPScanResult(BaseModel):
    """扫描结果"""
    new_projects: list[MIPProject]
    removed_projects: list[str]
    updated_projects: list[str]
    total_scanned: int


class MIPInvocation(BaseModel):
    """调用→项目映射记录"""
    id: int
    project_path: str
    project_name: str
    source: str  # trae | mcp | manual
    intent: str = ""
    call_time: str
    duration_ms: int = 0


class MIPErrorPattern(BaseModel):
    """错误模式聚合"""
    id: int
    project_id: str
    error_signature: str
    count: int
    first_seen: str
    last_seen: str
    sample_messages: list[str]
    status: str = "active"  # active | resolved


class MIPEvent(BaseModel):
    """项目事件日志"""
    id: int
    project_id: str
    event_type: str  # health_check | start | stop | error | scan
    detail: str = "{}"
    created_at: str
