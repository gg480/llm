"""MIP REST API 路由 — 18 个端点，挂载到 /api/v1/mip/"""

from fastapi import APIRouter, HTTPException
from typing import Optional

from .models import (
    MIPProjectCreate,
    MIPProjectUpdate,
    MIPProjectCard,
    MIPProjectStatus,
    MIPScanResult,
)
from . import MIPManager

router = APIRouter(prefix="/api/v1/mip")


def _get_mgr() -> MIPManager:
    """获取全局 MIPManager 实例"""
    from . import mip_manager as mgr
    if mgr is None:
        raise HTTPException(503, "MIP Manager 未初始化")
    return mgr


# ── 项目 CRUD（6 个端点） ──

@router.get("/projects")
def list_projects():
    """获取项目卡片列表（含实时探活状态）"""
    return {"success": True, "data": _get_mgr().list_cards()}


@router.post("/projects")
def create_project(data: MIPProjectCreate):
    """手动注册项目"""
    return {"success": True, "data": _get_mgr().create_project(data)}


@router.get("/projects/{project_id}")
def get_project(project_id: str):
    """获取单个项目详情 + 实时状态"""
    mgr = _get_mgr()
    project = mgr.get_project(project_id)
    if not project:
        raise HTTPException(404, "项目不存在")
    status = mgr.check_single_project(project_id)
    return {"success": True, "data": project, "status": status}


@router.put("/projects/{project_id}")
def update_project(project_id: str, data: MIPProjectUpdate):
    """更新项目信息"""
    updated = _get_mgr().update_project(project_id, data)
    if not updated:
        raise HTTPException(404, "项目不存在")
    return {"success": True, "data": updated}


@router.delete("/projects/{project_id}")
def delete_project(project_id: str):
    """删除项目"""
    ok = _get_mgr().delete_project(project_id)
    if not ok:
        raise HTTPException(404, "项目不存在")
    return {"success": True, "data": {"deleted": True}}


# ── 扫描（1 个端点） ──

@router.post("/scan")
def scan_projects():
    """触发自动扫描工作目录"""
    result = _get_mgr().scan_and_discover()
    return {"success": True, "data": result}


# ── 探活（2 个端点） ──

@router.get("/health")
def health_check_all():
    """批量探活所有项目"""
    return {"success": True, "data": _get_mgr().check_all_projects()}


@router.get("/projects/{project_id}/health")
def health_check_single(project_id: str):
    """探活单个项目"""
    return {"success": True, "data": _get_mgr().check_single_project(project_id)}


# ── 进程控制（3 个端点） ──

@router.post("/projects/{project_id}/start")
def start_project(project_id: str):
    """启动项目"""
    mgr = _get_mgr()
    ok, msg, pid = mgr.start_project(project_id)
    return {"success": ok, "data": {"message": msg, "pid": pid}}


@router.post("/projects/{project_id}/stop")
def stop_project(project_id: str):
    """停止项目"""
    mgr = _get_mgr()
    ok, msg = mgr.stop_project(project_id)
    return {"success": ok, "data": {"message": msg}}


@router.post("/projects/{project_id}/restart")
def restart_project(project_id: str):
    """重启项目"""
    mgr = _get_mgr()
    ok, msg, pid = mgr.restart_project(project_id)
    return {"success": ok, "data": {"message": msg, "pid": pid}}


# ── 调用映射（2 个端点） ──

@router.get("/invocations")
def list_invocations(project_path: Optional[str] = None, limit: int = 50):
    """查询调用→项目映射记录"""
    return {"success": True, "data": _get_mgr().list_invocations(project_path, limit)}


@router.post("/invocations")
def record_invocation(project_path: str, project_name: str,
                      source: str = "manual", intent: str = ""):
    """记录一次调用映射"""
    rid = _get_mgr().record_invocation(project_path, project_name, source, intent)
    return {"success": True, "data": {"id": rid}}


# ── 错误模式（2 个端点） ──

@router.get("/errors")
def list_errors(project_id: Optional[str] = None, status: Optional[str] = None):
    """获取错误模式聚合"""
    return {"success": True, "data": _get_mgr().list_errors(project_id, status)}


@router.post("/errors/{error_id}/resolve")
def resolve_error(error_id: int):
    """标记错误已解决"""
    ok = _get_mgr().resolve_error(error_id)
    return {"success": ok, "data": {"resolved": ok}}


# ── 事件日志（1 个端点） ──

@router.get("/events")
def list_events(project_id: Optional[str] = None,
                event_type: Optional[str] = None, limit: int = 50):
    """查询事件日志"""
    return {"success": True, "data": _get_mgr().list_events(project_id, event_type, limit)}


# ── 跨系统穿透（1 个端点） ──

@router.get("/llm-link/{project_path:path}")
def get_llm_link(project_path: str):
    """按路径查询 LLM 项目关联"""
    link = _get_mgr().get_llm_link(project_path)
    if not link:
        raise HTTPException(404, "未找到关联项目")
    return {"success": True, "data": link}
