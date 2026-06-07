"""测试 LiteLLM 调用 DeepSeek"""
import os, asyncio, litellm

os.environ["DEEPSEEK_API_KEY"] = "sk-b99c28a49e874401b8206e7ce8ea5741"
print(f"Key set: {os.environ['DEEPSEEK_API_KEY'][:15]}...")
print(f"litellm.api_key: {getattr(litellm, 'api_key', 'N/A')}")

async def main():
    try:
        r = await litellm.acompletion(
            model="deepseek/deepseek-chat",
            messages=[{"role": "user", "content": "hi"}],
            max_tokens=50,
        )
        content = r.choices[0].message.content
        print(f"SUCCESS: {content[:100] if content else 'EMPTY'}")
    except Exception as e:
        print(f"ERROR: {e}")

asyncio.run(main())
