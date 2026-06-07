# LLM-Router API 接口文档

**版本**: 1.0.0  
**基础 URL**: `http://localhost:9433`  
**格式**: JSON  
**字符集**: UTF-8

---

## 目录

- [OpenAI 兼容接口（IDE 集成）](#1-openai-兼容接口ide-集成)
- [聊天接口](#2-聊天接口)
- [监控查询接口](#3-监控查询接口)
- [MF 路由接口](#4-mf-路由接口micro-footprint)
- [缓存接口](#5-缓存接口)
- [SOP 流程接口](#6-sop-流程接口)
- [智能路由模块](#7-智能路由模块)
- [数据模型](#8-数据模型)
- [路由配置](#9-路由配置)
- [错误码](#10-错误码)
- [调用示例](#11-调用示例)
- [MCP 工具接口契约](#15-mcp-工具接口契约sprint-19-新增)

---

## 1. OpenAI 兼容接口（IDE 集成）

用于 Trae / Cursor / 其他 IDE 的自定义 Provider 对接，
完全兼容 OpenAI Chat Completions 格式。

### 1.1 模型列表

```
GET /v1/models
```

**返回示例**

```json
{
  "object": "list",
  "data": [
    {"id": "deepseek-v4-pro", "object": "model", "created": 1779864038, "owned_by": "deepseek"},
    {"id": "gpt-4o-mini",    "object": "model", "created": 1779864038, "owned_by": "llm-router"},
    {"id": "local-coder",    "object": "model", "created": 1779864038, "owned_by": "ollama"}
  ]
}
```

**说明**：返回 4 个真实模型 + 6 个常用别名（gpt-4、gpt-4o、claude-sonnet 等），
IDE 可选择列表中任意模型名发起请求，路由引擎会根据 `model_mapping` 自动映射任务类型。

### 1.2 聊天补全（核心）

```
POST /v1/chat/completions
```

**请求体**

```json
{
  "model": "gpt-4o-mini",
  "messages": [
    {"role": "system", "content": "可选的系统提示"},
    {"role": "user", "content": "你好"}
  ],
  "temperature": 0.7,
  "max_tokens": 4096,
  "stream": false,
  "tools": [
    {
      "type": "function",
      "function": {
        "name": "get_weather",
        "description": "获取天气",
        "parameters": {"type": "object", "properties": {}}
      }
    }
  ],
  "tool_choice": "auto"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `model` | string | 是 | 模型名（真实模型或别名） |
| `messages[].role` | string | 是 | `system` / `user` / `assistant` |
| `messages[].content` | string 或 array | 是 | 文本或 `[{"type":"text","text":"..."}]` |
| `temperature` | float | 否 | 默认 0.7 |
| `max_tokens` | int | 否 | 默认 4096 |
| `stream` | bool | 否 | 默认 false，当前忽略该参数返回完整响应 |
| `tools` | array | 否 | 函数调用定义 |
| `tool_choice` | string | 否 | `"auto"` / `"none"` / `{"type":"function","function":{"name":"..."}}` |

**响应体**

```json
{
  "id": "chatcmpl-1779867201",
  "object": "chat.completion",
  "created": 1779867201,
  "model": "gpt-4o-mini",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "你好！有什么可以帮助你的吗？"
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 8,
    "completion_tokens": 12,
    "total_tokens": 20
  },
  "_llm_router": {
    "task_id": "quick-response",
    "task_name": "快速响应",
    "quality_score": 96.0,
    "cost": 0.0,
    "latency_ms": 1850.42
  }
}
```

| 字段 | 说明 |
|------|------|
| `choices[].message.content` | 模型生成的文本 |
| `choices[].finish_reason` | `"stop"` 正常完成 / `"error"` 出错 |
| `usage` | Token 用量统计 |
| `_llm_router` | 路由元信息：任务类型、质量评分、成本、延迟 |

**特殊处理说明**

- `content` 为数组时自动提取 text 部分（兼容 Trae 的多模态格式）
- `stream: true` 忽略，直接返回完整 JSON 响应
- 未知字段全部忽略（`extra = "ignore"`）
- 工具调用（tools）当前透传给上游 LLM

---

## 2. 聊天接口

### 2.1 聊天（指定任务类型）

```
POST /api/v1/chat
```

**请求体**

```json
{
  "task_id": "code-generation",
  "message": "用 Python 写一个快速排序",
  "temperature": 0.7,
  "max_tokens": 4096
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `task_id` | string | 是 | 任务类型标识（见 §7 路由配置） |
| `message` | string | 是 | 用户输入 |
| `temperature` | float | 否 | 默认 0.7 |
| `max_tokens` | int | 否 | 默认 4096 |

**响应体**

```json
{
  "success": true,
  "data": {
    "content": "def quicksort(arr):...",
    "model": "ollama/local-coder",
    "input_tokens": 15,
    "output_tokens": 89,
    "cost": 0.0,
    "latency_ms": 8750.33,
    "error": null,
    "quality_score": 92.0,
    "quality_breakdown": {
      "latency_score": 80,
      "token_efficiency_score": 100,
      "error_penalty": 0,
      "description": "综合得分: 延迟分=80(权重0.4) + Token效率分=100(权重0.2) - 错误扣分=0(权重0.4)"
    }
  }
}
```

| 字段 | 说明 |
|------|------|
| `success` | 是否成功 |
| `data.content` | 模型回复文本 |
| `data.model` | 实际使用的模型（provider/model） |
| `data.cost` | 调用成本（美元） |
| `data.quality_score` | 质量评分（0-100） |
| `data.quality_breakdown` | 评分明细 |

### 2.2 聊天（流式）

```
POST /api/v1/chat/stream
```

**请求体**：同 2.1

**响应**：Server-Sent Events

```
data: {"type": "meta", "task_id": "code-generation"}

data: {"type": "token", "content": "def"}

data: {"type": "token", "content": " quicksort"}

data: {"type": "done", "finish_reason": "stop"}
```

### 2.3 意图识别 + 聊天

```
POST /api/v1/chat/clarify
```

识别用户输入意图，返回推荐任务类型。

**请求体**

```json
{
  "message": "帮我写一个排序算法"
}
```

**响应体**

```json
{
  "success": true,
  "data": {
    "intent": "code-generation",
    "confidence": 0.85,
    "alternatives": [
      {"intent": "deep-thinking", "confidence": 0.10}
    ]
  }
}
```

### 2.4 意图确认 + 聊天

```
POST /api/v1/chat/clarify-and-chat
```

确认意图后带上下文执行聊天。

**请求体**

```json
{
  "message": "用 Python 写",
  "confirmed_intent": "code-generation"
}
```

**响应体**

```json
{
  "success": true,
  "data": {
    "content": "def ...",
    "model": "ollama/local-coder",
    "cost": 0.0,
    "quality_score": 92.0,
    "confirmed_intent": "code-generation",
    "context_used": true,
    "context_files": 2
  }
}
```

---

## 3. 监控查询接口

### 3.1 模型列表

```
GET /api/v1/models
```

```json
{"success": true, "data": [{"provider": "ollama", "model": "local-coder", "tier": "local"}, ...]}
```

### 3.2 任务类型列表

```
GET /api/v1/tasks
```

```json
{"success": true, "data": [{"id": "code-generation", "name": "代码生成", "description": "..."}, ...]}
```

### 3.3 调用记录

```
GET /api/v1/calls?limit=50
```

```json
{"success": true, "data": [{"id": 1, "task_id": "quick-response", "provider": "ollama", "model": "tinyllama", "latency_ms": 1850, "cost": 0.0, "status": "success"}, ...]}
```

### 3.4 成本分析

```
GET /api/v1/costs
```

```json
{
  "success": true,
  "data": {
    "by_provider": {"deepseek": 0.00045, "ollama": 0.0},
    "by_date": [{"date": "2026-05-27", "total_cost": 0.00045, "total_calls": 5}]
  }
}
```

### 3.5 质量报告

```
GET /api/v1/quality?limit=100
```

### 3.6 优化建议

```
GET /api/v1/optimize?limit=200
```

### 3.7 统计概览

```
GET /api/v1/stats
```

```json
{
  "success": true,
  "data": {
    "total_calls": 42,
    "error_calls": 2,
    "error_rate": 4.8,
    "total_cost": 0.00048,
    "active_models": 4
  }
}
```

---

## 4. MF 路由接口（Micro-Footprint）

MF 路由基于历史调用数据自动判断弱模型（如 tinyllama）是否能胜任，
当信心不足时自动切换到强模型（如 local-qwen）。

### 4.1 MF 判断 + 路由

```
POST /api/v1/mf-route
```

**请求体**

```json
{"message": "1+1=?", "temperature": 0.7, "max_tokens": 4096}
```

### 4.2 MF 纯预测（不调用模型）

```
POST /api/v1/mf-predict
```

**请求体**

```json
{"message": "1+1=?"}
```

**响应**

```json
{
  "success": true,
  "data": {
    "win_rate": 0.95,
    "threshold": 0.5,
    "use_strong": true
  }
}
```

---

## 5. 失败日志接口

### 5.1 查询失败记录

```
GET /api/v1/failures?days=7&status_code=422
```

| 参数 | 类型 | 默认 | 说明 |
|------|------|------|------|
| `days` | int | 7 | 最近 N 天 |
| `status_code` | int | 全部 | 按 HTTP 状态码过滤 |

### 5.2 失败报告（聚合）

```
GET /api/v1/failures/report?days=7
```

```json
{
  "success": true,
  "data": {
    "total": 3,
    "by_status": [
      {
        "status_code": 422,
        "count": 3,
        "samples": [
          {"timestamp": "2026-05-27T09:33:25Z", "method": "POST", "path": "/v1/chat/completions", "status_code": 422, "latency_ms": 13}
        ]
      }
    ]
  }
}
```

---

## 5. 缓存接口

基于 SQLite 存储 + SHA256 缓存键 + LRU 淘汰（上限 50000 条）。
仅缓存 `temperature=0` 的确定性请求。

### 5.1 缓存统计

```
GET /api/v1/cache/stats
```

**响应体**

```json
{
  "success": true,
  "data": {
    "entries": 42,
    "expired": 0,
    "access_count": 184,
    "hits": 128,
    "misses": 372,
    "hit_rate": 0.256
  }
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `entries` | int | 当前缓存条目数（含过期） |
| `expired` | int | 已过期未清理条目数 |
| `access_count` | int | 历史总访问次数 |
| `hits` | int | 缓存命中次数（进程内） |
| `misses` | int | 缓存未命中次数（进程内） |
| `hit_rate` | float | 命中率 `hits/(hits+misses)` (0~1) |

### 5.2 清空缓存

```
POST /api/v1/cache/clear
```

**请求体**: 无

**响应体**

```json
{
  "success": true,
  "message": "缓存已清空"
}
```

---

## 6. SOP 流程接口

SOP 引擎通过 YAML 模板定义标准操作流程，支持状态持久化（`~/.llm-router/sop-state/`）。
当前提供 **CLI 接口**（HTTP API 为 [TODO]）。

### 6.1 CLI 子命令

所有 SOP 操作通过 `llm-router.bat sop` 子命令执行：

| 命令 | 说明 |
|------|------|
| `sop list` | 列出所有运行实例 |
| `sop start <template>` | 启动新 SOP（模板名: `new-feature` / `bug-fix`） |
| `sop status <sop_id>` | 查看执行状态 |
| `sop advance <sop_id> <step_id>` | 标记步骤完成并推进 |
| `sop block <sop_id> <step_id> <reason>` | 标记步骤为阻塞 |

### 6.2 可用模板

```
llm-router.bat sop list
```

**输出示例**

```
共 2 个 SOP 实例:
  new-feature-a1b2c3d4  [新功能开发] 进度: 28.6%
  bug-fix-e5f6g7h8     [Bug 修复]     进度: 0.0%
```

内置模板（`backend/sop/templates/`）:

| 文件名 | 名称 | 步骤数 | 适用场景 |
|--------|------|:------:|----------|
| `new-feature.yaml` | 新功能开发 | 7 | 需求 → 设计 → 开发 → 联调 → 上线 |
| `bug-fix.yaml` | Bug 修复 | 7 | 复现 → 分析 → 修复 → 审查 → 发布 |

### 6.3 启动 SOP

```powershell
llm-router.bat sop start new-feature
```

**输出示例**

```
已启动 SOP: new-feature-a1b2c3d4
  名称: 新功能开发
  总步骤: 7
  当前步骤: 需求分析
```

### 6.4 查看状态

```powershell
llm-router.bat sop status new-feature-a1b2c3d4
```

**输出示例**

```
SOP: 新功能开发 (new-feature-a1b2c3d4)
进度: 28.6% (2/7)
当前步骤: 技术设计 (technical-design)

步骤状态:
  ✓ 需求分析 (completed)
  ◉ 技术设计 (in_progress)
  ○ 后端开发 (pending)
  ○ 前端开发 (pending)
  ○ 联调测试 (pending)
  ○ 上线部署 (pending)
  ○ 线上验证 (pending)
```

### 6.5 推进步骤

```powershell
llm-router.bat sop advance new-feature-a1b2c3d4 technical-design
```

**输出示例**

```
步骤 technical-design 已完成
当前进度: 42.9%
下一步: 后端开发 (backend-development)
```

### 6.6 标记阻塞

```powershell
llm-router.bat sop block new-feature-a1b2c3d4 backend-development "等待 API 接口评审"
```

**输出示例**

```
步骤 backend-development 已标记为阻塞
原因: 等待 API 接口评审
```

### 6.7 [TODO] HTTP API 规划

以下 REST 接口已规划但尚未实现：

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/v1/sop/templates` | 列出可用模板 |
| POST | `/api/v1/sop/runs` | 初始化运行实例 |
| GET | `/api/v1/sop/runs/{run_id}` | 查看运行状态 |
| POST | `/api/v1/sop/runs/{run_id}/advance` | 推进步骤 |
| POST | `/api/v1/sop/runs/{run_id}/block` | 标记阻塞 |
| GET | `/api/v1/sop/runs` | 列出所有运行实例 |

---

## 7. 智能路由模块

### 7.1 RouterProvider（新增）

基于输入特征自动选择最优模型路由的 Provider 包装器，位于 `backend/providers/router_provider.py`。

**路由决策逻辑**

| 条件 | 主路由 | 备路由 |
|------|--------|--------|
| tokens < 500 且非代码 | ollama/qwen2.5:7b（本地免费） | deepseek/deepseek-v4-flash |
| tokens >= 500 或代码请求 | deepseek/deepseek-v4-flash（云端） | ollama/qwen2.5:7b |

- Token 估算：优先使用 tiktoken cl100k_base，回退字符数/3.5
- 代码检测：正则匹配 `import`、`def`、`class`、`function`、`SELECT` 等代码关键字
- Fallback：primary 不可用时自动降级

---

## 8. 数据模型

### 8.1 Provider 配置（config.yaml）

```yaml
providers:
  deepseek:
    enabled: true
    api_key_env: DEEPSEEK_API_KEY
    base_url: "https://api.deepseek.com"
    models:
      - id: deepseek-v4-flash
        tier: budget
        cost_per_mtok_input: 0.30
        cost_per_mtok_output: 0.50

  ollama:
    enabled: true
    base_url: "http://localhost:11434"
    models:
      - id: qwen2.5:7b
        tier: local
        cost_per_mtok_input: 0
        cost_per_mtok_output: 0
      - id: qwen2.5:7b-q4_k_m
        tier: local
        cost_per_mtok_input: 0
        cost_per_mtok_output: 0
```

| 字段 | 说明 |
|------|------|
| `enabled` | 是否启用 |
| `api_key_env` | 环境变量名（云端 API） |
| `base_url` | API 地址 |
| `tier` | `local`（免费） / `budget`（低成本） / `premium`（高成本） |

### 8.2 路由规则（rules.yaml）

```yaml
tasks:
  - name: 代码生成
    id: code-generation
    routing:
      primary:
        provider: ollama
        model: qwen2.5:7b
      fallback:
        provider: deepseek
        model: deepseek-v4-flash
      timeout_seconds: 120
```

| 字段 | 说明 |
|------|------|
| `routing.primary` | 首选路由 |
| `routing.fallback` | 主路由失败时降级 |
| `timeout_seconds` | 单次调用超时 |

### 8.3 代理映射（config.yaml proxy.model_mapping）

| IDE 模型名 | 映射到任务类型 |
|-----------|--------------|
| `deepseek-chat` | `quick-response` |
| `deepseek-v4-flash` | `quick-response` |
| `deepseek-v4-pro` | `deep-thinking` |
| `gpt-4` | `deep-thinking` |
| `gpt-4o` | `code-generation` |
| `gpt-4o-mini` | `quick-response` |

---

## 9. 路由配置

| 任务 ID | 名称 | 主路由 | 备路由 | 超时 | 典型场景 |
|---------|------|--------|--------|:----:|----------|
| `code-generation` | 代码生成 | qwen2.5:7b | deepseek-v4-flash | 120s | 写函数、生成测试 |
| `deep-thinking` | 深度推理 | deepseek-v4-pro | qwen2.5:7b | 120s | 架构设计、代码审查 |
| `local-only` | 本地执行 | qwen2.5:7b | qwen2.5:7b-q4_k_m | 120s | 离线任务、敏感数据 |
| `quick-response` | 快速响应 | qwen2.5:7b | deepseek-v4-flash | 10s | 简单问答、文案 |
| `fallback` | 兜底 | deepseek-v4-flash | qwen2.5:7b | 120s | 未匹配的任务 |

---

## 10. 错误码

| HTTP | 说明 | 处理方式 |
|:----:|------|----------|
| 200 | 成功 | - |
| 400 | 请求参数错误 | 检查必填字段和类型 |
| 422 | 请求体验证失败 | 检查字段格式（常见于 content 数组、tools 等） |
| 500 | 服务端错误 | 查看 `GET /api/v1/failures` 获取详细错误 |
| 502 | 后端进程异常 | 重启 `start.bat` 或检查 `uvicorn` 进程 |

**422 常见原因**

- `tools` 字段格式错误 → 检查 function 定义
- `messages[].content` 类型不匹配 → 支持 string 和 array 两种格式
- 请求体超出大小限制 → 单请求建议 < 10MB

---

## 11. 调用示例

### PowerShell

```powershell
# 聊天（指定代码生成任务）
$body = '{"task_id":"code-generation","message":"用Python写快排"}'
Invoke-RestMethod -Uri "http://localhost:9433/api/v1/chat" -Method POST -Body $body -ContentType "application/json"

# 查看统计
Invoke-RestMethod -Uri "http://localhost:9433/api/v1/stats"

# 查看缓存统计
Invoke-RestMethod -Uri "http://localhost:9433/api/v1/cache/stats"

# 清空缓存
Invoke-RestMethod -Uri "http://localhost:9433/api/v1/cache/clear" -Method POST
```

### Python

```python
import httpx

# OpenAI 兼容接口（IDE 集成）
body = {
    "model": "gpt-4o-mini",
    "messages": [{"role": "user", "content": "1+1=?"}],
    "stream": False,
}
r = httpx.post("http://localhost:9433/v1/chat/completions", json=body, timeout=30)
print(r.json()["choices"][0]["message"]["content"])

# 指定任务类型
body = {"task_id": "code-generation", "message": "写一个 LRU Cache"}
r = httpx.post("http://localhost:9433/api/v1/chat", json=body, timeout=60)
print(r.json()["data"]["content"])

# 查看失败记录
r = httpx.get("http://localhost:9433/api/v1/failures/report")
print(r.json()["data"])

# 查看缓存统计
r = httpx.get("http://localhost:9433/api/v1/cache/stats")
print(r.json()["data"])
```

### CLI（llm-router.bat）

```powershell
# 查看可用模型
llm-router.bat models

# 查看可用任务类型
llm-router.bat tasks

# 代码生成（本地模型）
llm-router.bat chat code-generation "用 Python 写一个异步 HTTP 客户端"

# 深度推理（DeepSeek API）
llm-router.bat chat deep-thinking "分析这个架构的风险"

# 查看成本
llm-router.bat cost

# SOP 流程管理
llm-router.bat sop list
llm-router.bat sop start new-feature
llm-router.bat sop status <sop_id>
llm-router.bat sop advance <sop_id> <step_id>
llm-router.bat sop block <sop_id> <step_id> <reason>
```

---

## 12. autoRunning 单模型代理接口（:9433）

**基础 URL**: `http://localhost:9433`  
**定位**: Trae IDE 仅配置 `autoRunning` 一个虚拟模型，后端自动路由到实际 LLM。  
**架构说明**: 详见 [D-AUTORUN-001](.trae/memory/decisions.md)。

### 12.1 聊天补全

```
POST /v1/chat/completions
```

**请求体**

```json
{
  "model": "autoRunning",
  "messages": [
    {"role": "system", "content": "可选的系统提示"},
    {"role": "user", "content": "你好"}
  ],
  "temperature": 0.7,
  "max_tokens": 4096,
  "stream": false,
  "tools": [
    {
      "type": "function",
      "function": {
        "name": "get_weather",
        "description": "获取天气",
        "parameters": {"type": "object", "properties": {}}
      }
    }
  ],
  "tool_choice": "auto"
}
```

**请求字段说明**

| 字段 | 类型 | 必填 | 默认 | 说明 |
|------|------|------|:----:|------|
| `model` | string | 是 | - | **必须为 `"autoRunning"`**，其他值返回 400 |
| `messages[].role` | string | 是 | - | `system` / `user` / `assistant` |
| `messages[].content` | string 或 array | 是 | - | 纯文本字符串，或 `[{"type":"text","text":"..."}]` 数组 |
| `stream` | bool | 否 | `false` | `true` 启用 SSE 流式响应 |
| `temperature` | float | 否 | `0.7` | 采样温度 (0.0~2.0) |
| `max_tokens` | int | 否 | `4096` | 最大生成 Token 数 (1~32768) |
| `tools` | array | 否 | - | 函数调用定义，见 [OpenAI Tool Calling](https://platform.openai.com/docs/guides/function-calling) |
| `tool_choice` | string / object | 否 | `"auto"` | `"auto"` / `"none"` / `{"type":"function","function":{"name":"..."}}` |

---

#### 12.1.1 非流式响应（stream=false）

**HTTP 200**

```json
{
  "id": "chatcmpl-aur-1780257000",
  "object": "chat.completion",
  "created": 1780257000,
  "model": "autoRunning",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "你好！我是 LLM-Router，有什么可以帮助你的吗？"
      },
      "finish_reason": "stop",
      "logprobs": null
    }
  ],
  "usage": {
    "prompt_tokens": 10,
    "completion_tokens": 18,
    "total_tokens": 28
  },
  "_llm_router": {
    "actual_model": "ollama/qwen2.5:7b",
    "actual_provider": "ollama",
    "task_id": "quick-response",
    "task_name": "快速响应",
    "quality_score": 95.0,
    "cost": 0.0,
    "latency_ms": 1850.42
  }
}
```

**响应字段说明**

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | string | 格式 `chatcmpl-aur-{unix_timestamp}` |
| `object` | string | 固定 `"chat.completion"` |
| `model` | string | 固定 `"autoRunning"` |
| `choices[].message.content` | string | 模型生成的文本内容 |
| `choices[].message.tool_calls` | array | 函数调用请求（如有，见 §12.3 透传规则） |
| `choices[].finish_reason` | string | `"stop"` / `"length"` / `"tool_calls"` / `"error"` |
| `usage.prompt_tokens` | int | 输入 Token 数 |
| `usage.completion_tokens` | int | 输出 Token 数 |
| `usage.total_tokens` | int | 总 Token 数 |
| `_llm_router.actual_model` | string | 后端实际调用的模型（`provider/model`） |
| `_llm_router.actual_provider` | string | 实际 Provider 名称 |
| `_llm_router.task_id` | string | 路由匹配的任务类型 ID |
| `_llm_router.quality_score` | float | 质量评分 (0~100) |
| `_llm_router.cost` | float | 调用成本（美元） |
| `_llm_router.latency_ms` | float | 端到端延迟（毫秒） |

---

#### 12.1.2 流式响应（stream=true）

**传输协议**: Server-Sent Events (SSE)  
**Content-Type**: `text/event-stream`  
**编码**: UTF-8

**响应流示例**

```
data: {"id":"chatcmpl-aur-1780257001","object":"chat.completion.chunk","created":1780257001,"model":"autoRunning","choices":[{"index":0,"delta":{"role":"assistant","content":""},"finish_reason":null,"logprobs":null}]}

data: {"id":"chatcmpl-aur-1780257001","object":"chat.completion.chunk","created":1780257001,"model":"autoRunning","choices":[{"index":0,"delta":{"content":"你好"},"finish_reason":null,"logprobs":null}]}

data: {"id":"chatcmpl-aur-1780257001","object":"chat.completion.chunk","created":1780257001,"model":"autoRunning","choices":[{"index":0,"delta":{"content":"！"},"finish_reason":null,"logprobs":null}]}

data: {"id":"chatcmpl-aur-1780257001","object":"chat.completion.chunk","created":1780257001,"model":"autoRunning","choices":[{"index":0,"delta":{"content":"我是 LLM-Router"},"finish_reason":null,"logprobs":null}]}

data: {"id":"chatcmpl-aur-1780257001","object":"chat.completion.chunk","created":1780257001,"model":"autoRunning","choices":[{"index":0,"delta":{},"finish_reason":"stop","logprobs":null}]}

data: [DONE]
```

**流式事件类型**

| 事件 | 出现时机 | 说明 |
|------|----------|------|
| 角色声明 | 第一个 chunk | `delta.role` = `"assistant"`, `delta.content` = `""` |
| 内容块 | 中间 N 个 chunk | `delta.content` 携带增量文本 |
| 终止声明 | 最后一个内容 chunk | `finish_reason` 非 null，`delta` 为空对象 `{}` |
| `[DONE]` | 尾部信号 | 纯文本 `data: [DONE]`，整个流结束 |

**流式响应字段说明**

| 字段 | 举例 | 说明 |
|------|------|------|
| `id` | `chatcmpl-aur-1780257001` | 与首个 chunk 相同，后续 chunk 复用 |
| `object` | `chat.completion.chunk` | 固定值 |
| `choices[].delta.role` | `"assistant"` | 仅在第一个 chunk 出现 |
| `choices[].delta.content` | `"你好"` | 增量文本，逐次拼接得到完整回复 |
| `choices[].delta.tool_calls` | `[...]` | 函数调用增量（如有） |
| `choices[].finish_reason` | `null` / `"stop"` | 非最后一个 chunk 为 `null`，末 chunk 为 `"stop"` / `"length"` / `"tool_calls"` |

**注意事项**
- 客户端应拼接同一 `id` 下所有 `delta.content` 得到完整回复
- `role` 只在第一个 chunk 出现一次，后续 chunk 仅有 `content`
- `finish_reason` 为 `null` 时表示流尚未结束
- **流式 tool_calls**：当后端返回 tool_calls 时，以 `delta.tool_calls` 增量格式逐 chunk 透传，格式详见 [§12.2.3](#1223-流式-tool_calls-增量格式)
- **_llm_router 元信息**：在流式模式下，可在末尾追加一个含 `_llm_router` 元信息的非标准 chunk（预留），客户端应忽略未知字段

---

#### 12.1.3 错误响应格式

**HTTP 400 — 请求参数错误**

```json
{
  "error": {
    "message": "model 字段必须为 'autoRunning'，收到: 'gpt-4'",
    "type": "invalid_request_error",
    "code": "invalid_model",
    "param": "model"
  }
}
```

**HTTP 422 — 请求体验证失败**

```json
{
  "error": {
    "message": "messages 字段缺失或为空",
    "type": "invalid_request_error",
    "code": "missing_messages",
    "param": "messages"
  }
}
```

**HTTP 503 — 服务不可用（Provider 全部不可用）**

```json
{
  "error": {
    "message": "所有 provider 不可用",
    "type": "provider_error",
    "code": "provider_unavailable"
  }
}
```

**HTTP 500 — 服务端内部错误**

```json
{
  "error": {
    "message": "后端处理异常，请稍后重试",
    "type": "server_error",
    "code": "internal_error"
  }
}
```

**错误响应通用结构**

| 字段 | 类型 | 说明 |
|------|------|------|
| `error.message` | string | 人类可读的错误描述 |
| `error.type` | string | 错误类别：`invalid_request_error` / `server_error` / `rate_limit_error` / `timeout_error` |
| `error.code` | string | 机器可读的错误码（见下表） |
| `error.param` | string | 可选的参数名，指明哪个参数出错 |

**错误码一览**

| `code` | HTTP | 说明 |
|--------|:----:|------|
| `invalid_model` | 400 | `model` 不是 `"autoRunning"` |
| `missing_messages` | 422 | `messages` 缺失、空数组或内容为空 |
| `invalid_messages_format` | 422 | `messages[].content` 类型不合法 |
| `invalid_tools_format` | 422 | `tools` 字段格式错误 |
| `invalid_tool_choice` | 422 | `tool_choice` 值不合法 |
| `invalid_temperature` | 422 | `temperature` 超出 [0, 2] 范围 |
| `invalid_max_tokens` | 422 | `max_tokens` 超出 [1, 32768] 范围 |
| `provider_timeout` | 500 | 后端模型调用超时 |
| `provider_unavailable` | 503 | 后端 Provider 全部不可用 |
| `rate_limited` | 429 | 请求被限流 |
| `internal_error` | 500 | 未预期的内部错误 |

---

### 12.2 Tool Calls 透传规则

#### 12.2.1 数据流

```
请求端 (Trae/Cursor)
    │  POST /v1/chat/completions  { tools, tool_choice, messages }
    ▼
LLM-Router (autoRunning 代理)
    │  1. 解析 tools 定义
    │  2. 转发给实际后端模型（含 tools）
    │  3. 检查后端响应
    ▼
实际后端模型 (ollama / deepseek-flash / deepseek-pro)
    │  返回 tool_calls 或普通文本
    ▼
LLM-Router (autoRunning 代理)
    │  a) 后端支持 tool_calls → 直接透传
    │  b) 后端不支持 tool_calls → 降级处理
    ▼
返回端 (Trae/Cursor)
    │  标准 choices[].message.tool_calls 格式
```

#### 12.2.2 透传规则

| 场景 | 行为 |
|------|------|
| 后端模型支持 tool_calls 并返回 | 原封不动透传到响应 `choices[].message.tool_calls` |
| 后端模型不支持 tool_calls | 降级：在响应中返回一条 `content` 说明"该模型不支持工具调用"，`finish_reason` = `"stop"` |
| 请求未携带 `tools` 字段 | 正常对话，不涉及 tool_calls |
| 流式模式下 tool_calls | 在 `delta.tool_calls` 中逐 chunk 透传，遵循 OpenAI 流式 tool_calls 增量格式 |

<a id="1223-流式-tool_calls-增量格式"></a>
#### 12.2.3 流式 tool_calls 增量格式

```
data: {"id":"chatcmpl-aur-...","object":"chat.completion.chunk","choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"id":"call_abc123","type":"function","function":{"name":"get_weather","arguments":""}}]},"finish_reason":null}]}

data: {"id":"chatcmpl-aur-...","object":"chat.completion.chunk","choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"function":{"arguments":"{\"loc"}}]},"finish_reason":null}]}

data: {"id":"chatcmpl-aur-...","object":"chat.completion.chunk","choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"function":{"arguments":"ation\": \"Beijing\"}"}}]},"finish_reason":null}]}

data: {"id":"chatcmpl-aur-...","object":"chat.completion.chunk","choices":[{"index":0,"delta":{},"finish_reason":"tool_calls"}]}

data: [DONE]
```

> **注意**：客户端需要按 `tool_calls[].index` 将不同函数调用的参数增量分组拼接。

---

### 12.3 特殊处理说明

| 规则 | 说明 |
|------|------|
| `model` 校验 | 仅接受 `"autoRunning"`，其他值立即返回 400 错误 |
| 请求字段过滤 | 未知字段全部忽略（`extra = "ignore"`） |
| `content` 数组 | 自动提取 text 部分（兼容 Trae 多模态格式） |
| 路由不可用 | 按 primary → fallback → error 顺序降级，全部不可用时返回 500 |
| 超时处理 | 超过任务配置的超时秒数后返回 500 `provider_timeout` |
| `_llm_router` 元信息 | 始终在非流式响应中附加，流式响应可在末尾追加一个含 `_llm_router` 的非标准 chunk（预留） |

---

### 12.4 调用示例

#### cURL

```bash
# 非流式
curl -X POST http://localhost:9433/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "autoRunning",
    "messages": [{"role": "user", "content": "你好"}],
    "stream": false
  }'

# 流式
curl -X POST http://localhost:9433/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "autoRunning",
    "messages": [{"role": "user", "content": "你好"}],
    "stream": true
  }'
```

#### Python (httpx)

```python
import httpx
import json

BASE_URL = "http://localhost:9433"
client = httpx.Client(timeout=60)

# 非流式
resp = client.post(f"{BASE_URL}/v1/chat/completions", json={
    "model": "autoRunning",
    "messages": [{"role": "user", "content": "1+1=?"}],
    "stream": False,
})
data = resp.json()
print(data["choices"][0]["message"]["content"])
print("实际模型:", data["_llm_router"]["actual_model"])

# 流式（SSE 解析示例）
import httpx

with httpx.stream("POST", f"{BASE_URL}/v1/chat/completions", json={
    "model": "autoRunning",
    "messages": [{"role": "user", "content": "你好"}],
    "stream": True,
}, timeout=60) as response:
    full_content = ""
    for line in response.iter_lines():
        if line.startswith("data: "):
            payload = line[6:]
            if payload == "[DONE]":
                break
            chunk = json.loads(payload)
            delta = chunk["choices"][0]["delta"]
            if "content" in delta and delta["content"]:
                full_content += delta["content"]
            if chunk["choices"][0]["finish_reason"]:
                print("流结束, reason:", chunk["choices"][0]["finish_reason"])
    print("完整内容:", full_content)
```

#### PowerShell

```powershell
# 非流式
$body = '{"model":"autoRunning","messages":[{"role":"user","content":"你好"}],"stream":false}'
Invoke-RestMethod -Uri "http://localhost:9433/v1/chat/completions" -Method POST -Body $body -ContentType "application/json"

# 流式（需要 PowerShell 7+ 的 Stream 支持）
$body = '{"model":"autoRunning","messages":[{"role":"user","content":"你好"}],"stream":true}'
Invoke-RestMethod -Uri "http://localhost:9433/v1/chat/completions" -Method POST -Body $body -ContentType "application/json"
```

---

## 13. 项目管理 · 状态演变视图接口（Sprint 17 新增）

**基础 URL**: `http://localhost:9433`  
**格式**: JSON  
**鉴权**: 无（开发阶段 public）

所有接口遵循统一响应格式：

```typescript
interface ApiResponse<T> {
  success: boolean;
  data: T;
  error?: string;
  code?: string;
}
```

### 13.1 获取演变时间线

```
GET /api/v1/projects/{project_id}/timeline
```

**用途**: 获取项目正向/逆向演变时间线，以指令为聚合单元展示

**Query 参数**

| 参数 | 类型 | 默认 | 说明 |
|------|------|:----:|------|
| `direction` | string | `forward` | `forward`（正向，从项目创建到最新）/ `reverse`（倒序，最新在前） |
| `limit` | int | 50 | 返回条数上限 |
| `offset` | int | 0 | 分页偏移量 |

**响应体**

```json
{
  "success": true,
  "data": {
    "project_id": "proj-abc12345",
    "total_instructions": 12,
    "direction": "forward",
    "items": [
      {
        "id": 1,
        "sequence": 1,
        "summary": "添加用户登录功能",
        "prompt_count": 5,
        "file_change_count": 3,
        "phase_id": 1,
        "phase_name": "需求分析",
        "created_at": "2026-06-01 10:00:00",
        "state_diff": {
          "added_files": ["src/auth/auth.py", "src/pages/login.tsx"],
          "modified_files": ["src/config.py"],
          "deleted_files": [],
          "feature_changes": ["新增登录模块"]
        }
      }
    ]
  }
}
```

**TypeScript 类型**

```typescript
interface TimelineItem {
  id: number;
  sequence: number;
  summary: string;
  prompt_count: number;
  file_change_count: number;
  phase_id: number | null;
  phase_name: string;
  created_at: string;
  state_diff: StateDiffSummary;
}

interface StateDiffSummary {
  added_files: string[];
  modified_files: string[];
  deleted_files: string[];
  feature_changes: string[];
}

interface TimelineResponse {
  project_id: string;
  total_instructions: number;
  direction: "forward" | "reverse";
  items: TimelineItem[];
}
```

**错误情况**

| HTTP | 条件 |
|:----:|------|
| 404 | 项目不存在 |
| 400 | direction 参数不是 forward/reverse |

---

### 13.2 获取阶段列表

```
GET /api/v1/projects/{project_id}/phases
```

**用途**: 获取项目的阶段划分列表，含各阶段状态和进度

**Query 参数**: 无

**响应体**

```json
{
  "success": true,
  "data": [
    {
      "id": 1,
      "project_id": "proj-abc12345",
      "name": "需求分析",
      "sequence": 1,
      "status": "completed",
      "milestone_event_id": 42,
      "milestone_description": "需求评审通过",
      "instruction_count": 3,
      "total_instructions": 12,
      "started_at": "2026-06-01 10:00:00",
      "completed_at": "2026-06-01 14:00:00"
    },
    {
      "id": 2,
      "project_id": "proj-abc12345",
      "name": "核心功能开发",
      "sequence": 2,
      "status": "active",
      "milestone_event_id": null,
      "milestone_description": null,
      "instruction_count": 5,
      "total_instructions": 12,
      "started_at": "2026-06-01 14:00:00",
      "completed_at": null
    }
  ]
}
```

**TypeScript 类型**

```typescript
interface Phase {
  id: number;
  project_id: string;
  name: string;
  sequence: number;
  status: "pending" | "active" | "completed";
  milestone_event_id: number | null;
  milestone_description: string | null;
  instruction_count: number;
  total_instructions: number;
  started_at: string;
  completed_at: string | null;
}
```

**错误情况**

| HTTP | 条件 |
|:----:|------|
| 404 | 项目不存在 |

---

### 13.3 获取文件变更全景

```
GET /api/v1/projects/{project_id}/file-changes
```

**用途**: 从项目维度聚合所有文件变更，按路径分组展示变更次数

**Query 参数**

| 参数 | 类型 | 默认 | 说明 |
|------|------|:----:|------|
| `sort_by` | string | `count` | `count`（按变更次数降序）/ `path`（按路径字母序） |
| `limit` | int | 50 | 返回文件数上限 |

**响应体**

```json
{
  "success": true,
  "data": {
    "project_id": "proj-abc12345",
    "total_files_changed": 8,
    "total_changes": 47,
    "files": [
      {
        "file_path": "src/auth/auth.py",
        "change_count": 8,
        "change_types": {
          "added": 5,
          "modified": 2,
          "deleted": 1
        },
        "last_changed_at": "2026-06-02 15:30:00",
        "related_instructions": [1, 2, 3, 4]
      },
      {
        "file_path": "src/pages/login.tsx",
        "change_count": 4,
        "change_types": {
          "added": 3,
          "modified": 1,
          "deleted": 0
        },
        "last_changed_at": "2026-06-02 10:00:00",
        "related_instructions": [1, 3]
      }
    ]
  }
}
```

**TypeScript 类型**

```typescript
interface FileChangeSummary {
  file_path: string;
  change_count: number;
  change_types: {
    added: number;
    modified: number;
    deleted: number;
  };
  last_changed_at: string;
  related_instructions: number[];
}

interface FileChangesResponse {
  project_id: string;
  total_files_changed: number;
  total_changes: number;
  files: FileChangeSummary[];
}
```

**错误情况**

| HTTP | 条件 |
|:----:|------|
| 404 | 项目不存在 |

---

### 13.4 获取项目当前状态快照

```
GET /api/v1/projects/{project_id}/state
```

**用途**: 获取项目当前最新状态快照（不包含代码内容）

**Query 参数**: 无

**响应体**

```json
{
  "success": true,
  "data": {
    "project_id": "proj-abc12345",
    "version": 1,
    "total_files": 12,
    "total_instructions": 5,
    "total_file_changes": 28,
    "module_distribution": {
      "backend/": {"files": 5, "changes": 15},
      "frontend/": {"files": 4, "changes": 10},
      "tests/": {"files": 3, "changes": 3}
    },
    "feature_inventory": [
      {"name": "用户登录", "status": "completed", "files": ["auth.py", "login.tsx"]},
      {"name": "JWT验证", "status": "in_progress", "files": ["auth.py"]}
    ],
    "change_stats": {
      "added": 15,
      "modified": 10,
      "deleted": 3
    },
    "phase_status": {
      "completed_phases": 1,
      "active_phase": "核心功能开发",
      "total_phases": 3
    },
    "latest_instruction_at": "2026-06-02 15:30:00",
    "snapshot_at": "2026-06-02 15:30:00"
  }
}
```

**TypeScript 类型**

```typescript
interface ModuleDistribution {
  [modulePath: string]: {
    files: number;
    changes: number;
  };
}

interface FeatureItem {
  name: string;
  status: "planned" | "in_progress" | "completed";
  files: string[];
}

interface ChangeStats {
  added: number;
  modified: number;
  deleted: number;
}

interface PhaseStatus {
  completed_phases: number;
  active_phase: string | null;
  total_phases: number;
}

interface ProjectState {
  project_id: string;
  version: number;
  total_files: number;
  total_instructions: number;
  total_file_changes: number;
  module_distribution: ModuleDistribution;
  feature_inventory: FeatureItem[];
  change_stats: ChangeStats;
  phase_status: PhaseStatus;
  latest_instruction_at: string;
  snapshot_at: string;
}
```

**错误情况**

| HTTP | 条件 |
|:----:|------|
| 404 | 项目不存在 |

---

### 13.5 获取指令列表

```
GET /api/v1/projects/{project_id}/instructions
```

**用途**: 获取项目的指令列表，含每条指令的 before/after 状态快照

**Query 参数**

| 参数 | 类型 | 默认 | 说明 |
|------|------|:----:|------|
| `limit` | int | 50 | 返回条数上限 |
| `offset` | int | 0 | 分页偏移量 |

**响应体**

```json
{
  "success": true,
  "data": {
    "project_id": "proj-abc12345",
    "total": 12,
    "items": [
      {
        "id": 1,
        "sequence": 1,
        "summary": "添加用户登录功能",
        "full_input": "请帮我添加用户登录功能，包括前端页面和后端接口",
        "prompt_count": 5,
        "file_change_count": 3,
        "phase_id": 1,
        "phase_name": "需求分析",
        "before_state": {
          "total_files": 0,
          "total_instructions": 0,
          "total_file_changes": 0,
          "module_distribution": {},
          "feature_inventory": [],
          "change_stats": {"added": 0, "modified": 0, "deleted": 0},
          "phase_status": {"completed_phases": 0, "active_phase": null, "total_phases": 0}
        },
        "after_state": {
          "total_files": 3,
          "total_instructions": 1,
          "total_file_changes": 3,
          "module_distribution": {"src/auth/": {"files": 2, "changes": 2}, "src/pages/": {"files": 1, "changes": 1}},
          "feature_inventory": [{"name": "用户登录", "status": "completed", "files": ["auth.py", "login.tsx"]}],
          "change_stats": {"added": 3, "modified": 0, "deleted": 0},
          "phase_status": {"completed_phases": 0, "active_phase": "需求分析", "total_phases": 0}
        },
        "state_diff": {
          "added_files": ["src/auth/auth.py", "src/auth/__init__.py", "src/pages/login.tsx"],
          "modified_files": [],
          "deleted_files": [],
          "feature_changes": ["新增登录模块"]
        },
        "created_at": "2026-06-01 10:00:00"
      }
    ]
  }
}
```

**TypeScript 类型**

```typescript
interface Instruction {
  id: number;
  sequence: number;
  summary: string;
  full_input: string;
  prompt_count: number;
  file_change_count: number;
  phase_id: number | null;
  phase_name: string;
  before_state: ProjectStateSnapshot;
  after_state: ProjectStateSnapshot;
  state_diff: StateDiffSummary;
  created_at: string;
}

interface ProjectStateSnapshot {
  total_files: number;
  total_instructions: number;
  total_file_changes: number;
  module_distribution: ModuleDistribution;
  feature_inventory: FeatureItem[];
  change_stats: ChangeStats;
  phase_status: PhaseStatus;
}

interface InstructionsResponse {
  project_id: string;
  total: number;
  items: Instruction[];
}
```

**错误情况**

| HTTP | 条件 |
|:----:|------|
| 404 | 项目不存在 |

---

### 13.6 数据模型变更汇总

本 Sprint 新增/修改的数据模型与现有模型的对应关系：

```
lifeline_events（现有）
  ├── instruction_id（新增 FK → instructions.id）
  └── phase_id（新增 FK → phases.id）

instructions（新增）
  ├── project_id → projects.id（FK CASCADE）
  ├── session_id → sessions.id（FK CASCADE）
  ├── phase_id → phases.id（FK）
  ├── before_state（JSON TEXT）
  ├── after_state（JSON TEXT）
  └── state_diff（JSON TEXT）

phases（新增）
  ├── project_id → projects.id（FK CASCADE）
  └── milestone_event_id → lifeline_events.id（FK）

---

## 14. 能力中心（Capability Hub）接口（Sprint 18 新增）

**基础 URL**: `http://localhost:9433`
**格式**: JSON
**鉴权**: 无（开发阶段 public）

所有接口遵循统一响应格式：

```typescript
interface ApiResponse<T> {
  success: boolean;
  data: T;
  error?: string;
  code?: string;
}
```

### 14.1 能力注册表数据结构

```sql
-- 能力注册表（capabilities）
CREATE TABLE capabilities (
    id TEXT PRIMARY KEY,              -- cap-{uuid[:8]}
    name TEXT NOT NULL UNIQUE,        -- paddle-ocr, image-understanding
    display_name TEXT NOT NULL,       -- PaddleOCR 文字识别
    capability_type TEXT NOT NULL,    -- ocr, image_understanding, speech_recognition, llm
    version TEXT NOT NULL,            -- 2.7.0
    description TEXT DEFAULT '',
    
    -- 部署信息
    deploy_type TEXT NOT NULL,        -- docker | process | remote_api
    endpoint_url TEXT NOT NULL,       -- http://localhost:8701/ocr
    health_check_url TEXT DEFAULT '',
    health_check_interval INTEGER DEFAULT 30,
    
    -- 资源需求
    resource_requirements TEXT DEFAULT '{}',
    
    -- 状态
    status TEXT DEFAULT 'offline',    -- online | offline | degraded | error
    last_health_check_at TEXT,
    consecutive_failures INTEGER DEFAULT 0,
    
    -- 模型信息
    model_name TEXT DEFAULT '',
    model_version TEXT DEFAULT '',
    
    -- 元信息
    owner TEXT DEFAULT '',
    docs_url TEXT DEFAULT '',
    created_at TEXT,
    updated_at TEXT
);
```

### 14.2 获取能力列表

```
GET /api/v1/capabilities
```

**用途**: 获取所有已注册能力的列表，含状态信息

**Query 参数**

| 参数 | 类型 | 默认 | 说明 |
|------|------|:----:|------|
| `type` | string | 全部 | 按能力类型过滤（ocr / image_understanding / speech_recognition） |
| `status` | string | 全部 | 按状态过滤（online / offline / degraded / error） |

**响应体**

```json
{
  "success": true,
  "data": [
    {
      "id": "cap-abc12345",
      "name": "paddle-ocr",
      "display_name": "PaddleOCR 文字识别",
      "capability_type": "ocr",
      "version": "2.7.0",
      "description": "基于 PaddleOCR 的通用文字识别能力",
      "deploy_type": "docker",
      "endpoint_url": "http://localhost:8701/ocr",
      "status": "online",
      "last_health_check_at": "2026-06-05 10:00:00",
      "consecutive_failures": 0,
      "model_name": "ch_PP-OCRv4",
      "model_version": "v4",
      "owner": "ai-platform",
      "docs_url": "https://github.com/PaddlePaddle/PaddleOCR",
      "created_at": "2026-06-05 09:00:00",
      "updated_at": "2026-06-05 10:00:00"
    }
  ]
}
```

**TypeScript 类型**

```typescript
interface CapabilityDef {
  id: string;
  name: string;
  display_name: string;
  capability_type: string;
  version: string;
  description?: string;
  deploy_type: "docker" | "process" | "remote_api";
  endpoint_url: string;
  health_check_url: string;
  health_check_interval: number;
  resource_requirements?: Record<string, any>;
  status: "online" | "offline" | "degraded" | "error";
  last_health_check_at?: string;
  consecutive_failures: number;
  model_name: string;
  model_version: string;
  owner: string;
  docs_url: string;
  created_at: string;
  updated_at: string;
}
```

### 14.3 获取能力详情

```
GET /api/v1/capabilities/{name}
```

**用途**: 获取单个能力的详细信息

**Path 参数**

| 参数 | 类型 | 说明 |
|------|------|------|
| `name` | string | 能力名称（如 `paddle-ocr`） |

**响应体**: 同 `CapabilityDef`

**错误情况**

| HTTP | 条件 |
|:----:|------|
| 404 | 能力不存在 |

### 14.4 调用能力（统一入口）

```
POST /api/v1/capabilities/{name}/invoke
```

**用途**: 调用指定能力，能力中心负责协议转换和后端路由

**Path 参数**

| 参数 | 类型 | 说明 |
|------|------|------|
| `name` | string | 能力名称（如 `paddle-ocr`） |

**请求体**

```json
{
  "input": {
    "image_base64": "/9j/4AAQ...",
    "language": "ch"
  },
  "params": {
    "det_db_thresh": 0.3,
    "use_angle_cls": true
  },
  "timeout_ms": 30000,
  "caller": "my-app",
  "async": false
}
```

**请求字段说明**

| 字段 | 类型 | 必填 | 默认 | 说明 |
|------|------|:----:|:----:|------|
| `input` | object | 是 | - | 输入数据，格式由具体能力定义 |
| `params` | object | 否 | `{}` | 调用参数，覆盖能力默认配置 |
| `timeout_ms` | int | 否 | `30000` | 超时时间（毫秒） |
| `caller` | string | 否 | `""` | 调用方标识 |
| `async` | bool | 否 | `false` | 是否异步调用（立即返回 task_id） |

**响应体**

```json
{
  "success": true,
  "data": {
    "result": {
      "text": "你好世界",
      "confidence": 0.98,
      "boxes": [
        {"x": 10, "y": 20, "w": 100, "h": 30, "text": "你好", "confidence": 0.99},
        {"x": 120, "y": 20, "w": 80, "h": 30, "text": "世界", "confidence": 0.97}
      ]
    },
    "meta": {
      "capability_id": "cap-abc12345",
      "capability_name": "paddle-ocr",
      "capability_type": "ocr",
      "duration_ms": 1250,
      "input_size": 245760,
      "output_size": 256,
      "cost": 0.0,
      "call_id": 42
    }
  }
}
```

**响应字段说明**

| 字段 | 类型 | 说明 |
|------|------|------|
| `data.result` | object | 能力返回数据，格式由具体能力定义 |
| `data.meta.capability_id` | string | 能力 ID |
| `data.meta.capability_name` | string | 能力名称 |
| `data.meta.capability_type` | string | 能力类型 |
| `data.meta.duration_ms` | int | 调用耗时（毫秒） |
| `data.meta.input_size` | int | 输入数据大小（字节） |
| `data.meta.output_size` | int | 输出数据大小（字节） |
| `data.meta.cost` | float | 调用成本（人民币） |
| `data.meta.call_id` | int | 调用记录 ID，可用于追溯 |

**异步调用响应（async=true）**

```json
{
  "success": true,
  "data": {
    "task_id": "task-abc12345",
    "status": "queued",
    "estimated_wait_ms": 5000
  }
}
```

**错误情况**

| HTTP | 条件 |
|:----:|------|
| 404 | 能力不存在 |
| 503 | 能力状态不是 `online` |
| 408 | 能力调用超时 |
| 502 | 能力后端返回错误响应 |

**错误响应体**

```json
{
  "success": false,
  "error": {
    "code": "capability_offline",
    "message": "能力 paddle-ocr 当前状态为 offline，无法调用"
  }
}
```

| error.code | 说明 |
|-----------|------|
| `capability_not_found` | 能力不存在 |
| `capability_offline` | 能力不在线 |
| `capability_error` | 能力后端返回错误 |
| `capability_timeout` | 能力调用超时 |
| `invalid_input` | 输入数据格式错误 |

### 14.5 获取能力健康状态

```
GET /api/v1/capabilities/{name}/health
```

**用途**: 获取指定能力的详细健康状态和历史

**Path 参数**

| 参数 | 类型 | 说明 |
|------|------|------|
| `name` | string | 能力名称 |

**Query 参数**

| 参数 | 类型 | 默认 | 说明 |
|------|------|:----:|------|
| `history` | int | 0 | 返回最近 N 条健康检查记录（0=不返回） |

**响应体**

```json
{
  "success": true,
  "data": {
    "capability_id": "cap-abc12345",
    "capability_name": "paddle-ocr",
    "current_status": "online",
    "last_check_at": "2026-06-05 10:00:00",
    "consecutive_failures": 0,
    "uptime_percentage_24h": 99.8,
    "history": [
      {
        "id": 1,
        "status": "online",
        "response_time_ms": 150,
        "error_message": "",
        "checked_at": "2026-06-05 10:00:00"
      },
      {
        "id": 2,
        "status": "online",
        "response_time_ms": 180,
        "error_message": "",
        "checked_at": "2026-06-05 09:59:30"
      }
    ]
  }
}
```

### 14.6 获取调用记录

```
GET /api/v1/capabilities/calls
```

**用途**: 查询能力调用历史记录

**Query 参数**

| 参数 | 类型 | 默认 | 说明 |
|------|------|:----:|------|
| `capability` | string | 全部 | 按能力名称过滤 |
| `type` | string | 全部 | 按能力类型过滤 |
| `status` | string | 全部 | 按状态码过滤（200 / 500 等） |
| `caller` | string | 全部 | 按调用方标识过滤 |
| `limit` | int | 50 | 返回条数上限 |
| `offset` | int | 0 | 分页偏移量 |

**响应体**

```json
{
  "success": true,
  "data": {
    "total": 128,
    "items": [
      {
        "id": 42,
        "capability_id": "cap-abc12345",
        "capability_name": "paddle-ocr",
        "capability_type": "ocr",
        "status_code": 200,
        "error_message": "",
        "duration_ms": 1250,
        "input_size": 245760,
        "output_size": 256,
        "cost": 0.0,
        "caller": "my-app",
        "source": "api",
        "created_at": "2026-06-05 10:00:00"
      }
    ]
  }
}
```

### 14.7 获取能力统计

```
GET /api/v1/capabilities/stats
```

**用途**: 获取能力中心的全局统计数据

**Query 参数**

| 参数 | 类型 | 默认 | 说明 |
|------|------|:----:|------|
| `days` | int | 7 | 统计最近 N 天 |

**响应体**

```json
{
  "success": true,
  "data": {
    "total_capabilities": 3,
    "by_status": {
      "online": 2,
      "offline": 1,
      "degraded": 0,
      "error": 0
    },
    "by_type": {
      "ocr": 1,
      "image_understanding": 1,
      "speech_recognition": 1
    },
    "total_calls": 128,
    "total_cost": 0.0,
    "avg_duration_ms": 850,
    "error_rate": 0.02,
    "top_capabilities": [
      {"name": "paddle-ocr", "calls": 85, "avg_duration_ms": 1200},
      {"name": "image-understanding", "calls": 32, "avg_duration_ms": 2500}
    ]
  }
}
```

---

## 15. MCP 工具接口契约（Sprint 19 新增）

**基础 URL**: `http://localhost:9433/mcp`
**协议**: MCP (Model Context Protocol) over SSE
**传输**: Server-Sent Events (SSE)
**鉴权**: 无（开发阶段 public）

### 15.1 MCP 协议端点

MCP 协议遵循标准 MCP over SSE 规范。Trae IDE 通过以下两个端点与 MCP Server 通信：

#### 15.1.1 SSE 连接端点

```
GET /mcp/sse
```

**用途**: 建立 MCP SSE 连接。Trae IDE 通过此端点获取 `session_id`，后续消息通过 `POST /mcp/messages` 发送。

**响应**: SSE 流

```
event: endpoint
data: /mcp/messages?session_id={session_id}

event: message
data: {"jsonrpc": "2.0", "id": 1, "result": {"tools": [...]}}
```

**说明**:
- 连接建立后，第一个事件为 `endpoint`，告知客户端消息发送端点
- 后续事件为 `message`，承载 MCP 协议消息（JSON-RPC 2.0 格式）
- 连接保持长连接，服务端可主动推送消息

#### 15.1.2 消息收发端点

```
POST /mcp/messages?session_id={session_id}
```

**用途**: 客户端向 MCP Server 发送 JSON-RPC 请求

**请求体**: JSON-RPC 2.0

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/list",
  "params": {}
}
```

**响应**: 通过 SSE 连接推送

### 15.2 工具列表

#### 15.2.1 工具发现

```
Method: tools/list
Params: {}
```

**响应体**

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "tools": [
      {
        "name": "scribe_search",
        "description": "搜索历史案例（FTS5 全文检索）",
        "inputSchema": {
          "type": "object",
          "properties": {
            "q": {"type": "string", "description": "搜索关键词"},
            "tags": {"type": "array", "items": {"type": "string"}, "description": "过滤标签"},
            "limit": {"type": "integer", "description": "返回条数上限", "default": 5}
          },
          "required": ["q"]
        }
      },
      {
        "name": "sop_status",
        "description": "查询 SOP 流程状态和进度",
        "inputSchema": {
          "type": "object",
          "properties": {
            "sop_id": {"type": "string", "description": "SOP 实例 ID（可选，不传则列出所有运行实例）"}
          }
        }
      },
      {
        "name": "cost_stats",
        "description": "查询 Token 消耗和成本统计",
        "inputSchema": {
          "type": "object",
          "properties": {
            "days": {"type": "integer", "description": "统计最近 N 天", "default": 7}
          }
        }
      },
      {
        "name": "cache_stats",
        "description": "查询缓存命中率和条目统计",
        "inputSchema": {
          "type": "object",
          "properties": {}
        }
      },
      {
        "name": "capability_invoke",
        "description": "调用能力中心已注册的能力",
        "inputSchema": {
          "type": "object",
          "properties": {
            "name": {"type": "string", "description": "能力名称（如 paddle-ocr）"},
            "input": {"type": "object", "description": "输入数据，格式由具体能力定义"},
            "params": {"type": "object", "description": "调用参数（可选）"},
            "timeout_ms": {"type": "integer", "description": "超时时间（毫秒）", "default": 30000}
          },
          "required": ["name", "input"]
        }
      },
      {
        "name": "project_state",
        "description": "获取项目当前状态快照",
        "inputSchema": {
          "type": "object",
          "properties": {
            "project_id": {"type": "string", "description": "项目 ID"}
          },
          "required": ["project_id"]
        }
      },
      {
        "name": "pattern_hints",
        "description": "获取路由模式提示（历史模式挖掘）",
        "inputSchema": {
          "type": "object",
          "properties": {
            "min_samples": {"type": "integer", "description": "最小样本数", "default": 5}
          }
        }
      }
    ]
  }
}
```

### 15.3 工具调用契约

#### 15.3.1 通用调用格式

```
Method: tools/call
Params: {
  "name": "<工具名>",
  "arguments": { <工具参数> }
}
```

**成功响应**

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{ \"success\": true, \"data\": { ... } }"
      }
    ]
  }
}
```

**错误响应**

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "error": {
    "code": -32000,
    "message": "工具调用失败",
    "data": {
      "code": "MCP_TOOL_NOT_FOUND",
      "message": "工具 'xxx' 不存在"
    }
  }
}
```

**MCP 错误码**

| code | 含义 | 说明 |
|:----:|------|------|
| -32601 | 方法不存在 | tools/list 或 tools/call 以外的 method |
| -32602 | 参数无效 | 参数格式错误或缺少必填字段 |
| -32000 | 工具执行错误 | 工具内部处理异常 |
| -32001 | 工具不存在 | 请求的工具名未注册 |

#### 15.3.2 scribe_search

**用途**: 搜索历史案例（FTS5 全文检索），帮助 AI 快速定位相似案例

**TypeScript 类型**

```typescript
interface ScribeSearchRequest {
  /** 搜索关键词（FTS5 全文检索） */
  q: string;
  /** 过滤标签（如 ["ollama", "code-generation"]） */
  tags?: string[];
  /** 返回条数上限，默认 5 */
  limit?: number;
}

interface ScribeSearchResult {
  id: number;
  intent: string;
  user_input: string;
  response_content: string;
  provider: string;
  model: string;
  input_tokens: number;
  output_tokens: number;
  cost: number;
  latency_ms: number;
  quality_score: number;
  tags: string[];
  source: string;
  created_at: string;
}

interface ScribeSearchResponse {
  success: boolean;
  data: ScribeSearchResult[];
  error?: { code: string; message: string };
}
```

**调用示例**

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/call",
  "params": {
    "name": "scribe_search",
    "arguments": {
      "q": "Python 排序算法",
      "tags": ["code-generation"],
      "limit": 3
    }
  }
}
```

**响应示例**

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"success\":true,\"data\":[{\"id\":42,\"intent\":\"code-generation\",\"user_input\":\"用 Python 写一个快速排序\",\"response_content\":\"def quicksort(arr):...\",\"provider\":\"ollama\",\"model\":\"qwen2.5:7b\",\"input_tokens\":15,\"output_tokens\":89,\"cost\":0.0,\"latency_ms\":8750,\"quality_score\":92.0,\"tags\":[\"ollama\",\"code-generation\"],\"source\":\"autoRunning\",\"created_at\":\"2026-06-05 10:00:00\"}]}"
      }
    ]
  }
}
```

#### 15.3.3 sop_status

**用途**: 查询 SOP 流程状态和进度，帮助 AI 了解当前开发流程的推进情况

**TypeScript 类型**

```typescript
interface SopStatusRequest {
  /** SOP 实例 ID（可选，不传则列出所有运行实例） */
  sop_id?: string;
}

interface SopStepState {
  id: string;
  name: string;
  status: "pending" | "in_progress" | "completed" | "blocked";
  assigned_agent: string;
  blocked_reason?: string;
  started_at?: string;
  completed_at?: string;
}

interface SopInstance {
  sop_id: string;
  template_name: string;
  display_name: string;
  progress: number;           // 0.0 ~ 1.0
  current_step: string;
  total_steps: number;
  status: "active" | "completed" | "blocked";
  steps: SopStepState[];
  created_at: string;
}

interface SopStatusResponse {
  success: boolean;
  data: SopInstance[];
  error?: { code: string; message: string };
}
```

**调用示例**

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "sop_status",
    "arguments": {}
  }
}
```

#### 15.3.4 cost_stats

**用途**: 查询 Token 消耗和成本统计，帮助 AI 分析成本趋势

**TypeScript 类型**

```typescript
interface CostStatsRequest {
  /** 统计最近 N 天，默认 7 */
  days?: number;
}

interface CostByProvider {
  [provider: string]: number;
}

interface CostByDate {
  date: string;
  total_cost: number;
  total_calls: number;
}

interface CostStatsResponse {
  success: boolean;
  data: {
    by_provider: CostByProvider;
    by_date: CostByDate[];
    total_cost: number;
    total_calls: number;
    avg_cost_per_call: number;
  };
  error?: { code: string; message: string };
}
```

#### 15.3.5 cache_stats

**用途**: 查询缓存命中率和条目统计，帮助 AI 判断缓存效率

**TypeScript 类型**

```typescript
interface CacheStatsRequest {}

interface CacheStatsResponse {
  success: boolean;
  data: {
    entries: number;
    expired: number;
    access_count: number;
    hits: number;
    misses: number;
    hit_rate: number;         // 0.0 ~ 1.0
    memory_usage_bytes: number;
  };
  error?: { code: string; message: string };
}
```

#### 15.3.6 capability_invoke

**用途**: 调用能力中心已注册的能力（如 PaddleOCR 文字识别）

**TypeScript 类型**

```typescript
interface CapabilityInvokeToolRequest {
  /** 能力名称（如 paddle-ocr） */
  name: string;
  /** 输入数据，格式由具体能力定义 */
  input: Record<string, any>;
  /** 调用参数（可选），覆盖能力默认配置 */
  params?: Record<string, any>;
  /** 超时时间（毫秒），默认 30000 */
  timeout_ms?: number;
}

interface CapabilityInvokeToolMeta {
  capability_id: string;
  capability_name: string;
  capability_type: string;
  duration_ms: number;
  input_size: number;
  output_size: number;
  cost: number;
  call_id: number;
}

interface CapabilityInvokeToolResponse {
  success: boolean;
  data: {
    result: Record<string, any>;
    meta: CapabilityInvokeToolMeta;
  };
  error?: { code: string; message: string };
}
```

**调用示例**

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "capability_invoke",
    "arguments": {
      "name": "paddle-ocr",
      "input": {
        "image_base64": "/9j/4AAQ...",
        "language": "ch"
      },
      "params": {
        "det_db_thresh": 0.3
      },
      "timeout_ms": 30000
    }
  }
}
```

#### 15.3.7 project_state

**用途**: 获取项目当前状态快照，帮助 AI 了解项目全貌

**TypeScript 类型**

```typescript
interface ProjectStateRequest {
  /** 项目 ID */
  project_id: string;
}

interface ProjectModuleDistribution {
  [modulePath: string]: {
    files: number;
    changes: number;
  };
}

interface ProjectFeatureItem {
  name: string;
  status: "planned" | "in_progress" | "completed";
  files: string[];
}

interface ProjectChangeStats {
  added: number;
  modified: number;
  deleted: number;
}

interface ProjectPhaseStatus {
  completed_phases: number;
  active_phase: string | null;
  total_phases: number;
}

interface ProjectStateResponse {
  success: boolean;
  data: {
    project_id: string;
    version: number;
    total_files: number;
    total_instructions: number;
    total_file_changes: number;
    module_distribution: ProjectModuleDistribution;
    feature_inventory: ProjectFeatureItem[];
    change_stats: ProjectChangeStats;
    phase_status: ProjectPhaseStatus;
    latest_instruction_at: string;
    snapshot_at: string;
  };
  error?: { code: string; message: string };
}
```

**调用示例**

```json
{
  "jsonrpc": "2.0",
  "id": 4,
  "method": "tools/call",
  "params": {
    "name": "project_state",
    "arguments": {
      "project_id": "proj-abc12345"
    }
  }
}
```

#### 15.3.8 pattern_hints

**用途**: 获取路由模式提示（历史模式挖掘），帮助 AI 了解当前路由模式分布

**TypeScript 类型**

```typescript
interface PatternHintsRequest {
  /** 最小样本数，默认 5 */
  min_samples?: number;
}

interface PatternHint {
  intent: string;
  recommended_model: string;
  confidence: number;
  sample_count: number;
}

interface PatternHintsResponse {
  success: boolean;
  data: PatternHint[];
  error?: { code: string; message: string };
}
```

### 15.4 MCP 工具错误码

| error.code | HTTP 对应 | 说明 |
|-----------|:---------:|------|
| `MCP_TOOL_NOT_FOUND` | 404 | 请求的工具不存在 |
| `MCP_INVALID_PARAMS` | 400 | 工具参数验证失败 |
| `MCP_TOOL_ERROR` | 500 | 工具内部执行错误 |
| `MCP_TIMEOUT` | 408 | 工具调用超时 |
| `MCP_UNAVAILABLE` | 503 | 工具依赖的模块未初始化 |

### 15.5 Trae IDE 配置

在 Trae IDE 中配置 MCP Server：

```json
{
  "mcpServers": {
    "llm-router": {
      "url": "http://localhost:9433/mcp",
      "transport": "sse"
    }
  }
}
```

**说明**：
- `url`: MCP Server 的 SSE 连接端点
- `transport`: 固定为 `"sse"`
- Trae IDE 自动通过 `tools/list` 发现工具列表
- 无需重启 IDE，工具列表变更后自动更新