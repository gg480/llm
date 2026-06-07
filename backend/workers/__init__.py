"""后台工作器 — 本地模型异步后台任务

本地模型已从实时对话链路解耦，仅通过 LocalWorker 执行后台静默任务。
所有方法异步执行、失败降级为默认值。
"""

from .local_worker import LocalWorker

__all__ = ["LocalWorker"]
