"""健康检查调度器

后台定期轮询所有已注册能力的健康状态。
连续失败达到阈值时触发自愈（自动重启进程/Docker 容器）。
"""

import asyncio
import json
import logging
import time
from datetime import datetime
from typing import Optional

from .models import CapabilityDef, CapabilityHealthLog
from .store import CapabilityStore
from .deploy.remote import RemoteProxy

logger = logging.getLogger("llm-router.capability.health")

# 全局配置默认值
DEFAULT_INTERVAL = 30  # 默认检查间隔（秒）
MAX_FAILURES = 3  # 连续失败次数阈值
RECOVERY_COUNT = 2  # 恢复检查通过次数


class HealthScheduler:
    """健康检查调度器

    按间隔轮询所有已注册能力。
    连续 3 次失败 → 标记为 error → 触发自愈
    恢复检查通过 → 标记为 online
    """

    def __init__(self, registry, store: Optional[CapabilityStore] = None,
                 interval: int = DEFAULT_INTERVAL,
                 max_failures: int = MAX_FAILURES,
                 recovery_count: int = RECOVERY_COUNT):
        self._registry = registry
        self._store = store or CapabilityStore()
        self._remote = RemoteProxy()
        self._interval = interval
        self._max_failures = max_failures
        self._recovery_count = recovery_count
        self._task: Optional[asyncio.Task] = None
        self._running = False

    def start(self):
        """启动后台健康检查调度任务"""
        if self._running:
            logger.warning("健康检查调度器已在运行")
            return
        self._running = True
        self._task = asyncio.create_task(self._run_loop())
        logger.info("健康检查调度器已启动（间隔 %ds，最大失败 %d 次）",
                     self._interval, self._max_failures)

    def stop(self):
        """停止健康检查调度任务"""
        self._running = False
        if self._task:
            self._task.cancel()
            self._task = None
        logger.info("健康检查调度器已停止")

    async def _run_loop(self):
        """后台循环"""
        while self._running:
            try:
                await self._check_all()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error("健康检查循环异常: %s", e)
            await asyncio.sleep(self._interval)

    async def _check_all(self):
        """检查所有已注册能力的健康状态"""
        caps = self._registry.list()
        for cap in caps:
            try:
                await self.check(cap)
            except Exception as e:
                logger.warning("健康检查失败 '%s': %s", cap.name, e)

    async def check(self, cap: CapabilityDef) -> tuple[str, int]:
        """单次健康检查

        Args:
            cap: 能力定义

        Returns:
            (状态, 响应时间ms)
        """
        start_time = time.time()
        status = "offline"
        error_message = ""
        detail = {}

        # 确定健康检查URL
        health_url = cap.health_check_url or f"{cap.endpoint_url.rstrip('/')}/health"

        try:
            result = self._remote.health_check(health_url)
            response_time_ms = int((time.time() - start_time) * 1000)

            if result.get("success", False):
                status = "online"
                detail = result.get("detail", {})
            else:
                status = "degraded"
                error_message = result.get("error", "健康检查返回失败")
                detail = result.get("detail", {})
        except Exception as e:
            response_time_ms = int((time.time() - start_time) * 1000)
            status = "offline"
            error_message = str(e)

        # 更新连续失败计数
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        consecutive_failures = cap.consecutive_failures

        if status == "online":
            new_status = "online"
            consecutive_failures = 0
        else:
            consecutive_failures += 1
            if consecutive_failures >= self._max_failures:
                new_status = "error"
            else:
                new_status = "degraded"

        # 更新能力状态
        try:
            self._registry.update_status(cap.name, new_status)
            self._registry.update_health_check(cap.name, now, consecutive_failures)
        except Exception as e:
            logger.warning("更新能力状态失败 '%s': %s", cap.name, e)

        # 记录健康检查日志
        try:
            log = CapabilityHealthLog(
                capability_id=cap.id,
                status=status,
                response_time_ms=response_time_ms,
                error_message=error_message,
                detail=json.dumps(detail, ensure_ascii=False),
                checked_at=now,
            )
            self._store.record_health_log(log)
        except Exception as e:
            logger.warning("记录健康日志失败 '%s': %s", cap.name, e)

        # ── 自愈：连续失败达到阈值，且 deploy_type 支持自愈 ──
        if new_status == "error" and cap.deploy_type in ("process", "docker"):
            logger.warning("能力 '%s' 连续 %d 次失败，触发自愈...",
                           cap.name, consecutive_failures)
            recovered = await self._auto_recover(cap)
            if recovered:
                logger.info("能力 '%s' 自愈成功", cap.name)
            else:
                logger.error("能力 '%s' 自愈失败", cap.name)

        if status != "online":
            logger.warning("能力 '%s' 健康检查: %s (%dms) - %s",
                           cap.name, status, response_time_ms, error_message)
        else:
            logger.debug("能力 '%s' 健康检查: %s (%dms)",
                         cap.name, status, response_time_ms)

        return new_status, response_time_ms

    async def _auto_recover(self, cap: CapabilityDef) -> bool:
        """自愈：尝试恢复失败的能力后端

        根据 deploy_type 选择恢复策略：
        - process: 通过 ProcessManager 重启进程
        - docker: 通过 DockerManager 重启容器
        - remote_api: 无法自愈，仅记录日志

        Returns:
            True 表示自愈成功
        """
        deploy_config = cap.deploy_config or {}

        if cap.deploy_type == "process":
            return await self._recover_process(cap, deploy_config)
        elif cap.deploy_type == "docker":
            return await self._recover_docker(cap, deploy_config)
        else:
            logger.warning("能力 '%s' 类型 '%s' 不支持自愈",
                           cap.name, cap.deploy_type)
            return False

    async def _recover_process(self, cap: CapabilityDef, config: dict) -> bool:
        """自愈 process 类型：重启本地进程"""
        try:
            from .deploy.process import ProcessManager
            pm = ProcessManager()

            command = config.get("command", "")
            if not command:
                logger.error("能力 '%s' deploy_config 缺少 command", cap.name)
                return False

            args = config.get("args")
            cwd = config.get("work_dir")
            port = config.get("port", 0)
            start_timeout = config.get("start_timeout", 30)

            # 先检查端口是否被旧进程占用
            if port:
                old_pid = pm.find_by_port(port)
                if old_pid:
                    logger.info("端口 %d 被旧进程 PID=%d 占用，先释放", port, old_pid)
                    pm.stop(old_pid)
                    await asyncio.sleep(1)

            # 启动新进程
            result = pm.spawn(command, args, cwd=cwd)
            if not result["success"]:
                logger.error("自愈启动失败: %s", result.get("error"))
                return False

            # 等待端口开放
            if port:
                logger.info("等待端口 %d 开放（最长 %ds）...", port, start_timeout)
                port_ok = await pm.wait_for_port_async(port, timeout=start_timeout)
                if not port_ok:
                    logger.error("端口 %d 在 %ds 内未开放", port, start_timeout)
                    return False

            # 更新状态
            self._registry.update_status(cap.name, "online")
            self._registry.update_health_check(
                cap.name,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                0,
            )
            return True

        except ImportError as e:
            logger.error("ProcessManager 导入失败: %s", e)
            return False
        except Exception as e:
            logger.exception("自愈异常 '%s': %s", cap.name, e)
            return False

    async def _recover_docker(self, cap: CapabilityDef, config: dict) -> bool:
        """自愈 docker 类型：重启 Docker 容器"""
        try:
            from .deploy.docker import DockerManager
            dm = DockerManager()

            container_name = config.get("container_name", cap.name)
            result = dm.restart(container_name)
            if result.get("success"):
                self._registry.update_status(cap.name, "online")
                self._registry.update_health_check(
                    cap.name,
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    0,
                )
                return True
            logger.error("Docker 重启失败: %s", result.get("error"))
            return False
        except Exception as e:
            logger.exception("Docker 自愈异常 '%s': %s", cap.name, e)
            return False
