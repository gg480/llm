"""MCP HTTP 直连版测试 — 测试 tools/list 和 tools/call"""
import json
import urllib.request
import urllib.error

proxy = urllib.request.ProxyHandler({})
opener = urllib.request.build_opener(proxy)
API = "http://localhost:9431"


def post(path, body=None):
    data = json.dumps(body).encode() if body else b"{}"
    req = urllib.request.Request(
        f"{API}{path}",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        resp = opener.open(req, timeout=10)
        return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return {"error": f"HTTP {e.code}: {e.read().decode()[:200]}"}
    except Exception as e:
        return {"error": str(e)}


print("=" * 60)
print("MCP HTTP 直连版 - 7 个工具全量测试")
print("=" * 60)

# 1. tools/list
print("\n[1/7] tools/list — 获取工具列表")
res = post("/api/v1/mcp/tools/list", {})
if "result" in res:
    tools = res["result"]["tools"]
    print(f"  ✅ 共 {len(tools)} 个工具:")
    for t in tools:
        props = t.get("inputSchema", {}).get("properties", {})
        required = t.get("inputSchema", {}).get("required", [])
        params = ", ".join(f"{k}{'*' if k in required else ''}" for k in props)
        print(f"     [{t['name']}] {t['description']}")
        print(f"           参数: {params if params else '无'}")
else:
    print(f"  ❌ 失败: {res}")

# 2. tools/call — scribe_search
print("\n[2/7] scribe_search — 搜索历史案例")
res = post("/api/v1/mcp/tools/call", {
    "name": "scribe_search",
    "arguments": {"q": "测试", "limit": 2},
})
if "result" in res:
    text = res["result"]["content"][0]["text"]
    parsed = json.loads(text)
    if parsed.get("success"):
        items = parsed.get("data", [])
        print(f"  ✅ 检索到 {len(items)} 条")
        for item in items[:2]:
            print(f"     - {item.get('intent','?'):15s} | "
                  f"{item.get('input_tokens',0):>6} tokens")
    else:
        print(f"  ⚠️  {parsed}")
else:
    print(f"  ❌ 失败: {res}")

# 3. tools/call — cost_stats
print("\n[3/7] cost_stats — 成本统计")
res = post("/api/v1/mcp/tools/call", {
    "name": "cost_stats",
    "arguments": {"days": 7},
})
if "result" in res:
    text = res["result"]["content"][0]["text"]
    parsed = json.loads(text)
    if parsed.get("success"):
        d = parsed["data"]
        print(f"  ✅ 总成本 ${d['total_cost']:.6f} | {d['total_calls']} 次调用")
        for p, c in d.get("by_provider", {}).items():
            print(f"     · {p}: ${c:.6f}")
    else:
        print(f"  ⚠️  {parsed}")
else:
    print(f"  ❌ 失败: {res}")

# 4. tools/call — cache_stats
print("\n[4/7] cache_stats — 缓存统计")
res = post("/api/v1/mcp/tools/call", {
    "name": "cache_stats",
    "arguments": {},
})
if "result" in res:
    text = res["result"]["content"][0]["text"]
    parsed = json.loads(text)
    if parsed.get("success"):
        d = parsed["data"]
        print(f"  ✅ 命中率 {d['hit_rate']:.1%} | {d['entries']} 条缓存"
              f" | {d['hits']} 命中 / {d['misses']} 未命中")
    else:
        print(f"  ⚠️  {parsed}")
else:
    print(f"  ❌ 失败: {res}")

# 5. tools/call — project_state
print("\n[5/7] project_state — 项目状态")
res = post("/api/v1/mcp/tools/call", {
    "name": "project_state",
    "arguments": {"project_id": "llm-router"},
})
if "result" in res:
    text = res["result"]["content"][0]["text"]
    parsed = json.loads(text)
    if parsed.get("success"):
        d = parsed["data"]
        print(f"  ✅ {d['total_files']} 个文件 | {d['total_instructions']} 条指令"
              f" | {d['total_file_changes']} 次变更")
    else:
        print(f"  ⚠️  {parsed}")
else:
    print(f"  ❌ 失败: {res}")

# 6. tools/call — pattern_hints
print("\n[6/7] pattern_hints — 模式提示")
res = post("/api/v1/mcp/tools/call", {
    "name": "pattern_hints",
    "arguments": {"min_samples": 3},
})
if "result" in res:
    text = res["result"]["content"][0]["text"]
    parsed = json.loads(text)
    if parsed.get("success"):
        items = parsed.get("data", [])
        print(f"  ✅ 共 {len(items)} 个模式提示")
        for item in items[:3]:
            print(f"     · {item.get('intent','?')} → {item.get('recommended_model','?')}"
                  f" (置信度 {item.get('confidence',0):.0%})")
    else:
        print(f"  ⚠️  {parsed}")
else:
    print(f"  ❌ 失败: {res}")

# 7. tools/call — sop_status
print("\n[7/7] sop_status — SOP 流程状态")
res = post("/api/v1/mcp/tools/call", {
    "name": "sop_status",
    "arguments": {},
})
if "result" in res:
    text = res["result"]["content"][0]["text"]
    parsed = json.loads(text)
    if parsed.get("success"):
        items = parsed.get("data", [])
        print(f"  ✅ 共 {len(items)} 个活跃 SOP")
        for item in items[:3]:
            print(f"     · {item.get('template_name','?')} — {item.get('status','?')}"
                  f" ({item.get('progress',0):.0%})")
    else:
        print(f"  ⚠️  {parsed}")
else:
    print(f"  ❌ 失败: {res}")

print("\n" + "=" * 60)
print("全部测试完成！")
print("=" * 60)
