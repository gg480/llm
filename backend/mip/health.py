"""服务探活 — 端口 Ping + HTTP 健康检查 + 端口冲突处理"""

import asyncio
import logging
import socket
import subprocess
from typing import Optional

import httpx

from .models import MIPProjectStatus

logger = logging.getLogger("llm-router.mip.health")


def ping_port(host: str = "127.0.0.1", port: int = 0, timeout: float = 2.0) -> bool:
    """端口 Ping — 用 socket 检测端口是否开放"""
    if not port:
        return False
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except (OSError, socket.timeout):
        return False


async def check_http(url: str, timeout: float = 5.0) -> tuple[bool, int]:
    """HTTP 健康检查 — 发送 GET 请求，返回 (是否健康, 状态码)"""
    if not url:
        return False, 0
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.get(url)
            return resp.is_success, resp.status_code
    except (httpx.HTTPError, OSError):
        return False, 0


def check_single(project: dict) -> MIPProjectStatus:
    """对单个项目执行探活，返回实时状态"""
    port = project.get("port")
    health_url = project.get("health_check_url", "") or ""

    status = MIPProjectStatus()
    status.last_check_at = __import__("datetime").datetime.now(
        __import__("datetime").timezone.utc
    ).strftime("%Y-%m-%dT%H:%M:%SZ")

    # 1) 端口检测
    if port:
        port_ok = ping_port(port=port)
        if port_ok:
            status.port_status = "running"
        else:
            # 检测是否端口冲突（被其他进程占用）
            conflict = detect_port_conflict(port)
            if conflict:
                status.port_status = "error"
                status.port_conflict = True
                status.error_message = f"端口 {port} 被进程 {conflict} 占用"
            else:
                status.port_status = "stopped"
    else:
        status.port_status = "stopped"

    # 2) HTTP 健康检查
    if health_url:
        healthy, code = asyncio.run(check_http(health_url))
        status.http_healthy = healthy
        if not healthy and status.port_status == "running":
            status.error_message = f"HTTP 检查失败 (状态码 {code})"

    return status


def check_all(projects: list[dict]) -> dict[str, MIPProjectStatus]:
    """批量探活所有项目"""
    results = {}
    for p in projects:
        results[p["id"]] = check_single(p)
    return results


def detect_port_conflict(port: int) -> Optional[int]:
    """检测端口是否被占用，返回占用进程 PID"""
    try:
        result = subprocess.run(
            ["netstat", "-ano"],
            capture_output=True, text=True, timeout=5,
        )
        # 解析 netstat 输出：
        #  TCP    0.0.0.0:9433    0.0.0.0:0    LISTENING    12345
        pattern = rf"TCP\s+.*?:{port}\s+.*?LISTENING\s+(\d+)"
        import re
        m = re.search(pattern, result.stdout)
        if m:
            return int(m.group(1))
    except (subprocess.TimeoutExpired, OSError, ValueError):
        pass
    return None


def kill_port_owner(port: int) -> tuple[bool, str]:
    """释放端口 — 通过 taskkill 杀掉占用进程（需要管理员权限）"""
    pid = detect_port_conflict(port)
    if not pid:
        return False, f"端口 {port} 未被占用"

    try:
        result = subprocess.run(
            ["taskkill", "/F", "/PID", str(pid)],
            capture_output=True, text=True, timeout=5,
        )
        if result.returncode == 0:
            logger.warning("已释放端口 %d（PID %d）", port, pid)
            return True, f"已释放端口 {port}（PID {pid}）"
        else:
            return False, f"释放失败：{result.stderr.strip()}"
    except (subprocess.TimeoutExpired, OSError) as e:
        return False, f"释放异常：{str(e)}"
