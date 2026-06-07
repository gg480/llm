import os, httpx
key = os.environ.get("DEEPSEEK_API_KEY", "")
print(f"Key starts with: {key[:15]}...")
r = httpx.post(
    "https://api.deepseek.com/v1/chat/completions",
    headers={"Authorization": f"Bearer {key}"},
    json={"model": "deepseek-chat", "messages": [{"role": "user", "content": "hi"}], "stream": False},
    timeout=30,
)
print(f"Status: {r.status_code}")
if r.status_code == 200:
    print(f"Response: {r.json()['choices'][0]['message']['content'][:80]}")
else:
    print(f"Error: {r.text[:200]}")
