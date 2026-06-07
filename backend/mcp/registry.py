"""MCP 工具注册表 — 静态注册 + 懒加载

职责：
    1. 注册工具（名称、描述、输入 Schema、处理函数）
    2. 按名称查找工具
    3. 列出所有已注册工具
    4. 异步调用工具
"""

import logging
from typing import Any, Callable, Coroutine

from .models import MCPTool

logger = logging.getLogger("llm-router.mcp.registry")


class ToolRegistry:
    """MCP 工具注册表

    所有工具在模块加载时静态注册，调用时懒加载执行。
    每个工具包含 name、description、inputSchema 和异步 handler。
    """

    def __init__(self):
        self._tools: dict[str, dict] = {}

    def register(
        self,
        name: str,
        description: str,
        input_schema: dict[str, Any],
        handler: Callable[..., Coroutine[Any, Any, dict]],
    ):
        """注册一个 MCP 工具

        Args:
            name: 工具名称（全局唯一）
            description: 工具描述
            input_schema: JSON Schema 格式的输入参数定义
            handler: 异步处理函数，接收关键字参数，返回 dict
        """
        if name in self._tools:
            logger.warning("工具 '%s' 已注册，将被覆盖", name)
        self._tools[name] = {
            "name": name,
            "description": description,
            "input_schema": input_schema,
            "handler": handler,
        }
        logger.debug("工具已注册: %s", name)

    def get_tool(self, name: str) -> MCPTool | None:
        """按名称获取工具的元信息"""
        entry = self._tools.get(name)
        if not entry:
            return None
        return MCPTool(
            name=entry["name"],
            description=entry["description"],
            inputSchema=entry["input_schema"],
        )

    def list_tools(self) -> list[MCPTool]:
        """列出所有已注册工具"""
        return [
            MCPTool(
                name=entry["name"],
                description=entry["description"],
                inputSchema=entry["input_schema"],
            )
            for entry in self._tools.values()
        ]

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> dict:
        """异步调用工具

        Args:
            name: 工具名称
            arguments: 工具参数（关键字参数字典）

        Returns:
            工具返回的统一格式: {"success": bool, "data": ..., "error": ...}

        Raises:
            ValueError: 工具不存在时抛出
        """
        entry = self._tools.get(name)
        if not entry:
            raise ValueError(f"工具 '{name}' 不存在")
        handler = entry["handler"]
        try:
            result = await handler(**arguments)
            return result
        except Exception as e:
            logger.exception("工具 '%s' 调用失败: %s", name, e)
            return {"success": False, "data": None, "error": str(e)}
