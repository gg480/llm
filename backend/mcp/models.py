"""MCP 协议消息的 Pydantic 模型

遵循 JSON-RPC 2.0 + MCP over SSE 协议规范。
"""

from typing import Any, Optional

from pydantic import BaseModel, Field


class MCPRequest(BaseModel):
    """MCP 协议请求（JSON-RPC 2.0）"""
    jsonrpc: str = "2.0"
    id: int | str
    method: str
    params: Optional[dict[str, Any]] = None


class MCPError(BaseModel):
    """MCP 协议错误"""
    code: int
    message: str
    data: Optional[Any] = None


class MCPResponse(BaseModel):
    """MCP 协议响应（JSON-RPC 2.0）"""
    jsonrpc: str = "2.0"
    id: int | str | None = None
    result: Optional[Any] = None
    error: Optional[MCPError] = None


class MCPTool(BaseModel):
    """MCP 工具定义"""
    name: str
    description: str = ""
    inputSchema: dict[str, Any] = Field(default_factory=lambda: {"type": "object", "properties": {}})


class MCPToolContent(BaseModel):
    """MCP 工具调用结果内容块"""
    type: str = "text"
    text: str = ""
