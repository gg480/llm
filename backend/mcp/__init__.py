"""MCP (Model Context Protocol) Server 模块

将核心后端能力包装为 MCP 工具，供 Trae AI 直接调用。

导出:
    - MCPServer: MCP Server 主类，管理 SSE 连接和协议处理
    - ToolRegistry: 工具注册表
"""

from .server import MCPServer
from .registry import ToolRegistry
from .models import MCPRequest, MCPResponse, MCPTool, MCPError

__all__ = [
    "MCPServer",
    "ToolRegistry",
    "MCPRequest",
    "MCPResponse",
    "MCPTool",
    "MCPError",
]
