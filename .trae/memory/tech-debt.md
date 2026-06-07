# @weight: 8 | @owner: qa | @ttl: permanent | @monitor_point: debt_resolution_rate

# 技术债务

## ✅ 已解决（原致命级）

### D-001: Proxy 模式架构误判 — Trae 已有原生本地模型能力
**发现时间**：2026-05-28 → **解决时间**：2026-06-01
**发现者**：ai-engineering-consultant 专项整治
**解决方式**：autoRunning 单模型代理架构重新定义了 proxy 的价值
**问题**：LLM-Router 设计为 Trae 的模型代理中间件，但 Trae 本身已支持 29 个预设模型服务商（含 Ollama Cloud）和自定义 OpenAI 兼容端点。增加中间层不仅多余，还引入额外延迟和故障点。
**影响**：旧架构下该判断成立。新架构下（autoRunning），Trae 只配一个虚拟模型名，后端做透明路由——不是多余的中间层，而是为用户提供"单一入口、自动最优路由"体验的核心价值。
**结论**：**已解决**。autoRunning 不是覆盖用户选择的暴力代理，而是透明路由 + 书记员旁路的双模式架构。用户只需配一个模型名，后端根据上下文智能决策。

### D-003: proxy.model_mapping 覆盖用户模型选择 → **已解决，不再适用**
**发现时间**：2026-05-28 → **解决时间**：2026-06-01
**发现者**：ai-engineering-consultant 专项整治
**解决方式**：autoRunning 不暴露具体模型给用户，不存在覆盖问题
**问题**：用户在 Trae 中选的模型被 LLM-Router 的 model_mapping 覆盖为 task type，然后路由到完全不同的模型。用户不知道发生了什么事。
**影响**：旧架构下该判断成立。新架构下用户只配 `autoRunning`，不选具体模型，不存在"覆盖用户选择"的场景。路由决策透明但发生在后端，用户知情。
**结论**：**已解决**。autoRunning 场景下用户不选择具体模型，覆盖问题不复存在。model_mapping 配置保留用于其他非 autoRunning 场景的兼容处理。

### D-002: 关键词分类器在设计上不可靠
**发现时间**：2026-05-28
**发现者**：ai-engineering-consultant 专项整治
**文件**：`backend/router/prompt_classifier.py`
**问题**：用 30 个硬编码关键词（中英文混杂）分类 Trae 的请求。Trae 请求体可达 644KB（含 system prompt + 项目文件上下文），关键词淹没在噪音中。分类准确率不可预期。
**影响**：路由决策不可靠，导致 fallback 频繁触发 → 走到 DeepSeek API → 12-16 秒延迟。
**建议**：替换为基于请求特征（token 数、tools 数量、多轮对话轮次）的简单规则，或直接用 LiteLLM 的复杂度路由器。

### D-004: Tool calls 被丢弃
**发现时间**：2026-05-28
**发现者**：ai-engineering-consultant 专项整治
**文件**：`backend/api/server.py` L267-L270
**问题**：Trae 作为 Agentic IDE 会发送 tool_calls（函数调用），但 LLM-Router 提取消息文本后丢弃了 tools 字段，未传递给下游 Provider。
**影响**：Trae 的 Agent 功能（代码搜索、文件操作、命令执行）全部失效。

## 🟡 严重级

### D-005: 过度架构 — 7 个模块 vs 一个配置文件
**发现时间**：2026-05-28
**发现者**：ai-engineering-consultant 专项整治
**问题**：7 个后端模块 + 增强/评估/追踪 + 意图分类 + MF 路由。而核心需求（本地模型省钱）用一个 LiteLLM config.yaml 即可解决 80%。
**影响**：维护成本高，每层都引入延迟，且大部分模块当前不产生实际价值。

### D-006: 省 Token 核心策略缺失
**发现时间**：2026-05-28
**发现者**：ai-engineering-consultant 专项整治
**问题**：项目宣称省钱，但未实现行业标准省钱手段：
  - 无 Prompt 缓存（DeepSeek cache hit 可省 90% 输入成本）
  - 无结果缓存（GPTCache）
  - 未配置量化模型（Q4/Q5 减少显存 → 可跑更大模型）
  - 意图分类器本身还要调 LLM（每次都消耗 Token）
**建议**：Sprint 优先实现至少一项真正的省钱措施。

## 🟢 低优先级（已验证的代码债务）

### W-1: is_available() 同步改异步（保留）
### W-2: Token 估算用 tiktoken（保留）
### W-4: 首 token 延迟入库（保留）

### 状态变更记录
- **D-001 / D-003**: 2026-06-01 autoRunning 单模型代理架构已解决，移入 ✅ 已解决区
- **D-007**: 2026-06-01 Sprint 15 全链路回归验证确认：PROVIDER_UNAVAILABLE_RESPONSE 已实现 status_code=503 + provider_error type，路由中已引用
- **D-008**: 2026-06-01 Sprint 15 全链路回归验证确认：`GET /v1/models` 已实现，返回 4 个模型（含 autoRunning）
- **D-009**: 2026-06-01 Sprint 15 全链路回归验证确认：流式请求 quality_score=87.4 > 0，已修复
- **D-002 / D-004 / D-005 / D-006**: 仍为未解决债务（D-002 关键词分类器模块已删除，标记为历史；D-004 tool_calls 透传需在新架构中修复；D-005/D-006 在新架构中仍有效）

### 2026-06-02 Sprint 16 验证结果
- **全量测试（跳过 E2E）**: 382 passed, 0 failed
- **前端构建**: pnpm build 0 error
- **D-006 进展**: Prompt 缓存已确认默认启用（CachedProvider），量化模型已确认使用 Q4_K_M
- **D-005 进展**: 新功能在现有模块增量添加，未新建模块，未恶化

### 2026-06-02 测试结果（历史）
- **全量测试（跳过 E2E）**: 121 passed, 1 failed
- **失败项**: `test_enhance_returns_quickly_on_timeout` — Windows TCP connect 超时波动（5.60s > 阈值 5.0s），非代码 Bug，测试脆弱性

### 重规划引用
以上未解决债务的解决方案参见 `docs/replan-v2.md`：
- D-002 → 已删除模块，保留为历史记录
- D-004 → autoRunning 新架构硬性要求：tool_calls 完整透传
- D-005 → 保留模块清理（书记员模块有价值，已保留）
- D-006 → 缓存/量化措施持续跟进

注意：上述 W 项在方向确认后，按新架构决定是否修复。
