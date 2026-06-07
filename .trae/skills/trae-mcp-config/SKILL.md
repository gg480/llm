---
name: "trae-mcp-config"
description: "配置 Trae CN IDE 的 MCP Server 连接。当需要将本地后端服务（SSE/HTTP 类型）接入 Trae CN 时调用。涵盖 stdio 桥接模式、全局 mcp.json 配置、故障排查。"
---

# Trae CN MCP 配置技能

## 定位

将本地后端服务的 MCP 能力接入 Trae CN IDE。由于 Trae CN **全局 mcp.json 只稳定支持 stdio（command）类型**，SSE/HTTP 类型的后端需要通过 stdio 桥接脚本转发。

## 适用场景

- 首次配置本地 MCP Server 到 Trae CN
- 遇到 MCP 一直显示"准备中"需要诊断
- 需要将 MCP 配置为全局（跨项目）可用

## 核心约束（Trae CN 特性）

| 特性 | 说明 |
|------|------|
| 全局配置路径 | `%APPDATA%\Trae CN\User\mcp.json` |
| 项目级配置路径 | `.trae/mcp.json`（项目根目录） |
| 全局支持类型 | **仅 stdio（command）**，不支持 url/SSE |
| 项目级支持类型 | 同时支持 stdio（command）和 url（SSE） |
| 工作目录 | 全局配置的工作目录不确定，需在桥接脚本中修正 |

**关键经验**：全局 mcp.json 如果使用 `url` 字段，Trae 会显示"准备中"——SSE 连接能建立但立即断开（`CancelledError`）。

## 实施步骤

### 第一步：确认后端 MCP Server 状态

```powershell
# 检查端口监听
netstat -ano | findstr :9433

# 测试 HTTP 直连端点
python -c "import httpx; r=httpx.post('http://localhost:9433/api/v1/mcp/tools/list', json={}, timeout=5); print(f'OK: {r.status_code}, tools: {len(r.json()[\"result\"][\"tools\"])}')"
```

确保后端 200 响应后再继续。

### 第二步：创建 stdio 桥接脚本

```python
# backend/mcp/bridge_stdio.py
"""MCP stdio 桥接"""

import json, logging, os, sys

# 自动将项目根加入 sys.path（解决工作目录不确定的问题）
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.abspath(os.path.join(_SCRIPT_DIR, "..", ".."))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import httpx

logging.basicConfig(level=logging.INFO, stream=sys.stderr)
logger = logging.getLogger("mcp-bridge")

MCP_HTTP_BASE = os.environ.get("MCP_HTTP_BASE", "http://localhost:9433")


def _send(resp):
    sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
    sys.stdout.flush()


async def main_loop():
    logger.info("MCP stdio 桥接启动: %s", MCP_HTTP_BASE)
    while True:
        line = sys.stdin.readline()
        if not line:
            break
        req = json.loads(line.strip())
        msg_id, method, params = req.get("id"), req.get("method"), req.get("params", {}) or {}

        if method == "initialize":
            _send({"jsonrpc":"2.0","id":msg_id,"result":{
                "protocolVersion":"2025-03-26",
                "capabilities":{"tools":{}},
                "serverInfo":{"name":"llm-router","version":"1.0.0"}}})

        elif method in ("notifications/initialized", "notifications/cancelled"):
            continue

        elif method == "tools/list":
            async with httpx.AsyncClient(timeout=10) as c:
                r = await c.post(f"{MCP_HTTP_BASE}/api/v1/mcp/tools/list", json={})
            _send({"jsonrpc":"2.0","id":msg_id,"result":r.json().get("result",{})})

        elif method == "tools/call":
            async with httpx.AsyncClient(timeout=180) as c:
                r = await c.post(f"{MCP_HTTP_BASE}/api/v1/mcp/tools/call",
                    json={"name":params.get("name"),"arguments":params.get("arguments",{})})
            _send({"jsonrpc":"2.0","id":msg_id,"result":r.json().get("result",{})})

        else:
            _send({"jsonrpc":"2.0","id":msg_id,"error":{"code":-32601,"message":f"未知方法: {method}"}})


if __name__ == "__main__":
    import asyncio
    asyncio.run(main_loop())
```

### 第三步：配置全局 mcp.json

路径：`%APPDATA%\Trae CN\User\mcp.json`

```json
{
  "mcpServers": {
    "llm-router": {
      "command": "python",
      "args": [
        "d:\\path\\to\\project\\backend\\mcp\\bridge_stdio.py"
      ],
      "env": {
        "MCP_HTTP_BASE": "http://localhost:9433",
        "PYTHONUTF8": "1",
        "START_MCP_TIMEOUT_MS": "120000",
        "RUN_MCP_TIMEOUT_MS": "300000"
      }
    }
  }
}
```

**注意**：
- `args` 中的路径**必须使用绝对路径**，不能用相对路径
- 路径中不要用 batch 文件绕一圈（中文路径会导致编码问题）
- 桥接脚本自带 `sys.path` 修正，不用担心工作目录

### 第四步：重启 Trae CN

修改 `mcp.json` 后**必须重启 Trae CN** 才能生效。

### 第五步：验证

```powershell
# 手动模拟 MCP 协议测试桥接
echo '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}' | python d:\path\to\project\backend\mcp\bridge_stdio.py
```

输出应包含完整的工具列表 JSON。

## 故障排查

### 现象：MCP 一直"准备中"

| 可能原因 | 诊断方法 | 解决方案 |
|---------|---------|---------|
| 后端未启动 | `netstat -ano \| findstr :端口` 无 LISTENING | 启动后端服务 |
| 后端进程假死 | 端口 LISTENING 但 HTTP 调用超时 | `Restart-Service LLMRouter-Backend` |
| 端口被占用 | 启动日志报 `Errno 10048` | 杀掉旧进程或用不同端口 |
| URL 模式不支持 | 日志显示 SSE 连接立即 CancelledError | 改用 stdio 桥接模式 |
| Python 找不到模块 | 日志报 `ModuleNotFoundError` | 桥接脚本头部加 `sys.path.insert` |
| 中文路径编码 | 日志报"不是内部或外部命令" | 不要用 batch 文件，直接写绝对路径 |

### 现象：tools/call 超时

- PaddleOCR 等耗时工具默认 120s 超时
- 在 mcp.json 的 `env` 中增大 `RUN_MCP_TIMEOUT_MS`
- 桥接脚本中 `httpx.AsyncClient(timeout=180)` 也要对应调大

## 服务部署保障

MCP 后端应该作为 Windows 服务托管（开机自启 + 崩溃重启）：

```powershell
# 使用 nssm 注册服务
.\scripts\nssm.exe install LLMRouter-Backend "python" `
    --AppDirectory "d:\path\to\project" `
    --AppParameters "-m uvicorn backend.api.server:app --host 0.0.0.0 --port 9433" `
    --DisplayName "LLM-Router Backend API" `
    --Description "MCP 后端服务 (port 9433)" `
    --Startup auto --AppExit Restart --AppThreshold 3
```

## 关联文件

| 文件 | 作用 |
|------|------|
| `backend/mcp/bridge_stdio.py` | stdio 桥接转发脚本 |
| `%APPDATA%\Trae CN\User\mcp.json` | Trae CN 全局 MCP 配置 |
| `.trae/mcp.json` | 项目级 MCP 配置 |
| `backend/mcp/server.py` | MCP Server（SSE + HTTP 双模） |
| `backend/mcp/tools.py` | 9 个 MCP 工具实现 |
| `backend/api/server.py` | FastAPI 入口（含 MCP 路由） |
