"""验证压缩是否生效 — 轻量测试"""
import os, httpx
os.environ.pop("HTTP_PROXY", None)
os.environ.pop("HTTPS_PROXY", None)

# 短文本验证
with httpx.Client(timeout=30) as client:
    # 短文本
    r = client.post("http://localhost:9544/v1/chat/completions",
        json={"model": "autoRunning", "messages": [{"role": "user", "content": "hi"}],
              "stream": False, "max_tokens": 5},
        headers={"Authorization": "Bearer test", "Content-Type": "application/json"})
    print(f"[短文本] Status: {r.status_code}")

    # streaming
    r2 = client.post("http://localhost:9544/v1/chat/completions",
        json={"model": "autoRunning", "messages": [{"role": "user", "content": "say hello"}],
              "stream": True, "max_tokens": 10},
        headers={"Authorization": "Bearer test", "Content-Type": "application/json"})
    print(f"[Streaming] Status: {r2.status_code}, ok: {r2.status_code == 200}")

    # 有工具调用（跳过压缩）
    r3 = client.post("http://localhost:9544/v1/chat/completions",
        json={"model": "autoRunning", "messages": [{"role": "user", "content": "hi"}],
              "tools": [{"type": "function", "function": {"name": "test"}}],
              "stream": False, "max_tokens": 5},
        headers={"Authorization": "Bearer test", "Content-Type": "application/json"})
    print(f"[有工具] Status: {r3.status_code}")

print("\n✅ 验证完成")
