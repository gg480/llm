# Trae 集成故障排查记录

## 背景

LLM-Router 作为 Trae IDE 的自定义 API Provider，替代 DeepSeek 官方 API，
实现请求自动路由（本地模型免费、云端模型按需）。

## 配置方式

在 Trae 设置中填入：
- API Endpoint: `http://localhost:9433/v1`
- API Key: 任意值
- 选择模型: gpt-4o-mini（或其他别名）

## 故障记录

### 问题 1：Pydantic 模型不识别 tools 字段

**时间**：2026-05-27
**现象**：Trae 返回"模型请求失败"
**日志**：`POST /v1/chat/completions → 422`
**根因**：Trae 在请求体中携带了 `tools` 字段（函数调用），但 `OpenAIChatRequest` 
        的 Pydantic 模型没有声明该字段，导致验证失败。
**修复**：
1. 在 `OpenAIChatRequest` 中添加 `tools: list[dict] | None = None` 和 
   `tool_choice: str | dict | None = None`
2. 添加 `class Config: extra = "ignore"` 忽略任何未知字段

### 问题 2：Pydantic 模型不识别 content 数组格式

**时间**：2026-05-27
**现象**：Trae 返回"模型请求失败"
**日志**：`POST /v1/chat/completions → 422`，BODY 显示 content 是数组
**根因**：Trae 发送的 `messages[].content` 是数组格式：
         `[{"type": "text", "text": "..."}]`
         但模型声明为 `content: str`，导致验证失败。
**修复**：
1. 将 content 类型改为 `Union[str, list, None]`
2. 增加 `_extract_text()` 函数，从数组中提取纯文本

### 问题 3：stream=true 导致客户端超时

**时间**：2026-05-27
**现象**：HTTP 200，但 Trae 仍然报"empty content"
**日志**：`POST /v1/chat/completions → 200 (12533ms)`
**根因**：Trae 发送 `stream: true` 期望 SSE 流式响应，但我们的实现是先等完整
        响应再返回一个 SSE 块。12 秒后才返回第一个数据，Trae 的客户端超时。
**修复**：忽略 `stream` 参数，始终返回非流式完整 JSON 响应。
         这样 Trae 在几个毫秒内就能收到完整响应。

### 问题 4：fallback 路由走了 DeepSeek API 太慢

**时间**：2026-05-27
**现象**：HTTP 200 但耗时 12-16 秒，Trae 超时
**日志**：`POST /v1/chat/completions → 200 (16551ms)`，路由为 fallback
**根因**：Trae 的请求体很大（644KB），`PromptClassifier` 的词数远超 30，
         无关键词匹配，返回 `fallback`。fallback 的 primary 是 `deepseek-chat`
         （远程 API），导致 12-16 秒延迟。
**修复**：修改 `rules.yaml`，所有任务优先走本地模型：
         - fallback: primary → `local-qwen`
         - quick-response: primary → `tinyllama`
         云端 API 仅作为 fallback 或 deep-thinking 使用。

### 问题 5：is_available() 每次请求都检查 3 秒

**时间**：2026-05-27
**现象**：Ollama 请求总是多 3 秒
**根因**：`OllamaProvider.is_available()` 每次调用都发 HTTP 请求到
         `/api/tags`，超时 3 秒。
**修复**：加缓存，30 秒内只检查一次。

### 问题 6：DeepSeek 模型名变更

**时间**：2026-05-27
**现象**：旧名 `deepseek-chat` 将于 2026-07-24 停用
**替代**：
         - `deepseek-v4-flash`（快速版，替代 `deepseek-chat`）
         - `deepseek-v4-pro`（推理版，替代 `deepseek-reasoner`）

## 排查方法论

1. 查看服务端日志：`python -m backend.cli chat models` 查看模型列表
2. 查看失败日志：`GET /api/v1/failures/report`
3. 查看所有请求：`~/.llm-router/logs/all-{date}.jsonl`
4. 手动模拟 Trae 请求：用 httpx 发送含 tools/content数组/stream 的请求

## 关键配置位置

| 文件 | 作用 |
|------|------|
| `backend/api/server.py` | API 端点，Pydantic 模型定义 |
| `backend/providers/ollama_provider.py` | Ollama 调用和 is_available 缓存 |
| `backend/router/prompt_classifier.py` | 消息内容→任务类型推断 |
| `backend/config.yaml` | Provider 和模型映射 |
| `backend/rules.yaml` | 路由规则（优先级、超时） |
| `~/.llm-router/logs/` | 请求日志文件 |
