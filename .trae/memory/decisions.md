# 架构决策记录 (ADR)

## D-REASONING-CENTER-001: 推理中枢模式

**状态**: 提案
**日期**: 2026-06-05
**决策者**: architect + solution-consultant

---

### 1. 问题

当前 Headroom 压缩的架构存在根本性问题：

```
[FastAPI] → [CompressedProvider] → [RouterProvider] → [LiteLLMProvider]
     ↑ 压缩发生在路由之前          ↑ 路由决策基于压缩后的消息
```

**问题 #12（P1）**：压缩先于路由决策，意图识别准确率下降。
**问题 #8（P0）**：`compress()` 同步调用阻塞事件循环。
**问题 #6（P1）**：轮次保护策略对长代码粘贴场景失效。

这些问题的根因是同一个：**压缩和路由是分离的、无序的**。没有一个统一的"推理中枢"来协调"是否压缩、何时压缩、压缩多少"的决策。

---

### 2. 推理中枢模式（Reasoning Center Pattern）

#### 2.1 核心思想

引入一个 **ReasoningCenter（推理中枢）**，作为所有请求的统一入口。它不是一个中间件或装饰器，而是一个**决策引擎**，负责：

1. **意图识别优先**（不压缩原始消息）
2. **压缩决策**（是否压缩、用什么策略、压缩多少）
3. **路由决策**（路由到哪个模型）
4. **执行**（调用 provider）

#### 2.2 工作流

```
                    ┌─────────────────────────┐
                    │     ReasoningCenter      │
                    │   (推理中枢 · 决策引擎)    │
                    │                          │
[FastAPI] ──→ 1. IntentAnalysis (原始消息)     │
                    │  ├─ 意图识别              │
                    │  ├─ 内容类型检测           │
                    │  └─ 重要性评分             │
                    │                          │
                    │ 2. CompressionDecision    │
                    │  ├─ 是否压缩？            │
                    │  ├─ 用什么策略？          │
                    │  └─ 压缩多少？（动态比率）  │
                    │                          │
                    │ 3. RoutingDecision        │
                    │  ├─ 路由到哪个模型         │
                    │  └─ fallback 策略         │
                    │                          │
                    │ 4. Execute               │
                    │  ├─ 压缩（如有必要）       │
                    │  └─ 调用 Provider         │
                    └──────┬───────────────────┘
                           │
                           ▼
                    [LiteLLMProvider]
```

#### 2.3 输入/输出

**输入**:
```python
class ReasoningInput:
    messages: list[dict]       # 原始消息（未压缩）
    model: str                 # 请求的模型名
    temperature: float
    max_tokens: int
    tools: Optional[list]
    tool_choice: Optional[str | dict]
    routing_context: Optional[dict]  # 来自意图增强器的上下文
```

**输出**:
```python
class ReasoningOutput:
    compressed_messages: list[dict]   # 压缩后的消息（可能等于原始）
    actual_model: str                 # 实际路由到的模型
    actual_provider: str              # 实际路由到的 provider
    compression_stats: dict           # 压缩统计
    routing_decision: RoutingDecision # 路由决策详情
```

#### 2.4 核心组件

```python
class ReasoningCenter:
    """推理中枢 — 统一协调意图识别、压缩决策、路由决策"""

    def __init__(self, router: RouterProvider, compressor: HeadroomCompressor):
        self.router = router
        self.compressor = compressor
        self.intent_analyzer = IntentAnalyzer()  # 新增：意图分析器

    async def reason(self, input: ReasoningInput) -> ReasoningOutput:
        # 第1步：意图分析（基于原始消息）
        intent = await self.intent_analyzer.analyze(input.messages, input.tools)

        # 第2步：压缩决策
        compress_plan = self._decide_compress(intent, input.messages)

        # 第3步：路由决策
        route = await self.router.decide_route(
            messages=input.messages,  # 路由基于原始消息
            intent=intent,
            routing_context=input.routing_context,
        )

        # 第4步：执行压缩
        if compress_plan.should_compress:
            compressed = await self._safe_compress(
                input.messages,
                compress_plan,
            )
        else:
            compressed = input.messages

        # 第5步：调用 provider
        response = await route.provider.chat(
            messages=compressed,
            model=route.model,
            temperature=input.temperature,
            max_tokens=input.max_tokens,
            tools=input.tools,
            tool_choice=input.tool_choice,
        )

        return ReasoningOutput(
            compressed_messages=compressed,
            actual_model=route.model,
            actual_provider=route.provider_name,
            compression_stats=compress_plan.stats,
            routing_decision=route,
        )
```

#### 2.5 IntentAnalyzer（意图分析器）

```python
class IntentAnalyzer:
    """基于原始消息的意图分析（不压缩）"""

    ANALYSIS_WEIGHTS = {
        "has_code": 0.3,        # 代码检测
        "message_length": 0.2,  # 消息长度
        "has_tools": 0.2,       # 工具调用
        "round_count": 0.15,    # 对话轮次
        "content_type": 0.15,   # 内容类型（JSON/代码/文本）
    }

    def analyze(self, messages, tools) -> IntentResult:
        return IntentResult(
            intent_label="code-generation",  # 从 router 的决策中获取
            content_type="code",             # code / json / text / mixed
            importance_score=0.85,           # 0-1 重要性评分
            has_code=True,
            estimated_tokens=1500,
            round_count=5,
        )
```

#### 2.6 CompressionDecision（压缩决策）

```python
@dataclass
class CompressionDecision:
    should_compress: bool
    strategy: str           # "headroom" / "local" / "skip"
    max_ratio: float        # 动态压缩比（基于 importance_score）
    skip_reason: str = ""   # 跳过压缩的原因

class CompressionDecider:
    """压缩决策器 — 基于意图分析结果决定压缩策略"""

    def decide(self, intent: IntentResult, config: HeadroomConfig) -> CompressionDecision:
        # 高重要性内容 → 降低压缩比
        if intent.importance_score > 0.9:
            return CompressionDecision(
                should_compress=True,
                strategy="local",
                max_ratio=0.8,  # 只压缩 20%
            )

        # 代码内容 → 用代码专用压缩
        if intent.content_type == "code":
            return CompressionDecision(
                should_compress=True,
                strategy="local",
                max_ratio=config.compress.max_ratio,
            )

        # 短消息 → 不压缩
        if intent.estimated_tokens < config.compress.min_tokens:
            return CompressionDecision(
                should_compress=False,
                strategy="skip",
                skip_reason=f"<{config.compress.min_tokens} tokens",
            )

        # 默认：用 headroom-ai 压缩
        return CompressionDecision(
            should_compress=True,
            strategy="headroom" if _HEADROOM_AVAILABLE else "local",
            max_ratio=config.compress.max_ratio,
        )
```

---

### 3. 与当前架构的对比

| 维度 | 当前架构 | 推理中枢模式 |
|------|---------|-------------|
| 压缩时机 | 路由之前 | 路由之后（或按需） |
| 路由依据 | 压缩后的消息 | 原始消息 |
| 压缩策略 | 固定 max_ratio=0.5 | 动态（基于重要性评分） |
| 意图识别 | 在 RouterProvider 内部 | 在 ReasoningCenter 统一处理 |
| 事件循环 | 同步阻塞 | `asyncio.to_thread()` 安全 |
| 扩展性 | Decorator 链难扩展 | 插件式组件 |
| 测试性 | 需要启动服务 | 可单元测试每个决策 |

---

### 4. 迁移路径

**Phase 1（当前 Sprint）**：
- 修复 P0 问题（同步阻塞 + 参数传递）
- 添加 `asyncio.to_thread()` 包装
- 修复 `is_available()` 参数透传

**Phase 2（下个 Sprint）**：
- 在现有 CompressedProvider 中嵌入意图感知
- 添加 `ContentTypeDetector`（代码/JSON/文本分类）
- 添加 `ImportanceScorer`（基于内容的重要性评分）

**Phase 3（架构升级）**：
- 实现 ReasoningCenter 类
- 将 CompressedProvider + RouterProvider 合并到 ReasoningCenter
- 移除 CompressedProvider 装饰器模式
- 添加完整的单元测试套件

---

### 5. 风险与缓解

| 风险 | 缓解措施 |
| 架构变更影响现有路由逻辑 | Phase 3 才做架构合并，Phase 1-2 保持兼容 |
| IntentAnalyzer 增加延迟 | 轻量规则引擎（< 5ms），不调用外部 API |
| 动态压缩比可能过度压缩 | 上限硬限制（max_ratio <= 0.3，即保留至少 30%） |
| 与现有测试不兼容 | 先写新测试再重构，保持旧测试通过 |

---

## D-SPECKIT-001: Spec Kit 集成方案

**状态**: 已批准
**日期**: 2026-06-07
**决策者**: architect + solution-consultant

---

### 1. 问题

用户要求将 GitHub Spec Kit（`github/spec-kit`）集成到 LLM-Router 项目中，充分利用其规范驱动开发方法论，增强项目的 Agent 编排能力。

### 2. 集成目标（三重路径）

| # | 路径 | 目标 | 优先级 |
|:-:|------|------|:------:|
| 1 | **MCP Server 注册** | 通过 `spec-kit-mcp` 让 Agent 系统可调用 speckit 工具 | P0 |
| 2 | **CLI 安装** | 本地可用 `specify` 命令进行 SDD 脚手架操作 | P0 |
| 3 | **方法论借鉴** | 吸收 Constitution + 4 阶段流程优化 skill-orchestrator | P1 |

### 3. 集成方案

#### 3.1 MCP Server 注册

```
┌─ LLM-Router MCP 层 ─────────────────────┐
│  mcp/registry.py                         │
│    ├─ 已有: litellm, ollama, ...         │
│    └─ 新增: spec-kit-mcp (端口动态分配)   │
│                                          │
│  mcp/tools.py                            │
│    └─ speckit_init / speckit_specify     │
│       speckit_plan / speckit_implement   │
└──────────────────────────────────────────┘
```

- 使用社区 `spec-kit-mcp`（Rust 实现），通过 cargo install 安装
- 注册为 mcp/ 下的额外 MCP Server 端点
- 通过 mcp/registry.py 管理生命周期

#### 3.2 CLI 安装

- 通过 `uv tool install specify-cli` 安装
- 我们的 Agent 可在 sandbox/ 目录下用 `specify init` 初始化 SDD 项目

#### 3.3 方法论借鉴（优化 skill-orchestrator）

Spec Kit 的 4 阶段流程：
```
Constitution → Specify → Plan → Tasks → Implement
```

对应到我们的 skill-orchestrator：
```
project_rules (宪法) → PRD (规范) → current-sprint (计划) → TodoWrite (任务) → 实现
```

借鉴点：
- **Constitution 机制**：引入项目级别的"宪法"约束 Agent 行为边界
- **Analyze 跨制品检查**：在 Sprint 复盘中加入跨制品的覆盖率分析
- **社区扩展体系**：可在未来建立类似扩展市场

---

## D-RTK-001: RTK 集成方案

**状态**: 已批准
**日期**: 2026-06-07
**决策者**: architect + solution-consultant

---

### 1. 问题

用户要求将 RTK (Rust Token Killer, `github.com/rtk-ai/rtk`) 的能力集成到 LLM-Router 项目中，实现 CLI 命令输出的智能压缩。

### 2. 层级分析

RTK 与 LLM-Router 工作在不同层级，直接代码集成不可行：

| 层级 | RTK | LLM-Router |
|------|-----|-----------|
| Shell CLI 层 | ✅ CLI 代理 | ❌ 不涉及 |
| HTTP API 消息层 | ❌ 不涉及 | ✅ FastAPI 路由 |
| 压缩对象 | git/cargo 等命令输出 | LLM chat messages |

### 3. 集成方案（双路径）

#### 路径 A：Companion Tool（用户侧独立安装）

RTK 作为 LLM-Router 的配套 CLI 工具，用户可独立安装：

```bash
# 安装 RTK
curl -fsSL https://raw.githubusercontent.com/rtk-ai/rtk/refs/heads/master/install.sh | sh
# 注入 Hook
rtk init -g
```

效果：Claude Code 执行 Shell 命令时，输出先经 RTK 压缩再进入 LLM 上下文。与 LLM-Router 叠加使用，实现全链路 Token 节省。

#### 路径 B：Strategy Enhancement（增强 headroom 压缩器）

借鉴 RTK 的四压缩策略增强 `backend/headroom/compressor.py`：

| 新增策略 | RTK 原始策略 | 增强点 |
|----------|-------------|--------|
| 重复行去重 | Deduplication | `_deduplicate_lines()` 合并连续重复行 |
| 相似项分组 | Grouping | `_group_lines()` 按模式聚类 |
| 智能过滤 | Smart Filtering | `_strip_ansi()` 去 ANSI 码 + 去空行 |
| 紧凑 Json | — | `_compact_jsonlines()` 压缩 JSONL |
| 测试输出聚合 | Failure Focus | 识别测试输出，只保留失败项 |

这些增强集成到现有 `_compress_local()` 方法中，作为可选的预处理步骤。

### 4. 实现计划

| 步骤 | 内容 | 归属 | 优先级 |
|:----:|------|:----:|:------:|
| 1 | 增强 `compressor.py`（5 个新函数） | backend-developer | P0 |
| 2 | 新增 `_rtk_compress()` 入口方法 | backend-developer | P0 |
| 3 | 整合到 `_compress_local()` 调用链 | backend-developer | P0 |
| 4 | 创建 RTK 安装脚本 `scripts/install-rtk.ps1` | backend-developer | P1 |
| 5 | 运行已有测试验证不回归 | qa-engineer | P0 |
| 6 | 写 handover 归档 | writing-expert | P1 |

### 5. 风险与缓解

| 风险 | 缓解 |
|------|------|
| 新增压缩策略误伤关键信息 | `_deduplicate_lines` 只折叠连续3行以上重复的模式 |
| 用户不熟悉 RTK 安装 | 提供一键安装脚本 + 文档说明 |
| 与现有 headroom-ai 库冲突 | 新增策略仅用于本地压缩降级路径，headroom-ai 库不受影响 |
| 压缩后信息丢失 | 压缩前备份原始消息（压缩失败时回退） |

### 4. 实现计划

| 步骤 | 内容 | 依赖 |
|:----:|------|:----:|
| 1 | `cargo install spec-kit-mcp` | Rust 工具链 |
| 2 | 注册到 mcp/registry.py | 步骤 1 |
| 3 | `uv tool install specify-cli` | Python 3.11+ |
| 4 | 创建 skill-orchestrator 优化提案 | 步骤 3 体验后 |

### 5. 风险与缓解

| 风险 | 缓解 |
|------|------|
| Rust 工具链未安装 | 退回 npx 版本安装 MCP Server |
| uv 未安装 | 本项目已有 pip，降级到 pip install |
| MCP 端口冲突 | 动态端口分配 + 健康检查 |
