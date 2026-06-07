"""端到端验证压缩效果"""
import os, httpx
os.environ.pop("HTTP_PROXY", None)
os.environ.pop("HTTPS_PROXY", None)

with httpx.Client(timeout=30) as client:
    # 1. 长文本（应触发压缩）
    long_text = "This is a long test message for compression verification. " * 300
    r = client.post("http://localhost:9544/v1/chat/completions",
        json={
            "model": "autoRunning",
            "messages": [
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": long_text},
            ],
            "stream": False,
            "max_tokens": 20,
        },
        headers={"Authorization": "Bearer test", "Content-Type": "application/json"})
    print(f"[长文本] Status: {r.status_code}")
    if r.status_code == 200:
        j = r.json()
        print(f"  Model: {j['_llm_router']['actual_model']}")
        print(f"  Cost: ${j['_llm_router']['cost']}")
        print(f"  Response: {j['choices'][0]['message']['content'][:60]}")

    # 2. 短文本（不触发压缩）
    r2 = client.post("http://localhost:9544/v1/chat/completions",
        json={
            "model": "autoRunning",
            "messages": [{"role": "user", "content": "hi"}],
            "stream": False,
            "max_tokens": 10,
        },
        headers={"Authorization": "Bearer test", "Content-Type": "application/json"})
    print(f"\n[短文本] Status: {r2.status_code}")

    # 3. streaming
    r3 = client.post("http://localhost:9544/v1/chat/completions",
        json={
            "model": "autoRunning",
            "messages": [{"role": "user", "content": "say hello"}],
            "stream": True,
            "max_tokens": 10,
        },
        headers={"Authorization": "Bearer test", "Content-Type": "application/json"})
    if r3.status_code == 200:
        chunks = [l for l in r3.iter_lines() if l.strip() and l != "data: [DONE]"]
        print(f"\n[Streaming] {len(chunks)} chunks")
    else:
        print(f"\n[Streaming] Failed: {r3.status_code}")

    # 4. 有工具调用（跳过压缩）
    r4 = client.post("http://localhost:9544/v1/chat/completions",
        json={
            "model": "autoRunning",
            "messages": [{"role": "user", "content": "hi"}],
            "tools": [{"type": "function", "function": {"name": "test"}}],
            "stream": False,
            "max_tokens": 10,
        },
        headers={"Authorization": "Bearer test", "Content-Type": "application/json"})
    print(f"\n[有工具] Status: {r4.status_code}")

print("\n✅ 端到端测试完成")
