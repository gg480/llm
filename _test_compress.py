"""验证 Headroom 压缩效果"""
import httpx, time, os

os.environ.pop("HTTP_PROXY", None)
os.environ.pop("HTTPS_PROXY", None)

# 英文长文本（headroom-ai kompress-base 主要训练语言）
long_text = "This is a long test message for compression verification. " * 500

with httpx.Client(timeout=60) as client:
    # 1. 英文长文本（应触发压缩）
    start = time.time()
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
    elapsed = time.time() - start
    print(f"[EN长文本] Status: {r.status_code}")
    print(f"[EN长文本] Latency: {elapsed:.2f}s")
    j = r.json()
    print(f"[EN长文本] Content: {j['choices'][0]['message']['content'][:60]}")
    print(f"[EN长文本] Model: {j['_llm_router']['actual_model']}")

    # 2. streaming 短文本（不触发压缩）
    r = client.post("http://localhost:9544/v1/chat/completions",
        json={
            "model": "autoRunning",
            "messages": [{"role": "user", "content": "hi"}],
            "stream": True,
            "max_tokens": 10,
        },
        headers={"Authorization": "Bearer test", "Content-Type": "application/json"})
    if r.status_code == 200:
        chunks = [l for l in r.iter_lines() if l.strip()]
        print(f"\n[短文本stream] Status: {r.status_code} - {len(chunks)} chunks")
    else:
        print(f"\n[短文本stream] Failed: {r.status_code}")

    # 3. 有工具调用（跳过压缩）
    r = client.post("http://localhost:9544/v1/chat/completions",
        json={
            "model": "autoRunning",
            "messages": [{"role": "user", "content": "hi"}],
            "tools": [{"type": "function", "function": {"name": "test"}}],
            "stream": False,
            "max_tokens": 10,
        },
        headers={"Authorization": "Bearer test", "Content-Type": "application/json"})
    print(f"\n[有工具] Status: {r.status_code}")

print("\n✅ 测试完成")
