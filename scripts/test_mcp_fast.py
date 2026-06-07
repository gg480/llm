"""MCP 快速测试（直连，不走代理）"""
import httpx
import asyncio
import json

BASE = "http://localhost:9432"


async def main():
    async with httpx.AsyncClient(timeout=15.0, trust_env=False) as c:
        print("1. 连接 SSE...")
        async with c.stream("GET", f"{BASE}/mcp/sse") as sse:
            print(f"   状态码: {sse.status_code}")
            async for line in sse.aiter_lines():
                if line.startswith("data: "):
                    endpoint = line[6:]
                    sid = endpoint.split("session_id=")[1]
                    print(f"   会话: {sid}")
                    break

            print("\n2. tools/list...")
            r = await c.post(
                f"{BASE}/mcp/messages?session_id={sid}",
                json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
            )
            print(f"   POST: {r.status_code}")

            async for line in sse.aiter_lines():
                if line.startswith("data: "):
                    data = json.loads(line[6:])
                    if "result" in data:
                        tools = data["result"]["tools"]
                        print(f"   共 {len(tools)} 个工具:")
                        for t in tools:
                            print(f"     - {t['name']}: {t['description']}")
                    break

            print("\n3. scribe_search...")
            r = await c.post(
                f"{BASE}/mcp/messages?session_id={sid}",
                json={
                    "jsonrpc": "2.0", "id": 2, "method": "tools/call",
                    "params": {"name": "scribe_search", "arguments": {"q": "测试", "limit": 2}},
                },
            )
            async for line in sse.aiter_lines():
                if line.startswith("data: "):
                    data = json.loads(line[6:])
                    if "result" in data:
                        text = data["result"]["content"][0]["text"]
                        parsed = json.loads(text)
                        if parsed.get("success"):
                            items = parsed.get("data", [])
                            print(f"   检索到 {len(items)} 条")
                            for item in items[:2]:
                                print(f"     - {item.get('intent','?')} | {item.get('input_tokens',0)} tokens")
                        else:
                            print(f"   返回: {parsed}")
                    break

            print("\n4. cost_stats...")
            r = await c.post(
                f"{BASE}/mcp/messages?session_id={sid}",
                json={
                    "jsonrpc": "2.0", "id": 3, "method": "tools/call",
                    "params": {"name": "cost_stats", "arguments": {"days": 7}},
                },
            )
            async for line in sse.aiter_lines():
                if line.startswith("data: "):
                    data = json.loads(line[6:])
                    if "result" in data:
                        text = data["result"]["content"][0]["text"]
                        parsed = json.loads(text)
                        if parsed.get("success"):
                            d = parsed["data"]
                            print(f"   总成本: ${d['total_cost']:.6f} | {d['total_calls']} 次调用")
                        else:
                            print(f"   返回: {parsed}")
                    break

            print("\n5. cache_stats...")
            r = await c.post(
                f"{BASE}/mcp/messages?session_id={sid}",
                json={
                    "jsonrpc": "2.0", "id": 4, "method": "tools/call",
                    "params": {"name": "cache_stats", "arguments": {}},
                },
            )
            async for line in sse.aiter_lines():
                if line.startswith("data: "):
                    data = json.loads(line[6:])
                    if "result" in data:
                        text = data["result"]["content"][0]["text"]
                        parsed = json.loads(text)
                        if parsed.get("success"):
                            d = parsed["data"]
                            print(f"   命中率: {d['hit_rate']:.1%} | {d['entries']} 条缓存")
                        else:
                            print(f"   返回: {parsed}")
                    break

            print("\n6. project_state...")
            r = await c.post(
                f"{BASE}/mcp/messages?session_id={sid}",
                json={
                    "jsonrpc": "2.0", "id": 5, "method": "tools/call",
                    "params": {"name": "project_state", "arguments": {"project_id": "llm-router"}},
                },
            )
            async for line in sse.aiter_lines():
                if line.startswith("data: "):
                    data = json.loads(line[6:])
                    if "result" in data:
                        text = data["result"]["content"][0]["text"]
                        parsed = json.loads(text)
                        if parsed.get("success"):
                            d = parsed["data"]
                            print(f"   {d['total_files']} 个文件 | {d['total_instructions']} 条指令")
                        else:
                            print(f"   返回: {parsed}")
                    break

            print("\n7. pattern_hints...")
            r = await c.post(
                f"{BASE}/mcp/messages?session_id={sid}",
                json={
                    "jsonrpc": "2.0", "id": 6, "method": "tools/call",
                    "params": {"name": "pattern_hints", "arguments": {"min_samples": 3}},
                },
            )
            async for line in sse.aiter_lines():
                if line.startswith("data: "):
                    data = json.loads(line[6:])
                    if "result" in data:
                        text = data["result"]["content"][0]["text"]
                        parsed = json.loads(text)
                        if parsed.get("success"):
                            items = parsed.get("data", [])
                            print(f"   共 {len(items)} 个模式提示")
                        else:
                            print(f"   返回: {parsed}")
                    break

            print("\n8. sop_status...")
            r = await c.post(
                f"{BASE}/mcp/messages?session_id={sid}",
                json={
                    "jsonrpc": "2.0", "id": 7, "method": "tools/call",
                    "params": {"name": "sop_status", "arguments": {}},
                },
            )
            async for line in sse.aiter_lines():
                if line.startswith("data: "):
                    data = json.loads(line[6:])
                    if "result" in data:
                        text = data["result"]["content"][0]["text"]
                        parsed = json.loads(text)
                        if parsed.get("success"):
                            items = parsed.get("data", [])
                            print(f"   共 {len(items)} 个活跃 SOP")
                        else:
                            print(f"   返回: {parsed}")
                    break

    print("\n=== ✅ 全部测试完成 ===")


if __name__ == "__main__":
    asyncio.run(main())
