"""最小化 SSE 测试 - 排查 StreamingResponse 问题"""
import asyncio
import httpx


async def test_fastapi_sse():
    """测试 FastAPI 的标准 SSE 端点"""
    async with httpx.AsyncClient(timeout=10.0, trust_env=False) as c:
        # 先验证普通 GET 能用
        r = await c.get("http://localhost:9432/api/v2/health")
        print(f"health: {r.status_code}")

        # 再试 SSE
        print("\n测试 /mcp/sse...")
        try:
            async with c.stream("GET", "http://localhost:9432/mcp/sse") as resp:
                print(f"  状态码: {resp.status_code}")
                print(f"  Headers: {dict(resp.headers)}")
                i = 0
                async for line in resp.aiter_lines():
                    print(f"  SSE行: {line}")
                    i += 1
                    if i >= 3:
                        break
        except Exception as e:
            print(f"  SSE失败: {type(e).__name__}: {e}")


if __name__ == "__main__":
    asyncio.run(test_fastapi_sse())
