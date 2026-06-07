"""MCP 7 个工具全量测试脚本

用法:
    python scripts/test_mcp_tools.py

测试流程:
    1. 连接 SSE 获取 session
    2. 发送 tools/list 查看所有工具列表
    3. 逐个调用 7 个工具验证功能

依赖: httpx (pip install httpx)
"""

import asyncio
import json
import sys
import time

import httpx

MCP_SSE_URL = "http://localhost:9433/mcp/sse"
MCP_MSG_URL = "http://localhost:9433/mcp/messages"


async def test_mcp_tools():
    print("=" * 60)
    print("MCP Server 工具全量测试")
    print("=" * 60)

    # 不经过代理（本地服务直连）
    client_kwargs = {"timeout": 30.0, "trust_env": False}

    # ── 1. 连接 SSE ──
    print("\n[1/8] 连接 MCP SSE...")
    async with httpx.AsyncClient(**client_kwargs) as client:
        async with client.stream("GET", MCP_SSE_URL) as sse:
            lines = []
            async for line in sse.aiter_lines():
                lines.append(line)
                if line.startswith("event: endpoint"):
                    # 下一条 data 行就是 endpoint URL
                    continue
                if line.startswith("data: "):
                    endpoint_data = line[6:]
                    print(f"  ✅ SSE 连接成功, endpoint: {endpoint_data}")
                    break

            # 从 endpoint 中提取 session_id
            # data 格式: /mcp/messages?session_id=xxx
            session_id = endpoint_data.split("session_id=")[1]
            print(f"  ✅ Session ID: {session_id}")

            # ── 2. 获取工具列表 ──
            print("\n[2/8] tools/list — 获取工具列表...")
            msg_id = 1
            resp = await client.post(
                f"{MCP_MSG_URL}?session_id={session_id}",
                json={"jsonrpc": "2.0", "id": msg_id, "method": "tools/list"},
            )
            # 读取 SSE 推送的响应
            sse_response = await _read_sse_response(sse)
            if sse_response and "result" in sse_response:
                tools = sse_response["result"].get("tools", [])
                print(f"  ✅ 共 {len(tools)} 个工具:")
                for t in tools:
                    props = t.get("inputSchema", {}).get("properties", {})
                    params = ", ".join(props.keys()) if props else "无参数"
                    print(f"     📌 {t['name']}: {t['description']} ({params})")
            else:
                print(f"  ❌ tools/list 失败: {sse_response}")

            # ── 3. 测试 scribe_search ──
            print("\n[3/8] tools/call — scribe_search...")
            await _call_tool(client, sse, session_id, 3, "scribe_search",
                             {"q": "测试", "limit": 3})

            # ── 4. 测试 sop_status ──
            print("\n[4/8] tools/call — sop_status...")
            await _call_tool(client, sse, session_id, 4, "sop_status", {})

            # ── 5. 测试 cost_stats ──
            print("\n[5/8] tools/call — cost_stats...")
            await _call_tool(client, sse, session_id, 5, "cost_stats",
                             {"days": 7})

            # ── 6. 测试 cache_stats ──
            print("\n[6/8] tools/call — cache_stats...")
            await _call_tool(client, sse, session_id, 6, "cache_stats", {})

            # ── 7. 测试 project_state ──
            print("\n[7/8] tools/call — project_state...")
            await _call_tool(client, sse, session_id, 7, "project_state",
                             {"project_id": "llm-router"})

            # ── 8. 测试 pattern_hints ──
            print("\n[8/8] tools/call — pattern_hints...")
            await _call_tool(client, sse, session_id, 8, "pattern_hints",
                             {"min_samples": 3})

    print("\n" + "=" * 60)
    print("全部测试完成！")
    print("=" * 60)


async def _call_tool(client, sse, session_id, msg_id, tool_name, arguments):
    """调用单个 MCP 工具并打印结果"""
    print(f"  调用 {tool_name}({json.dumps(arguments, ensure_ascii=False)})...")
    resp = await client.post(
        f"{MCP_MSG_URL}?session_id={session_id}",
        json={
            "jsonrpc": "2.0",
            "id": msg_id,
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": arguments},
        },
    )
    sse_response = await _read_sse_response(sse)
    if sse_response and "result" in sse_response:
        content = sse_response["result"].get("content", [])
        if content:
            text = content[0].get("text", "")
            # 尝试解析 JSON
            try:
                data = json.loads(text)
                if data.get("success"):
                    print(f"  ✅ {tool_name} 成功")
                    # 打印简洁摘要
                    _print_summary(tool_name, data.get("data", {}))
                else:
                    print(f"  ⚠️  {tool_name} 返回错误: {data.get('error', '未知')}")
            except json.JSONDecodeError:
                print(f"  ⚠️  {tool_name} 返回: {text[:200]}")
        else:
            print(f"  ⚠️  {tool_name} 无返回内容")
    elif sse_response and "error" in sse_response:
        print(f"  ❌ {tool_name} 失败: {sse_response['error'].get('message', '')}")
    else:
        print(f"  ❌ {tool_name} 无响应: {sse_response}")


def _print_summary(tool_name, data):
    """根据工具类型打印简洁摘要"""
    if tool_name == "scribe_search":
        count = len(data) if isinstance(data, list) else 0
        print(f"     → 检索到 {count} 条历史案例")
        if isinstance(data, list):
            for item in data[:3]:
                print(f"       · {item.get('intent', '?'):15s} | "
                      f"{str(item.get('input_tokens', 0)):>6} tokens | "
                      f"${item.get('cost', 0):.6f}")
    elif tool_name == "sop_status":
        count = len(data) if isinstance(data, list) else data.get("total", 0)
        print(f"     → {count} 个活跃 SOP 流程")
    elif tool_name == "cost_stats":
        total = data.get("total_cost", 0)
        calls = data.get("total_calls", 0)
        by_provider = data.get("by_provider", {})
        print(f"     → 总成本 ${total:.6f} | {calls} 次调用")
        for p, c in by_provider.items():
            print(f"       · {p}: ${c:.6f}")
    elif tool_name == "cache_stats":
        hit_rate = data.get("hit_rate", 0)
        entries = data.get("entries", 0)
        print(f"     → 缓存命中率 {hit_rate:.1%} | {entries} 条缓存")
    elif tool_name == "project_state":
        files = data.get("total_files", 0)
        instructions = data.get("total_instructions", 0)
        print(f"     → {files} 个文件 | {instructions} 条指令")
    elif tool_name == "pattern_hints":
        count = len(data) if isinstance(data, list) else 0
        print(f"     → {count} 个路由模式提示")


async def _read_sse_response(sse):
    """从 SSE 流中读取一条消息响应"""
    timeout = time.time() + 5  # 5 秒超时
    lines = []
    while time.time() < timeout:
        try:
            line = await asyncio.wait_for(sse.__anext__(), timeout=1.0)
            lines.append(line)
            if line and not line.startswith(":"):
                # 尝试解析 JSON
                text = line
                if text.startswith("data: "):
                    text = text[6:]
                try:
                    data = json.loads(text)
                    if isinstance(data, dict) and "jsonrpc" in data:
                        return data
                except json.JSONDecodeError:
                    continue
        except (StopAsyncIteration, asyncio.TimeoutError):
            break
    return None


if __name__ == "__main__":
    asyncio.run(test_mcp_tools())
