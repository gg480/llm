# Headroom 集成方案

## 背景

调研结论见 [research-headroom.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/.trae/memory/research-headroom.md)。

LLM-Router 当前架构：

```
Trae → LiteLLM Proxy (:9433) → FastAPI 后端 (:9433)
                                  ├─ IntentEnhancer（意图增强）
                                  ├─ RouterProvider（四层路由）
                                  ├─ Provider（模型调用）
                                  └─ Scribe（旁路记录）
```

目标：将 Headroom 的压缩能力注入请求链路，**不改变 autorunning 的请求流转、路由决策、书记员记录**。

---

## 方案对比

### 方案 A：Proxy 层注入（推荐）

在 FastAPI 后端 `_build_completions_context` 与 `RouterProvider` 之间插入压缩层。

```
当前：Trae → LiteLLM → FastAPI 接收 → 路由 → 模型调用 → 返回
                   ↓
方案：Trae → LiteLLM → FastAPI 接收 → Headroom 压缩 → 路由 → 模型调用 → 返回
```

**改动点**（仅 1 处）：

在 [server.py](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/backend/api/server.py) 的 `openai_chat_completions` 中，路由之前插入：

```python
# 在 routing_context = await _build_completions_context(req.messages) 之后
# 在 router 调用之前
if headroom_enabled:
    compressed_messages = await headroom_compress(req.messages)
    req.messages = compressed_messages  # 替换为压缩后的消息
```

**优点**：
- 改动最小（1 处插入，约 5 行）
- 路由决策基于压缩后的内容，节省路由层自身的 token 消耗
- 书记员记录的是原始请求（在压缩前旁路），不影响案例质量
- 可开关控制，不影响现有行为

**缺点**：
- 请求延迟增加（首次 ~1-3s，后续 ~200ms）
- 需要管理 Headroom 的模型权重下载

**关键约束**：
- `_build_completions_context` 必须在压缩**之前**执行（它需要原始消息做意图识别）
- 书记员记录必须在压缩**之前**旁路（记录原始消息）
- 只压缩 `user` 和 `tool` 角色的消息，不压缩 `system` 消息（系统提示词通常已经是精心设计的）

---

### 方案 B：Provider 层注入

在每个 Provider 的 `chat()` 方法内部，发送前压缩。

```python
class LiteLLMProvider(BaseProvider):
    async def chat(self, messages, ...):
        if headroom_enabled:
            messages = await headroom_compress(messages)
        return await super().chat(messages, ...)
```

**优点**：
- 压缩粒度更细（可按 provider 分别控制开关）
- 本地模型（Ollama）可以跳过压缩

**缺点**：
- 需要修改 3 个 Provider（LiteLLM / Ollama / DirectDeepSeek）
- 路由层消耗的 token 未被压缩
- 书记员记录的是原始消息，但路由决策用的是原始消息，两者不一致

---

### 方案 C：外部 Proxy 层注入

在 LiteLLM 和 FastAPI 之间插入 Headroom Proxy。

```
Trae → LiteLLM → Headroom Proxy → FastAPI 后端
```

**优点**：
- 零代码侵入
- 完全解耦

**缺点**：
- 增加一个网络跳转，延迟更高
- 运维复杂度增加（多一个进程）
- 无法精确控制"什么该压缩、什么不该压缩"
- 调试链路变长

---

## 推荐方案：方案 A

### 具体实现

#### 1. 配置层（config.yaml 新增）

```yaml
headroom:
  enabled: false  # 默认关闭，按需开启
  mode: proxy     # proxy | library（推荐用 library 模式避免额外进程）
  host: localhost
  port: 8787
  # 压缩策略配置
  compress:
    min_tokens: 500       # <500 token 不压缩（小 prompt 无收益）
    max_ratio: 0.5        # 最大压缩比（保留至少 50%）
    skip_roles:           # 不压缩的角色
      - system
    skip_if_tools: true   # 有工具调用时不压缩（避免破坏 tool 格式）
  # 缓存对齐
  cache_aligner:
    enabled: true
    ttl_seconds: 3600     # 缓存前缀 TTL
```

#### 2. 核心代码（新增 headroom/ 模块）

```
backend/headroom/
  ├── __init__.py        # 导出 compress() 函数
  ├── compressor.py      # 压缩核心逻辑
  └── config.py          # 配置加载
```

#### 3. 接入点（server.py 修改）

```python
# 在 openai_chat_completions 中，路由之前
async def openai_chat_completions(req: OpenAIChatRequest):
    # ... 校验 ...
    
    # Step 1: 构建路由上下文（原始消息，用于意图识别）
    routing_context = await _build_completions_context(req.messages)
    
    # Step 1.5: Headroom 压缩（仅压缩 user/tool 消息，system 消息跳过）
    if headroom_cfg.enabled and _should_compress(req):
        # 先旁路记录原始消息（书记员）
        asyncio.ensure_future(_record_scribe_async(req, routing_context))
        # 再压缩
        compressed = await compress_messages(
            req.messages,
            min_tokens=headroom_cfg.compress.min_tokens,
            skip_roles=headroom_cfg.compress.skip_roles,
        )
        req.messages = compressed
    
    # Step 2: 路由决策（基于压缩后的消息）
    if req.stream:
        resp = await _handle_streaming_chat(req, router, routing_context, ...)
    else:
        resp = await _handle_non_streaming_chat(req, router, routing_context, ...)
    
    return resp
```

#### 4. 压缩策略函数

```python
def _should_compress(req: OpenAIChatRequest) -> bool:
    """判断是否应该压缩"""
    # 有工具调用时不压缩（避免破坏 tool call 格式）
    if req.tools and headroom_cfg.compress.skip_if_tools:
        return False
    # 总 token 数小于阈值时不压缩
    total_chars = sum(len(m.content or "") for m in req.messages)
    if total_chars < headroom_cfg.compress.min_tokens * 4:  # 粗略估算
        return False
    return True
```

---

### 不改变 autorunning 效果的保证

| autorunning 特性 | 方案 A 如何保证不变 |
|-----------------|-------------------|
| **路由决策** | 压缩后的消息更精简，路由决策基于更干净的内容，不会改变路由逻辑 |
| **书记员记录** | 在压缩前旁路原始消息，书记员记录不受影响 |
| **意图增强** | `_build_completions_context` 在压缩前执行，使用原始消息 |
| **流式响应** | 压缩只在请求端，不影响响应流的格式和内容 |
| **Fallback 机制** | 压缩层在路由之前，fallback 逻辑完全不变 |
| **质量评估** | 评估的是 LLM 输出质量，与输入压缩无关 |
| **成本追踪** | 实际 token 消耗会减少，成本追踪自动反映真实消耗 |
| **返回格式** | 返回格式不变，`_llm_router` 元数据不变 |

### 风险与缓解

| 风险 | 缓解措施 |
|------|---------|
| 压缩导致信息丢失 | 配置 `max_ratio: 0.5` 限制最大压缩比；开启 CCR 可逆存储 |
| 首次请求延迟增加 | 可配置 `min_tokens: 500` 跳过小 prompt；预热模型权重 |
| 与工具调用冲突 | `skip_if_tools: true` 跳过有工具的请求 |
| Headroom 版本升级不兼容 | 锁定版本号，使用 `headroom==x.y.z` |
| 本地模型权重占用磁盘 | 约 500MB，可接受 |

---

## 实施步骤

1. **安装 Headroom**：`pip install headroom-ai`
2. **新增配置**：在 config.yaml 添加 headroom 节（默认 disabled）
3. **新建模块**：创建 `backend/headroom/` 三个文件
4. **修改 server.py**：在路由前插入压缩逻辑（约 10 行）
5. **测试**：分别测试 enabled/disabled 两种模式，确认 autorunning 行为不变
6. **灰度**：先在非流式请求上开启，验证稳定后再扩展到流式

## 决策

| 项目 | 决策 |
|------|------|
| 集成方式 | 方案 A — Proxy 层注入（代码内压缩） |
| 默认状态 | disabled（按需开启） |
| 压缩范围 | 仅 user/tool 消息，跳过 system 消息 |
| 跳过条件 | token < 500 或有工具调用 |
| 可逆存储 | 可选开启（CCR） |
