"""本地进程管理

负责能力后端的进程生命周期管理：
- spawn: 启动子进程
- is_running: 检查进程是否存活
- stop: 停止进程
- restart: 重启进程
- find_by_port: 按端口查找进程
"""

import logging
import os
import signal
import subprocess
import time
from typing import Any, Optional

logger = logging.getLogger("llm-router.capability.deploy.process")


class ProcessManager:
    """本地进程管理"""

    def spawn(self, command: str, args: Optional[list] = None,
              env: Optional[dict] = None, cwd: Optional[str] = None,
              **kwargs) -> dict:
        """启动子进程

        Args:
            command: 可执行文件路径或命令
            args: 命令行参数列表
            env: 额外环境变量
            cwd: 工作目录

        Returns:
            {"success": bool, "pid": int|None, "error": str}
        """
        try:
            cmd = [command]
            if args:
                cmd.extend(args)

            proc_env = os.environ.copy()
            if env:
                proc_env.update(env)

            proc = subprocess.Popen(
                cmd,
                env=proc_env,
                cwd=cwd or os.getcwd(),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )

            logger.info("进程已启动: %s (PID=%d)", command, proc.pid)
            return {"success": True, "pid": proc.pid, "error": ""}

        except FileNotFoundError:
            logger.error("可执行文件不存在: %s", command)
            return {"success": False, "pid": None, "error": f"文件不存在: {command}"}
        except Exception as e:
            logger.exception("启动进程失败: %s", command)
            return {"success": False, "pid": None, "error": str(e)}

    def is_running(self, pid: int) -> bool:
        """检查进程是否存活

        Args:
            pid: 进程 ID

        Returns:
            True 表示进程在运行
        """
        if not pid:
            return False
        try:
            if os.name == "nt":
                # Windows: 用 tasklist 查询
                result = subprocess.run(
                    ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
                    capture_output=True, text=True, timeout=5,
                )
                return str(pid) in result.stdout
            else:
                # Unix: 用 kill 0 检测
                os.kill(pid, 0)
                return True
        except (subprocess.TimeoutExpired, OSError, ValueError):
            return False

    def stop(self, pid: int, timeout: int = 5) -> bool:
        """停止进程

        Args:
            pid: 进程 ID
            timeout: 等待进程退出的秒数

        Returns:
            True 表示进程已停止
        """
        if not pid:
            return True
        if not self.is_running(pid):
            return True

        try:
            if os.name == "nt":
                subprocess.run(
                    ["taskkill", "/F", "/PID", str(pid)],
                    capture_output=True, text=True, timeout=timeout,
                )
            else:
                os.kill(pid, signal.SIGTERM)
                try:
                    os.waitpid(pid, 0)
                except ChildProcessError:
                    pass

            # 等待进程退出
            for _ in range(timeout * 2):
                if not self.is_running(pid):
                    logger.info("进程已停止: PID=%d", pid)
                    return True
                time.sleep(0.5)

            logger.warning("进程停止超时: PID=%d", pid)
            return False

        except subprocess.TimeoutExpired:
            logger.warning("taskkill 超时: PID=%d", pid)
            return False
        except Exception as e:
            logger.warning("停止进程异常 PID=%d: %s", pid, e)
            return False

    def restart(self, command: str, args: Optional[list] = None,
                env: Optional[dict] = None, cwd: Optional[str] = None,
                old_pid: Optional[int] = None, **kwargs) -> dict:
        """重启进程

        先停止旧进程（如果有），再启动新进程。

        Returns:
            {"success": bool, "pid": int|None, "error": str}
        """
        if old_pid:
            self.stop(old_pid)

        return self.spawn(command, args, env, cwd, **kwargs)

    def find_by_port(self, port: int) -> Optional[int]:
        """按端口查找进程 PID

        复用 mip.health.detect_port_conflict。
        """
        try:
            from backend.mip.health import detect_port_conflict
            return detect_port_conflict(port)
        except ImportError:
            logger.warning("无法导入 mip.health.detect_port_conflict")
            return None
        except Exception as e:
            logger.warning("端口查询失败 port=%d: %s", port, e)
            return None

    async def wait_for_port_async(self, port: int, timeout: int = 30) -> bool:
        """异步等待端口开放（不阻塞事件循环）

        Args:
            port: 目标端口
            timeout: 最长等待秒数

        Returns:
            True 表示端口在超时前开放
        """
        import asyncio
        try:
            from backend.mip.health import ping_port
            for _ in range(timeout * 2):
                if ping_port(port=port):
                    return True
                await asyncio.sleep(0.5)
            return False
        except ImportError:
            logger.warning("无法导入 mip.health.ping_port，使用 socket 直连")
            import socket
            for _ in range(timeout * 2):
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=1):
                        return True
                except (OSError, socket.timeout):
                    await asyncio.sleep(0.5)
            return False
