import httpx, json

body = {'model':'autoRunning','messages':[{'role':'user','content':'你好，回一句话'}],'stream':False}
r = httpx.post('http://localhost:9433/v1/chat/completions', json=body, timeout=120)
d = r.json()
content = d['choices'][0]['message']['content']
print(f'有返回内容, 长度: {len(content)} 字符')
print(content[:80])
print(f'完成原因: {d["choices"][0]["finish_reason"]}')
print(f'实际模型: {d["_llm_router"]["actual_model"]}')
