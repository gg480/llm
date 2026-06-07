"""MIP (Multi-Project Management) 模块

统一管理 d:/02工作 下的所有项目，提供：
- 项目自动发现 + 手动注册
- 服务探活（端口 Ping + HTTP health check）
- 一键启停（进程管理）
- 调用→项目映射
- 错误模式聚合

MIPManager 是模块入口，聚合 store/discovery/health/control 子模块。
"""

import asyncio
import logging
from typing import Optional

from .models import (
    MIPEvent,
    MIPErrorPattern,
    MIPInvocation,
    MIPProject,
    MIPProjectCard,
    MIPProjectCreate,
    MIPProjectStatus,
    MIPProjectUpdate,
    MIPScanResult,
)
from .store import MIPStore
from .discovery import scan_workspace as _scan_workspace
from .health import check_single as _check_single
from .health import check_all as _check_all
from .health import ping_port, detect_port_conflict, kill_port_owner
from . import control as _control

logger = logging.getLogger("llm-router.mip")

# 全局单例
mip_manager: Optional["MIPManager"] = None


class MIPManager:
    """MIP 管理器 — 聚合 store/discovery/health/control"""

    def __init__(self, db_path: str = "~/.llm-router/mip.db"):
        self.store = MIPStore(db_path)
        self._health_scheduler: Optional[asyncio.Task] = None
        logger.info("MIP Manager 已初始化")

    # ── 项目 CRUD ──

    def list_projects(self) -> list[MIPProject]:
        return self.store.list_projects()

    def get_project(self, project_id: str) -> Optional[MIPProject]:
        return self.store.get_project(project_id)

    def create_project(self, data: MIPProjectCreate) -> MIPProject:
        return self.store.create_project(data)

    def update_project(self, project_id: str, data: MIPProjectUpdate) -> Optional[MIPProject]:
        return self.store.update_project(project_id, data)

    def delete_project(self, project_id: str) -> bool:
        return self.store.delete_project(project_id)

    # ── 卡片列表（含实时状态） ──

    def list_cards(self) -> list[MIPProjectCard]:
        """返回项目卡片列表（每个项目附带实时探活状态）"""
        projects = self.store.list_projects()
        cards = []
        for p in projects:
            status = self.check_single_project(p.id)
            cards.append(MIPProjectCard(
                id=p.id,
                name=p.name,
                description=p.description,
                project_path=p.project_path,
                port_status=status.port_status,
                start_command=p.start_command,
                last_call_time=p.last_call_time,
                has_detail_in_llm=True,  # 关联到 LLM 项目管理
                llm_project_id=p.id,
            ))
        return cards

    # ── 扫描 ──

    def scan_and_discover(self) -> MIPScanResult:
        """扫描工作目录，自动添加新项目"""
        found = _scan_workspace()
        existing = {p.project_path for p in self.store.list_projects()}

        new_projects = []
        for data in found:
            fp = _build_simple_fingerprint(data.project_path)
            project = self.store.upsert_scanned_project(data, fp)
            if data.project_path not in existing:
                new_projects.append(project)

        return MIPScanResult(
            new_projects=new_projects,
            removed_projects=[],
            updated_projects=[],
            total_scanned=len(found),
        )

    # ── 探活 ──

    def check_single_project(self, project_id: str) -> MIPProjectStatus:
        """探活单个项目"""
        project = self.store.get_project(project_id)
        if not project:
            return MIPProjectStatus(error_message="项目不存在")
        return _check_single({
            "id": project.id,
            "port": project.port,
            "health_check_url": project.health_check_url,
        })

    def check_all_projects(self) -> dict[str, MIPProjectStatus]:
        """批量探活所有项目"""
        projects = self.store.list_projects()
        return _check_all([
            {"id": p.id, "port": p.port, "health_check_url": p.health_check_url}
            for p in projects
        ])

    # ── 进程控制 ──

    def start_project(self, project_id: str) -> tuple[bool, str, Optional[int]]:
        project = self.store.get_project(project_id)
        if not project:
            return False, "项目不存在", None
        ok, msg, pid = _control.start_process(project)
        if ok:
            self.store.record_event(project_id, "start", {"pid": pid})
        return ok, msg, pid

    def stop_project(self, project_id: str, pid: Optional[int] = None) -> tuple[bool, str]:
        project = self.store.get_project(project_id)
        if not project:
            return False, "项目不存在"
        ok, msg = _control.stop_process(project, pid)
        if ok:
            self.store.record_event(project_id, "stop", {"pid": pid})
        return ok, msg

    def restart_project(self, project_id: str, pid: Optional[int] = None) -> tuple[bool, str, Optional[int]]:
        project = self.store.get_project(project_id)
        if not project:
            return False, "项目不存在", None
        ok, msg, new_pid = _control.restart_process(project, pid)
        if ok:
            self.store.record_event(project_id, "restart", {"old_pid": pid, "new_pid": new_pid})
        return ok, msg, new_pid

    # ── 调用记录 ──

    def record_invocation(self, project_path: str, project_name: str,
                          source: str = "manual", intent: str = "") -> int:
        return self.store.record_invocation(project_path, project_name, source, intent)

    def list_invocations(self, project_path: Optional[str] = None,
                         limit: int = 50) -> list[MIPInvocation]:
        return self.store.list_invocations(project_path, limit)

    # ── 错误模式 ──

    def list_errors(self, project_id: Optional[str] = None,
                    status: Optional[str] = None) -> list[MIPErrorPattern]:
        return self.store.list_errors(project_id, status)

    def resolve_error(self, error_id: int) -> bool:
        return self.store.resolve_error(error_id)

    # ── 事件日志 ──

    def list_events(self, project_id: Optional[str] = None,
                    event_type: Optional[str] = None,
                    limit: int = 50) -> list[MIPEvent]:
        return self.store.list_events(project_id, event_type, limit)

    # ── 跨系统关联 ──

    def get_llm_link(self, project_path: str) -> Optional[dict]:
        return self.store.get_llm_link(project_path)

    # ── 定时调度 ──

    def start_health_scheduler(self, interval: int = 30):
        """启动后台探活调度器（每 interval 秒轮询一次）"""
        if self._health_scheduler and not self._health_scheduler.done():
            return
        self._health_scheduler = asyncio.create_task(self._health_loop(interval))

    def stop_health_scheduler(self):
        if self._health_scheduler and not self._health_scheduler.done():
            self._health_scheduler.cancel()

    async def _health_loop(self, interval: int):
        while True:
            try:
                self.check_all_projects()
            except Exception as e:
                logger.warning("探活调度异常: %s", e)
            await asyncio.sleep(interval)


def _build_simple_fingerprint(project_path: str) -> str:
    """构建简单的目录指纹（用于增量扫描判断）"""
    import hashlib
    import os
    hasher = hashlib.md5()
    path = project_path
    if not os.path.isdir(path):
        return ""
    try:
        for root, dirs, files in os.walk(path):
            dirs[:] = [d for d in dirs if not d.startswith((".", "node_modules", "__pycache__"))]
            for f in sorted(files):
                fp = os.path.join(root, f)
                try:
                    mtime = os.path.getmtime(fp)
                    hasher.update(f"{fp}:{mtime}".encode())
                except OSError:
                    pass
        return hasher.hexdigest()[:16]
    except OSError:
        return ""


__all__ = [
    "MIPManager",
    "mip_manager",
    "MIPProject", "MIPProjectCreate", "MIPProjectUpdate",
    "MIPProjectCard", "MIPProjectStatus", "MIPScanResult",
    "MIPInvocation", "MIPErrorPattern", "MIPEvent",
]
