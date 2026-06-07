"""MCP Server 主入口 — SSE 传输 + JSON-RPC 2.0 协议处理

管理 SSE 连接的生命周期，处理 tools/list 和 tools/call 方法。
每个 SSE 连接分配唯一 session_id，消息通过 POST /mcp/messages 接收，
响应通过 SSE 连接推送。
"""

import asyncio
import json
import logging
import uuid
from typing import Any, Optional

from fastapi import Request
from fastapi.responses import JSONResponse, StreamingResponse

from .models import MCPError, MCPResponse, MCPToolContent
from .registry import ToolRegistry
from . import tools as mcp_tools

logger = logging.getLogger("llm-router.mcp.server")

# MCP 协议错误码
ERROR_METHOD_NOT_FOUND = -32601
ERROR_INVALID_PARAMS = -32602
ERROR_TOOL_EXECUTION = -32000
ERROR_TOOL_NOT_FOUND = -32001


class MCPServer:
    """MCP Server 主类

    管理 SSE 连接和 MCP 协议消息处理。
    在 FastAPI lifespan 中初始化，注册到全局 app。
    """

    def __init__(self, skill_router=None, cache_manager=None, call_store=None, sop_engine=None):
        self.registry = ToolRegistry()
        self._sessions: dict[str, asyncio.Queue] = {}  # session_id -> Queue
        self._skill_router = skill_router
        self._cache_manager = cache_manager
        self._call_store = call_store
        self._sop_engine = sop_engine

        # 注入依赖到工具层
        mcp_tools.inject_dependencies(
            skill_router=skill_router,
            cache_manager=cache_manager,
            call_store=call_store,
            sop_engine=sop_engine,
        )

        # 注册 7 个核心工具 + OCR 工具 + 增强工具
        self._register_core_tools()
        self._register_ocr_tools()
        self._register_enhancer_tools()

    def _register_core_tools(self):
        """注册 7 个 MCP 核心工具"""
        self.registry.register(
            name="scribe_search",
            description="搜索历史案例（FTS5 全文检索）",
            input_schema={
                "type": "object",
                "properties": {
                    "q": {"type": "string", "description": "搜索关键词"},
                    "tags": {"type": "array", "items": {"type": "string"}, "description": "过滤标签"},
                    "limit": {"type": "integer", "description": "返回条数上限", "default": 5},
                },
                "required": ["q"],
            },
            handler=mcp_tools.scribe_search,
        )
        self.registry.register(
            name="sop_status",
            description="查询 SOP 流程状态和进度",
            input_schema={
                "type": "object",
                "properties": {
                    "sop_id": {"type": "string", "description": "SOP 实例 ID（可选，不传则列出所有运行实例）"},
                },
            },
            handler=mcp_tools.sop_status,
        )
        self.registry.register(
            name="cost_stats",
            description="查询 Token 消耗和成本统计",
            input_schema={
                "type": "object",
                "properties": {
                    "days": {"type": "integer", "description": "统计最近 N 天", "default": 7},
                },
            },
            handler=mcp_tools.cost_stats,
        )
        self.registry.register(
            name="cache_stats",
            description="查询缓存命中率和条目统计",
            input_schema={
                "type": "object",
                "properties": {},
            },
            handler=mcp_tools.cache_stats,
        )
        self.registry.register(
            name="capability_invoke",
            description="调用能力中心已注册的能力",
            input_schema={
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "能力名称（如 paddle-ocr）"},
                    "input": {"type": "object", "description": "输入数据，格式由具体能力定义"},
                    "params": {"type": "object", "description": "调用参数（可选）"},
                    "timeout_ms": {"type": "integer", "description": "超时时间（毫秒）", "default": 30000},
                },
                "required": ["name", "input"],
            },
            handler=mcp_tools.capability_invoke,
        )
        self.registry.register(
            name="project_state",
            description="获取项目当前状态快照",
            input_schema={
                "type": "object",
                "properties": {
                    "project_id": {"type": "string", "description": "项目 ID"},
                },
                "required": ["project_id"],
            },
            handler=mcp_tools.project_state,
        )
        self.registry.register(
            name="pattern_hints",
            description="获取路由模式提示（历史模式挖掘）",
            input_schema={
                "type": "object",
                "properties": {
                    "min_samples": {"type": "integer", "description": "最小样本数", "default": 5},
                },
            },
            handler=mcp_tools.pattern_hints,
        )

    def _register_ocr_tools(self):
        """注册 OCR 识别工具"""
        self.registry.register(
            name="paddle_ocr",
            description="PaddleOCR 文字识别 — 支持图片 URL 和 base64 输入，返回识别文本、置信度和坐标",
            input_schema={
                "type": "object",
                "properties": {
                    "file": {
                        "type": "string",
                        "description": "图片 URL（http/https）或 base64 编码的图片数据",
                    },
                    "timeout_ms": {
                        "type": "integer",
                        "description": "超时时间（毫秒）",
                        "default": 120000,
                    },
                },
                "required": ["file"],
            },
            handler=mcp_tools.paddle_ocr,
        )

    def _register_enhancer_tools(self):
        """注册外部增强工具（spec-kit 等）"""
        self.registry.register(
            name="speckit_call",
            description="调用 GitHub Spec Kit 规范驱动开发工具 — 支持 init/specify/plan/tasks/implement/analyze",
            input_schema={
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["init", "specify", "plan", "tasks", "implement", "analyze"],
                        "description": "操作类型: init=初始化项目, specify=编写规范, plan=实施计划, tasks=任务拆解, implement=代码生成, analyze=一致性检查",
                    },
                    "params_json": {
                        "type": "string",
                        "description": "JSON 字符串格式的操作参数",
                        "default": "{}",
                    },
                },
                "required": ["action"],
            },
            handler=mcp_tools.speckit_call,
        )

    # ── SSE 连接管理 ──

    async def handle_sse(self, request: Request):
        """处理 SSE 连接请求

        为每个连接分配 session_id，创建消息队列，
        返回 SSE 流（text/event-stream）。
        """
        session_id = uuid.uuid4().hex[:12]
        queue: asyncio.Queue = asyncio.Queue()
        self._sessions[session_id] = queue

        logger.info("MCP SSE 连接已建立: session=%s", session_id)

        async def event_generator():
            try:
                # 1. 发送 endpoint 事件
                endpoint_url = f"/mcp/messages?session_id={session_id}"
                yield f"event: endpoint\ndata: {endpoint_url}\n\n"

                # 2. 持续从队列获取消息推送
                while True:
                    try:
                        message = await asyncio.wait_for(queue.get(), timeout=10.0)
                        if message is None:
                            break
                        yield f"event: message\ndata: {json.dumps(message, ensure_ascii=False)}\n\n"
                    except asyncio.TimeoutError:
                        yield ": heartbeat\n\n"
            except (asyncio.CancelledError, GeneratorExit, RuntimeError) as e:
                logger.info("MCP SSE 客户端断开: session=%s (%s)", session_id, type(e).__name__)
            except Exception as e:
                logger.warning("MCP SSE 异常: session=%s, err=%s", session_id, e)
            finally:
                self._sessions.pop(session_id, None)
                logger.info("MCP SSE 连接已关闭: session=%s", session_id)

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    async def handle_tools_list_http(self, request: Request) -> dict:
        """HTTP 直连版 tools/list — 不需要 SSE 连接"""
        tools = self.registry.list_tools()
        return {
            "jsonrpc": "2.0",
            "id": None,
            "result": {
                "tools": [
                    {
                        "name": t.name,
                        "description": t.description,
                        "inputSchema": t.inputSchema,
                    }
                    for t in tools
                ]
            },
        }

    async def handle_tools_call_http(self, request: Request) -> dict:
        """HTTP 直连版 tools/call — 不需要 SSE 连接

        从请求体中读取 name 和 arguments，直接调用工具并返回结果。
        """
        try:
            body = await request.json()
        except Exception:
            return {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": "无效的 JSON 请求体"},
            }

        name = body.get("name", "") if isinstance(body, dict) else body.get("params", {}).get("name", "")
        arguments = body.get("arguments", {}) if isinstance(body, dict) else body.get("params", {}).get("arguments", {})
        msg_id = body.get("id", None) if isinstance(body, dict) else None

        if not name:
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32602, "message": "缺少必填参数 'name'"},
            }

        tool_info = self.registry.get_tool(name)
        if tool_info is None:
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {
                    "code": -32001,
                    "message": f"工具 '{name}' 不存在",
                    "data": {"code": "MCP_TOOL_NOT_FOUND"},
                },
            }

        try:
            result = await self.registry.call_tool(name, arguments)
            text = json.dumps(result, ensure_ascii=False)
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "content": [{"type": "text", "text": text}],
                },
            }
        except ValueError as e:
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {
                    "code": -32001,
                    "message": str(e),
                    "data": {"code": "MCP_TOOL_NOT_FOUND"},
                },
            }
        except Exception as e:
            logger.exception("工具 '%s' 调用异常: %s", name, e)
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {
                    "code": -32000,
                    "message": "工具调用失败",
                    "data": {"code": "MCP_TOOL_ERROR", "message": str(e)},
                },
            }

    async def handle_message(self, session_id: str, request: Request):
        """处理客户端通过 POST 发送的 MCP 消息

        解析 JSON-RPC 2.0 请求，路由到对应处理方法，
        结果通过 SSE 连接推送。
        """
        queue = self._sessions.get(session_id)
        if not queue:
            return JSONResponse(
                status_code=404,
                content={"error": {"message": f"Session '{session_id}' 不存在或已关闭"}},
            )

        try:
            body = await request.json()
        except Exception:
            error_response = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": ERROR_INVALID_PARAMS, "message": "请求体不是有效的 JSON"},
            }
            await queue.put(error_response)
            return JSONResponse(content={"success": True})

        jsonrpc = body.get("jsonrpc", "2.0")
        msg_id = body.get("id")
        method = body.get("method", "")
        params = body.get("params", {}) or {}

        logger.debug("MCP 消息: session=%s method=%s id=%s", session_id, method, msg_id)

        try:
            if method == "tools/list":
                response = await self._handle_tools_list(jsonrpc, msg_id)
            elif method == "tools/call":
                response = await self._handle_tools_call(jsonrpc, msg_id, params)
            else:
                response = {
                    "jsonrpc": jsonrpc,
                    "id": msg_id,
                    "error": {
                        "code": ERROR_METHOD_NOT_FOUND,
                        "message": f"方法 '{method}' 不存在，仅支持 tools/list 和 tools/call",
                    },
                }
        except Exception as e:
            logger.exception("MCP 消息处理异常: %s", e)
            response = {
                "jsonrpc": jsonrpc,
                "id": msg_id,
                "error": {"code": ERROR_TOOL_EXECUTION, "message": f"服务端内部错误: {str(e)}"},
            }

        await queue.put(response)
        return JSONResponse(content={"success": True})

    # ── 方法处理器 ──

    async def _handle_tools_list(self, jsonrpc: str, msg_id: Any) -> dict:
        """处理 tools/list 请求"""
        tools = self.registry.list_tools()
        return {
            "jsonrpc": jsonrpc,
            "id": msg_id,
            "result": {
                "tools": [
                    {
                        "name": t.name,
                        "description": t.description,
                        "inputSchema": t.inputSchema,
                    }
                    for t in tools
                ]
            },
        }

    async def _handle_tools_call(self, jsonrpc: str, msg_id: Any, params: dict) -> dict:
        """处理 tools/call 请求"""
        name = params.get("name", "")
        arguments = params.get("arguments", {}) or {}

        if not name:
            return {
                "jsonrpc": jsonrpc,
                "id": msg_id,
                "error": {
                    "code": ERROR_INVALID_PARAMS,
                    "message": "缺少必填参数 'name'",
                },
            }

        # 检查工具是否存在
        tool_info = self.registry.get_tool(name)
        if tool_info is None:
            return {
                "jsonrpc": jsonrpc,
                "id": msg_id,
                "error": {
                    "code": ERROR_TOOL_NOT_FOUND,
                    "message": f"工具 '{name}' 不存在",
                    "data": {"code": "MCP_TOOL_NOT_FOUND", "message": f"工具 '{name}' 不存在"},
                },
            }

        try:
            result = await self.registry.call_tool(name, arguments)
            # 序列化为 JSON 字符串（MCP content 要求 text 类型）
            text = json.dumps(result, ensure_ascii=False)
            return {
                "jsonrpc": jsonrpc,
                "id": msg_id,
                "result": {
                    "content": [{"type": "text", "text": text}],
                },
            }
        except ValueError as e:
            # 工具不存在（理论上不会触发，因为上面已检查）
            return {
                "jsonrpc": jsonrpc,
                "id": msg_id,
                "error": {
                    "code": ERROR_TOOL_NOT_FOUND,
                    "message": str(e),
                    "data": {"code": "MCP_TOOL_NOT_FOUND", "message": str(e)},
                },
            }
        except Exception as e:
            logger.exception("工具 '%s' 调用异常: %s", name, e)
            return {
                "jsonrpc": jsonrpc,
                "id": msg_id,
                "error": {
                    "code": ERROR_TOOL_EXECUTION,
                    "message": "工具调用失败",
                    "data": {"code": "MCP_TOOL_ERROR", "message": str(e)},
                },
            }
