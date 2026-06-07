"""进程控制 — 启动/停止/重启项目子进程"""

import logging
import os
import signal
import subprocess
import sys
from pathlib import Path
from typing import Optional

from .models import MIPProject

logger = logging.getLogger("llm-router.mip.control")


def start_process(project: MIPProject) -> tuple[bool, str, Optional[int]]:
    """启动项目进程

    在项目目录下执行 start_command，返回 (成功, 消息, PID)。
    使用 subprocess.Popen 创建独立进程组，避免随父进程退出。
    """
    cmd = project.start_command
    if not cmd:
        return False, "没有配置启动命令", None

    work_dir = Path(project.project_path)
    if not work_dir.is_dir():
        return False, f"项目目录不存在: {project.project_path}", None

    try:
        # Windows: 使用 CREATE_NEW_PROCESS_GROUP 创建独立进程组
        extra = {}
        if sys.platform == "win32":
            extra["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP

        proc = subprocess.Popen(
            cmd,
            cwd=str(work_dir),
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            **extra,
        )
        logger.info("已启动项目 %s（PID %d）：%s", project.name, proc.pid, cmd)
        return True, f"已启动（PID {proc.pid}）", proc.pid
    except OSError as e:
        logger.error("启动项目 %s 失败: %s", project.name, e)
        return False, f"启动失败: {str(e)}", None


def stop_process(project: MIPProject, pid: Optional[int] = None) -> tuple[bool, str]:
    """停止项目进程

    如果有 PID 则杀指定进程，否则尝试 taskkill 项目名。
    """
    if pid:
        try:
            if sys.platform == "win32":
                subprocess.run(
                    ["taskkill", "/F", "/PID", str(pid)],
                    capture_output=True, text=True, timeout=5,
                )
            else:
                os.kill(pid, signal.SIGTERM)
            logger.info("已停止项目 %s（PID %d）", project.name, pid)
            return True, f"已停止（PID {pid}）"
        except (OSError, subprocess.TimeoutExpired) as e:
            logger.warning("停止项目 %s 失败: %s", project.name, e)
            return False, f"停止失败: {str(e)}"
    return False, "没有进程 PID"


def restart_process(project: MIPProject, pid: Optional[int] = None) -> tuple[bool, str, Optional[int]]:
    """重启项目进程"""
    if pid:
        stop_process(project, pid)
    return start_process(project)
