"""MCP stdio 桥接 — 读取 stdin 的 JSON-RPC 请求，转发到 HTTP 后端

Trae CN 的 MCP 配置（全局 mcp.json）：
    "llm-router": {
      "command": "python",
      "args": ["d:\\\\02工作\\\\llm\\\\backend\\\\mcp\\\\bridge_stdio.py"],
      "env": {
        "MCP_HTTP_BASE": "http://localhost:9433"
      }
    }
"""

import json
import logging
import os
import sys

# ── 自动将项目根目录加入 sys.path ──
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.abspath(os.path.join(_SCRIPT_DIR, "..", ".."))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)
import traceback

import httpx

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] bridge: %(message)s",
    stream=sys.stderr,  # 日志走 stderr，不影响 stdout 的 JSON-RPC 通信
)
logger = logging.getLogger("mcp-bridge")

MCP_HTTP_BASE = os.environ.get("MCP_HTTP_BASE", "http://localhost:9433")


def _make_error(id, code, message, data=None):
    """构造 JSON-RPC 2.0 错误响应"""
    resp = {"jsonrpc": "2.0", "id": id, "error": {"code": code, "message": message}}
    if data:
        resp["error"]["data"] = data
    return resp


def _make_result(id, result):
    """构造 JSON-RPC 2.0 成功响应"""
    return {"jsonrpc": "2.0", "id": id, "result": result}


def _read_line() -> str | None:
    """从 stdin 读取一行，忽略空行和注释"""
    while True:
        line = sys.stdin.readline()
        if not line:
            return None  # EOF
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        return line


def _send(resp: dict):
    """写入 JSON-RPC 响应到 stdout 并立即刷新"""
    text = json.dumps(resp, ensure_ascii=False)
    sys.stdout.write(text + "\n")
    sys.stdout.flush()


def handle_initialize(msg_id, params) -> dict:
    """处理 MCP initialize 请求 — 返回服务器能力和协议版本"""
    client_info = params.get("clientInfo", {})
    client_name = client_info.get("name", "unknown")
    logger.info("客户端初始化: %s (protocol=%s)", client_name, params.get("protocolVersion", "?"))

    return _make_result(msg_id, {
        "protocolVersion": "2025-03-26",
        "capabilities": {
            "tools": {},  # 声明支持 tools 能力
        },
        "serverInfo": {
            "name": "llm-router",
            "version": "1.0.0",
        },
    })


async def handle_tools_list(msg_id) -> dict:
    """转发 tools/list 到 HTTP 后端"""
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(10.0)) as client:
            resp = await client.post(f"{MCP_HTTP_BASE}/api/v1/mcp/tools/list", json={})
            resp.raise_for_status()
            data = resp.json()
        tools = data.get("result", {}).get("tools", [])
        logger.info("tools/list -> %d 个工具", len(tools))
        return _make_result(msg_id, {"tools": tools})
    except httpx.ConnectError:
        logger.error("无法连接后端 %s", MCP_HTTP_BASE)
        return _make_error(msg_id, -32000, f"后端服务未启动: {MCP_HTTP_BASE}")
    except Exception as e:
        logger.exception("tools/list 请求失败")
        return _make_error(msg_id, -32000, f"转发失败: {str(e)}")


async def handle_tools_call(msg_id, params) -> dict:
    """转发 tools/call 到 HTTP 后端"""
    name = params.get("name", "")
    arguments = params.get("arguments", {})

    if not name:
        return _make_error(msg_id, -32602, "缺少必填参数 'name'")

    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(180.0)) as client:
            resp = await client.post(
                f"{MCP_HTTP_BASE}/api/v1/mcp/tools/call",
                json={"name": name, "arguments": arguments},
            )
            resp.raise_for_status()
            data = resp.json()
        logger.info("tools/call: %s -> OK", name)
        # 直接透传后端的 result
        return _make_result(msg_id, data.get("result", {}))
    except httpx.ConnectError:
        logger.error("无法连接后端 %s", MCP_HTTP_BASE)
        return _make_error(msg_id, -32000, f"后端服务未启动: {MCP_HTTP_BASE}")
    except httpx.TimeoutException:
        logger.error("tools/call 超时: %s", name)
        return _make_error(msg_id, -32000, f"工具调用超时: {name}")
    except httpx.HTTPStatusError as e:
        logger.error("tools/call HTTP 错误: %s", e)
        return _make_error(msg_id, -32000, f"后端返回错误: HTTP {e.response.status_code}")
    except Exception as e:
        logger.exception("tools/call 转发失败: %s", name)
        return _make_error(msg_id, -32000, f"转发失败: {str(e)}")


async def main_loop():
    """主循环：从 stdin 读取请求，处理后写入 stdout"""
    logger.info("MCP stdio 桥接启动，后端地址: %s", MCP_HTTP_BASE)
    logger.info("协议就绪，等待客户端请求...")

    while True:
        line = _read_line()
        if line is None:
            logger.info("stdin 已关闭，退出")
            break

        # 解析 JSON-RPC 请求
        try:
            req = json.loads(line)
        except json.JSONDecodeError as e:
            logger.warning("无效的 JSON: %s", e)
            _send(_make_error(None, -32700, f"JSON 解析错误: {str(e)}"))
            continue

        msg_id = req.get("id")
        method = req.get("method", "")
        params = req.get("params", {}) or {}

        logger.debug("收到请求: method=%s id=%s", method, msg_id)

        try:
            if method == "initialize":
                resp = handle_initialize(msg_id, params)

            elif method == "notifications/initialized":
                # 无需响应，记录日志
                logger.info("客户端初始化完成")
                continue

            elif method == "notifications/cancelled":
                logger.debug("客户端取消请求: %s", params)
                continue

            elif method == "tools/list":
                resp = await handle_tools_list(msg_id)

            elif method == "tools/call":
                resp = await handle_tools_call(msg_id, params)

            else:
                logger.warning("未知方法: %s", method)
                resp = _make_error(msg_id, -32601, f"方法 '{method}' 不存在")

            _send(resp)

        except Exception as e:
            logger.exception("处理请求异常: method=%s", method)
            _send(_make_error(msg_id, -32603, f"内部错误: {str(e)}"))


if __name__ == "__main__":
    import asyncio
    try:
        asyncio.run(main_loop())
    except KeyboardInterrupt:
        logger.info("桥接进程被中断")
    except Exception as e:
        logger.exception("桥接进程异常退出")
        sys.exit(1)
