---
name: "trae-local-model-setup"
description: "Trae IDE 本地大模型接入完整指南。当需要在 Trae 中配置 Ollama 等本地模型、实现本地+云端混合路由节省 Token 成本、或排查 Trae 模型接入故障时调用。"
---

# Trae 本地大模型接入指南

## 适用场景

- 需要在 Trae IDE 中使用 Ollama 等本地部署的大模型
- 需要实现本地模型（免费）+ 云端 API（按需）的混合路由策略
- 排查 Trae 自定义模型接入失败问题
- 设计节省 Token 成本的方案

## 反模式警示 ⚠️

### ❌ 不要做的事（LLM-Router 项目的教训）

1. **不要为 Trae 创建中间件代理层** — Trae 原生支持 OpenAI 兼容的模型端点，不需要额外的网关
2. **不要用关键词分类 Trae 请求** — Trae 的请求体可达 644KB（含 system prompt + 项目上下文），关键词淹没在噪音中，路由决策不可靠
3. **不要覆盖用户的模型选择** — 用户在 Trae 中选模型是有意为之，中间件不应悄无声息改写
4. **不要丢弃 tool_calls** — Trae 是 Agentic IDE，tool_calls 是实现 Agent 功能的核心，必须完整透传
5. **不要用启发式规则分类请求** — 请求复杂度不能用关键词数量判断，应基于 token 数、tools 数量等可量化特征

## 一、Trae 模型接入机制

### 1.1 Trae 支持的模型接入方式

Trae 内置两种自定义模型接入方式：

**方式 A：预设模型服务商（推荐）**
- Trae 内置 **29 个预设服务商**，包括 Ollama Cloud、OpenRouter、DeepSeek 等
- 只需选择服务商 + 模型 ID + 填写 API Key
- Trae 自动处理 API 格式兼容

**方式 B：自定义配置**
- API 格式：OpenAI Chat Completions 或 Anthropic Messages
- 手动填写：API URL + Model ID + API Key + 上下文窗口等参数
- 适用于 Trae 未预设的服务商

### 1.2 Trae 发送的请求格式

Trae 发送到自定义模型的请求包含以下结构：

```json
{
  "model": "qwen2.5:7b",
  "messages": [
    {
      "role": "system",
      "content": "You are an AI coding assistant..."  // Trae 注入的 system prompt（可能很大）
    },
    {
      "role": "user", 
      "content": [  // 可能是数组格式
        {"type": "text", "text": "用户的原始问题"}
      ]
    }
  ],
  "stream": true,  // Trae 默认期望流式响应
  "tools": [...],  // 函数调用定义（Agent 功能）
  "tool_choice": "auto",
  "temperature": 0.7
}
```

**关键要点**：
- `content` 可能是字符串或数组（`[{"type":"text","text":"..."}]`）
- `stream` 默认为 `true`，必须返回正确的 SSE 格式
- `tools` 字段定义了 Trae 可用的函数（代码搜索、文件操作等）
- system message 包含 `<system-reminder>` 等 Trae 注入标签
- 请求体可能非常大（包含项目文件上下文）

## 二、直连 Ollama（推荐方案，零中间件）

### 2.1 安装 Ollama

```powershell
# Windows: 从 https://ollama.com/download 下载安装
# 或通过 WSL2:
curl -fsSL https://ollama.com/install.sh | sh
```

### 2.2 拉取模型

```bash
# 小模型 — 快速响应（分类、简单问答、格式转换）
ollama pull qwen2.5:3b        # ~2GB, 速度极快

# 中模型 — 日常编码（代码生成、审查、总结）
ollama pull qwen2.5:7b        # ~4.5GB
ollama pull qwen2.5:14b       # ~9GB, 更好的代码理解

# 推理模型 — 复杂逻辑（架构设计、多步推理、算法题）
ollama pull deepseek-r1:8b    # ~5GB, 带思维链
ollama pull deepseek-r1:14b   # ~9GB

# 专业代码模型
ollama pull codellama:13b     # ~7.5GB
```

### 2.3 在 Trae 中配置

1. 打开 Trae → **设置**（右上角齿轮图标）
2. 左侧导航 → **模型**
3. 点击 **添加模型**
4. 选择 **自定义配置**
5. 填写配置：

| 字段 | 值 |
|------|-----|
| API 格式 | OpenAI Chat Completions |
| 完整 URL | `http://localhost:11434/v1/chat/completions` |
| 模型 ID | `qwen2.5:7b`（或你拉取的模型名） |
| API Key | `ollama`（本地模型不需要真实 Key，占位即可） |

6. 点击 **添加模型**，Trae 会自动测试连接
7. 在聊天框底部切换到你刚添加的模型即可使用

### 2.4 验证连接

```powershell
# 在终端验证 Ollama 服务是否正常
curl http://localhost:11434/api/tags

# 验证 chat completions 端点
curl http://localhost:11434/v1/chat/completions `
  -H "Content-Type: application/json" `
  -d '{"model":"qwen2.5:7b","messages":[{"role":"user","content":"hello"}]}'
```

## 三、混合路由策略（省钱方案）

### 3.1 策略一：手动切换（最简单）

在 Trae 中添加多个模型配置，根据任务复杂度手动切换：

| 场景 | 推荐模型 | 原因 |
|------|---------|------|
| 简单问答、格式转换 | `qwen2.5:3b` | 极快（80+ tokens/s），不占 VRAM |
| 日常编码 | `qwen2.5:14b` | 代码质量好，免费 |
| 复杂推理、架构 | `deepseek-v4-pro`（云端） | 付费但能力强 |
| 文档/长文本 | `deepseek-r1:14b`（本地） | 128K 上下文，免费 |

### 3.2 策略二：LiteLLM 自动路由（需要路由时）

[LiteLLM](https://github.com/BerriAI/litellm) 是业界标准的 LLM 代理（40K+ Stars），内置复杂度路由器：

```yaml
# litellm_config.yaml
model_list:
  - model_name: quick
    litellm_params:
      model: ollama_chat/qwen2.5:3b
      api_base: http://localhost:11434
      rpm: 100
  - model_name: standard
    litellm_params:
      model: ollama_chat/qwen2.5:14b
      api_base: http://localhost:11434
  - model_name: premium
    litellm_params:
      model: deepseek/deepseek-chat
      api_key: ${DEEPSEEK_API_KEY}

router_settings:
  routing_strategy: "usage-based"
  allowed_fails: 3
  num_retries: 2
```

启动：`litellm --config litellm_config.yaml --port 4000`

Trae 配置指向 `http://localhost:4000/v1/chat/completions`

### 3.3 策略三：Prompt 缓存（无需改代码）

DeepSeek 和 OpenAI 都支持自动 Prompt 缓存。只需在 system prompt 最前面放固定内容：

```python
# 将固定指令放在最前面（作为 cache breakpoint）
system_prompt = (
    "You are an AI coding assistant.\n"  # ← 这一行会被缓存
    "Project: {project_name}\n"           # ← 之后的内容随请求变化
    "Language: {language}\n"
    ...
)
```

**效果**：DeepSeek cache hit 时输入价格打 **1 折**（$0.03/M vs $0.30/M tokens）

## 四、常见故障排查

### 4.1 Trae 显示"模型请求失败"

| 可能原因 | 排查步骤 |
|---------|---------|
| Ollama 未启动 | `ollama list` 检查 |
| URL 错误 | 确认使用完整 URL：`http://localhost:11434/v1/chat/completions` |
| 端口冲突 | `netstat -ano | findstr 11434` |
| 模型未下载 | `ollama pull <model>` |

### 4.2 返回内容为空或截断

- 检查 `content` 格式：Ollama 返回格式与 OpenAI 有细微差异
- 确认 `stream` 处理正确：逐 token 返回，不要缓存后批量返回

### 4.3 Windows 特殊注意事项

- Ollama Windows 版本默认使用 `http://127.0.0.1:11434`
- 如果 Trae 无法连接，尝试 `http://127.0.0.1:11434/v1/chat/completions`
- Windows 防火墙可能阻止本地端口，需要允许 11434 端口
- 如果通过 WSL2 运行 Ollama，IP 地址会是 WSL2 的虚拟 IP（非 localhost）

### 4.4 延迟过高

- 小模型（3B）通常在 0.5-1 秒内首 token
- 大模型（14B+）CPU 推理可能需要 3-5 秒
- 如需更低延迟，确保 Ollama 使用 GPU（`ollama run` 时检查日志）
- Trae 对延迟较敏感，超时约 10-15 秒

## 五、决策树

```
需要省钱？
├─ 是 → 是否有 GPU？
│   ├─ 有 → Ollama 本地模型 + 手动切换
│   └─ 无 → CPU 推理 3B/7B 可行，>=14B 延迟偏高
│           或考虑云端小模型（DeepSeek Flash $0.30/M tokens）
│
├─ 需要自动路由？
│   ├─ 是 → 使用 LiteLLM proxy（不要自建）
│   └─ 否 → Trae 直连 + 手动切换
│
└─ 已有本地模型 API？
   └─ 直接填入 Trae 自定义模型配置，无需中间层
```

## 参考来源

- Trae 官方模型文档：https://docs.trae.ai/ide/models
- Ollama 官方：https://ollama.com
- LiteLLM 路由器：https://docs.litellm.ai/docs/routing
- 行业实践：insiderllm.com — Model Routing for Local AI
