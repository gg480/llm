"""MCP 工具快速测试（同步版，不走代理）"""

import json
import urllib.request
import socket
import time

# 不经过代理
proxy_handler = urllib.request.ProxyHandler({})
opener = urllib.request.build_opener(proxy_handler)

BASE = "http://localhost:9433"


def req(method, path, body=None):
    url = f"{BASE}{path}"
    data = json.dumps(body).encode() if body else None
    headers = {"Content-Type": "application/json"} if body else {}
    r = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        resp = opener.open(r, timeout=10)
        return json.loads(resp.read())
    except Exception as e:
        return {"error": str(e)}


print("=" * 60)
print("MCP Server 快速测试")
print("=" * 60)

# 0. 先测后端是否活着
print("\n[0] 后端健康检查...")
r = req("GET", "/health")
print(f"  → {r}")

# 1. 直接测试 tools/list (通过 POST messages)
# 注意：MCP over SSE 需要先建立 SSE 连接才有 session
# 这里用最简单的方式：先拿 SSE 响应头，再发消息
print("\n[1] 测试 SSE 端点...")
try:
    r2 = urllib.request.urlopen(f"{BASE}/mcp/sse", timeout=5)
    print(f"  状态码: {r2.status}")
    print(f"  Content-Type: {r2.headers.get('Content-Type')}")
    # 读取第一行 SSE 数据
    start = time.time()
    data = b""
    while time.time() - start < 5:
        chunk = r2.read1(1024)
        if chunk:
            data += chunk
            text = data.decode()
            print(f"  SSE 数据: {text[:200]}")
            break
        time.sleep(0.1)
    r2.close()
except Exception as e:
    print(f"  ❌ SSE 连接失败: {e}")

# 2. 尝试通过 SSE + POST 方式测试 tools/list
# 创建一个线程读取 SSE，另一个线程发 POST
print("\n[2] 全链路测试（SSE + tools/list）...")
import threading

results = []


def sse_reader(url, results_list):
    """读取 SSE 流，收集事件"""
    try:
        r3 = urllib.request.urlopen(url, timeout=10)
        buf = b""
        while True:
            chunk = r3.read1(4096)
            if not chunk:
                break
            buf += chunk
            text = buf.decode()
            if "event: endpoint" in text:
                # 提取 session_id
                for line in text.split("\n"):
                    if line.startswith("data: "):
                        endpoint = line[6:]
                        results_list.append(("endpoint", endpoint))
            # 检查是否有 JSON-RPC 响应
            if '"jsonrpc"' in text:
                for line in text.split("\n"):
                    if line.startswith("data: ") and '"jsonrpc"' in line:
                        try:
                            data = json.loads(line[6:])
                            results_list.append(("response", data))
                        except:
                            pass
    except Exception as e:
        results_list.append(("error", str(e)))


# 启动 SSE 读取线程
t = threading.Thread(target=sse_reader, args=(f"{BASE}/mcp/sse", results), daemon=True)
t.start()
time.sleep(1)

# 发送 tools/list
print("  发送 tools/list 请求...")
try:
    msg_body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).encode()
    msg_req = urllib.request.Request(
        f"{BASE}/mcp/messages?session_id=test123",
        data=msg_body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    msg_resp = opener.open(msg_req, timeout=5)
    print(f"  POST 响应: {msg_resp.status}")
except Exception as e:
    print(f"  POST 失败: {e}")

time.sleep(2)

# 检查结果
for rtype, data in results:
    if rtype == "endpoint":
        print(f"  ✅ 收到 endpoint: {data}")
    elif rtype == "response":
        if "result" in data:
            tools = data["result"].get("tools", [])
            print(f"  ✅ tools/list 成功，共 {len(tools)} 个工具:")
            for t in tools:
                print(f"     · {t['name']}: {t['description']}")
        elif "error" in data:
            print(f"  ❌ 错误: {data['error']}")
    elif rtype == "error":
        print(f"  ⚠️  {data}")

print("\n" + "=" * 60)
print("测试完成")
print("=" * 60)
