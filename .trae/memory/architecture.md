# @weight: 10 | @owner: architect | @ttl: permanent | @monitor_point: architecture_deviation

# LLM-Router 架构文档

## 项目概述
- 名称: LLM-Router（LLM 智能路由）
- 类型: 全栈 - AI 网关/LLM 智能路由工具 + 开发书记员（双模式）
- 技术栈: Python + FastAPI + React
- 描述: Trae 中只配一个 `autoRunning` 虚拟模型，后端自动路由到本地/云端实际模型。同时作为开发书记员记录每次调用，实现案例沉淀与复盘。双模式并存：透明代理路由 + Sidecar 旁路记录。
- 最后修改: 2026-06-01（同步 autoRunning 单模型代理架构）

## 核心能力
1. **单模型入口** - Trae 只配置一个 `autoRunning` 模型名称，用户无需选择具体模型
2. **智能路由** - 后端根据任务复杂度、上下文长度、实时性要求自动路由到 local / deepseekflash / deepseekpro
3. **多 Provider 支持** - 本地 Ollama + 云 API（DeepSeek 等）
4. **成本控制** - Token 用量追踪、预算告警、成本回溯分析
5. **质量评估** - 调用质量评分、错误率监控、模型退化检测
6. **Trae 深度集成** - 作为 Trae 的模型代理网关，Trae → autoRunning → 后端路由 → 实际模型
7. **MCP 工具层** - 将后端核心能力包装为 MCP 工具（SSE 协议），Trae AI 可直接调用，无需人工操作
8. **需求锚定管线** - 防止 AI 幻觉式设计的五阶段管线（v2 架构新增，2026-06-01 设计评审通过）
9. **开发书记员** - 旁路记录调用案例，实现案例检索、模式挖掘、自动复盘

## 技能来源
- 中枢仓库: d:\02工作\skill
- 初始化时间: 2026-05-26

## 目录结构
```
llm/
├── backend/              # Python FastAPI 后端
│   ├── api/              # REST API 层（server.py）
│   ├── cache/            # Sprint 10: Prompt 缓存模块
│   │   ├── __init__.py   # 导出 CacheManager, CachedProvider
│   │   ├── store.py      # SQLite 持久化层（prompt_cache 表）
│   │   ├── manager.py    # CacheManager 单例（LRU淘汰, TTL管理）
│   │   ├── cached_provider.py  # CachedProvider 装饰器（Decorator模式）
│   │   └── router_provider.py  # RouterProvider 策略路由
│   ├── capability/       # Sprint 18: 能力中心（Capability Hub）
│   │   ├── __init__.py
│   │   ├── registry.py   # 能力注册表管理（CRUD + 状态管理）
│   │   ├── router.py     # 能力路由器（统一调用入口 + 协议转换）
│   │   ├── health.py     # 健康检查调度器
│   │   ├── models.py     # Pydantic 数据模型
│   │   ├── store.py      # SQLite 持久化层（capabilities/capability_calls/capability_health_logs）
│   │   └── deploy/       # 部署适配器
│   │       ├── __init__.py
│   │       ├── docker.py # Docker 部署管理
│   │       ├── process.py# 本地进程管理
│   │       └── remote.py # 远程 API 代理
│   ├── cli.py            # CLI 入口（Sprint 10 恢复, 含 sop 子命令）
│   ├── config.yaml       # 主配置（含 cache / router / capability / mcp 节）
│   ├── evaluator/        # 质量评估模块
│   ├── mcp/              # Sprint 19: MCP 工具层
│   │   ├── __init__.py   # 导出 MCPServer, ToolRegistry
│   │   ├── server.py     # MCP Server 主入口（SSE + 消息处理）
│   │   ├── registry.py   # 工具注册表（静态注册 + 懒加载）
│   │   ├── tools.py      # 7 个核心工具的实现
│   │   └── models.py     # Pydantic 数据模型
│   ├── litellm_config.yaml  # LiteLLM 代理配置（含量化模型）
│   ├── providers/        # 各模型提供商适配器
│   │   ├── __init__.py   # 工厂函数（支持注入缓存）
│   │   ├── base.py       # BaseProvider 抽象基类
│   │   ├── ollama_provider.py
│   │   └── litellm_provider.py
│   ├── scribe/           # 书记员核心模块
│   ├── sop/              # Sprint 10: SOP 流程控制引擎
│   │   ├── __init__.py   # 导出 SOPEngine, SOPDefinition
│   │   ├── schema.py     # Pydantic 数据模型
│   │   ├── engine.py     # 状态机引擎（≤150行）
│   │   └── templates/    # YAML 模板
│   │       ├── new-feature.yaml
│   │       └── bug-fix.yaml
│   └── tracker/          # 调用追踪（CallStore）
├── frontend/             # React 管理界面
├── tests/                # 测试
└── .trae/                # AI 协作配置
```

## 模块职责

### capability/ — 能力中心模块（Sprint 18 新增）

能力中心（Capability Hub）是 LLM-Router 的扩展模块，用于集中管理、部署和调度各种 AI 能力（OCR、图片理解、语音识别等）。

**设计原则**：
- 同进程插件式扩展，复用 LLM-Router 现有基础设施（FastAPI、scribe、tracker、config.yaml）
- 能力后端独立部署（Docker/本地进程/远程 API），保持隔离性
- 调用方不感知后端差异，能力中心负责协议转换和数据格式统一
- 渐进式接入：先 PaddleOCR，后续扩展其他能力

**核心组件**：

| 组件 | 文件 | 职责 |
|------|------|------|
| 能力注册表 | `registry.py` | 能力 CRUD、状态管理、配置加载 |
| 能力路由器 | `router.py` | 统一调用入口、协议转换、后端调用 |
| 健康检查器 | `health.py` | 后台调度器、轮询健康状态、自动恢复 |
| 数据模型 | `models.py` | Pydantic 模型（CapabilityDef/CapabilityCall/HealthLog） |
| 持久化层 | `store.py` | SQLite 表管理（capabilities/capability_calls/capability_health_logs） |
| Docker 管理 | `deploy/docker.py` | Docker 容器启停、状态监控 |
| 进程管理 | `deploy/process.py` | 本地子进程 spawn/监控/重启 |
| 远程代理 | `deploy/remote.py` | 远程 API 代理调用 |

**调用流程**：
```
调用方 → POST /api/v1/capabilities/{name}/invoke
           ├─ Step 1: 验证能力存在且在线（registry）
           ├─ Step 2: 构造能力后端请求（协议转换）
           ├─ Step 3: 调用后端（HTTP，router + deploy adapter）
           ├─ Step 4: 记录到 scribe（复用 CaseRecord）
           ├─ Step 5: 记录调用日志到 capability_calls
           └─ Step 6: 返回统一格式响应
```

**与书记员的联动**：
- 扩展 `CaseRecord` 增加 `capability_type` / `capability_name` 字段
- 能力调用同时写入 `capability_calls` 表和 `cases` 表
- 通过 `scribe_case_id` 字段关联，支持案例检索和模式挖掘

**部署拓扑**（详见 ADR D-CAPABILITY-HUB-001）：
```
┌─────────────────────────────────────────────────┐
│  LLM-Router 主进程（FastAPI）                      │
│  ┌──────────────────────────────────────────┐    │
│  │  capability/（能力中心模块）                │    │
│  │  ├─ registry (能力注册表)                  │    │
│  │  ├─ router (能力路由器)                    │    │
│  │  ├─ health (健康检查调度器)                │    │
│  │  └─ deploy/ (部署适配器)                   │    │
│  └──────────────────────────────────────────┘    │
│  ┌──────────────────────────────────────────┐    │
│  │  scribe/（书记员） — 复用记录能力调用       │    │
│  └──────────────────────────────────────────┘    │
└──────────────────┬──────────────────────────────┘
                   │ HTTP
    ┌──────────────┼──────────────┐
    ▼              ▼              ▼
┌─────────┐  ┌─────────┐  ┌─────────┐
│PaddleOCR│  │ 其他能力  │  │远程API  │
│(Docker) │  │(Process) │  │(Proxy)  │
└─────────┘  └─────────┘  └─────────┘
```

### mcp/ — MCP 工具层模块（Sprint 19 新增）

MCP 工具层将后端核心能力包装为 MCP（Model Context Protocol）工具，让 Trae AI 可直接通过协议调用，无需人工操作。

**设计原则**：
- 同进程插件模式，复用现有 FastAPI 基础设施
- SSE 传输协议（Trae IDE 原生支持）
- 静态注册 + 懒加载（工具处理函数首次调用时导入）
- 与现有 Decorator 模式（CachedProvider/CompressedProvider）风格一致
- 工具调用不阻塞主请求处理

**核心组件**：

| 组件 | 文件 | 职责 |
|------|------|------|
| MCP Server | `server.py` | SSE 连接管理 + MCP 协议消息处理 |
| 工具注册表 | `registry.py` | 工具定义声明（名称、描述、输入 schema、处理函数） |
| 工具实现 | `tools.py` | 7 个核心工具的具体实现 |
| 数据模型 | `models.py` | MCP 协议消息的 Pydantic 模型 |

**部署拓扑**（详见 ADR D-MCP-TOOL-LAYER-001）：
```
Trae IDE (MCP Client)
    │  SSE: GET /mcp/sse
    │  MSG: POST /mcp/messages
    ▼
LLM-Router 主进程 (FastAPI :9433)
    ┌─────────────────────────────────────┐
    │  mcp/（MCP 工具层模块）              │
    │  ├─ server.py (SSE + 消息路由)      │
    │  ├─ registry.py (工具注册表)        │
    │  ├─ tools.py (7 个核心工具)         │
    │  └─ models.py (MCP 协议模型)        │
    └─────────┬───────────────────────────┘
              │ 直接调用 Python 模块
    ┌─────────┼──────────┐
    ▼         ▼          ▼
  scribe/   sop/      cache/
  retriever engine    manager
```

**7 个核心工具**：

| 工具名 | 描述 | 复用模块 |
|--------|------|----------|
| `scribe_search` | 搜索历史案例（FTS5 全文检索） | scribe/retriever |
| `sop_status` | 查询 SOP 流程状态和进度 | sop/engine |
| `cost_stats` | 查询 Token 消耗和成本统计 | tracker/store |
| `cache_stats` | 查询缓存命中率和条目统计 | cache/manager |
| `capability_invoke` | 调用能力中心已注册的能力 | capability/router |
| `project_state` | 获取项目当前状态快照 | project_manager/aggregator |
| `pattern_hints` | 获取路由模式提示（历史模式挖掘） | scribe/miner |

**Trae IDE 配置**：
- MCP Server URL: `http://localhost:9433/mcp`
- 协议: MCP over SSE
- 自动发现工具列表，无需手动配置

### headroom/ — 请求压缩模块（Sprint 待定）
- **HeadroomConfig**: 配置加载（enabled/min_tokens/skip_roles/skip_if_tools）
- **HeadroomCompressor**: 压缩核心逻辑，调用 headroom-ai 库对 user/tool 消息压缩
- **CompressedProvider**: Decorator 模式包裹 RouterProvider，在 chat()/chat_stream() 调用前压缩消息
- 压缩时机：意图增强（`_build_completions_context`）之后、路由决策之前
- 默认状态：disabled（按需开启）
- 与 CachedProvider 的关系：CompressedProvider 在外层，CachedProvider 在内层，可组合使用

### cache/ — Prompt 缓存模块
- **CacheStore**: SQLite 持久化层，表 `prompt_cache(key, response_json, model, created_at, ttl_seconds, access_count)`
- **CacheManager**: 单例管理器，LRU 淘汰（max_entries=50000），惰性过期清理
- **CachedProvider**: Decorator 模式包裹 BaseProvider，temperature=0 时查缓存
- **RouterProvider**: 策略路由（tiktoken 估算 + 正则代码检测），带分级降级

### sop/ — SOP 流程控制引擎
- **schema.py**: Pydantic 模型（StepDefinition, SOPDefinition, SOPRun, StepState）
- **engine.py**: 状态机引擎，状态流 `PENDING → IN_PROGRESS → COMPLETED | BLOCKED`
- **templates/**: YAML 模板（新功能开发、Bug 修复）
- **CLI**: `llm-router.bat sop init|status|next|advance|block|list|templates`

## API 端点汇总

| 端点 | 方法 | 模块 | Sprint |
|------|------|------|:------:|
| `/v1/chat/completions` | POST | autoRunning 代理 | 14 |
| `/v1/models` | GET | 模型列表 | 14 |
| `/api/v1/chat` | POST | chat | 1-9 |
| `/api/v1/chat/stream` | POST | chat_stream | 1-9 |
| `/api/v2/cache/stats` | GET | 缓存统计 | 10 |
| `/api/v2/cache/{key}` | DELETE | 缓存失效 | 10 |
| `/api/v1/capabilities` | GET | 能力列表 | 18 |
| `/api/v1/capabilities/{name}` | GET | 能力详情 | 18 |
| `/api/v1/capabilities/{name}/invoke` | POST | 调用能力 | 18 |
| `/api/v1/capabilities/{name}/health` | GET | 能力健康状态 | 18 |
| `/api/v1/capabilities/calls` | GET | 调用记录 | 18 |
| `/api/v1/capabilities/stats` | GET | 能力统计 | 18 |
| `/mcp/sse` | GET | MCP SSE 连接 | 19 |
| `/mcp/messages` | POST | MCP 消息收发 | 19 |

## 主线 API（V1 + V2）
详见 `docs/api-contracts.md`

---

## autoRunning 单模型代理架构（2026-06-01 新增）

### 设计背景

用户希望 Trae 中只配置一个模型入口，由后端自动决策使用哪个实际模型。这个需求将项目角色从纯 Sidecar 旁路升级为**透明代理+书记员双模式**。

### 核心流程

```
Trae IDE → autoRunning (模型名)
              │
              ▼
        Backend Proxy (:5000)
              │
              ├─ Step 1: 接收请求上下文（messages, tools, stream 参数）
              ├─ Step 2: RouterProvider 三层路由决策
              │     ├─ intent 层：deep-thinking → deepseek-v4-pro
              │     ├─ task 层：code-generation → deepseek-v4-flash
              │     ├─ pattern 层：PatternMiner 历史模式（最高 confidence）
              │     └─ rule 层：短文本+非代码 → local；其他 → deepseek-v4-flash
              ├─ Step 3: 调用实际模型
              │     ├─ local → Ollama (qwen2.5:7b)
              │     ├─ deepseekflash → DeepSeek V4 Flash API
              │     └─ deepseekpro → DeepSeek V4 Pro API
              ├─ Step 4: 书记员旁路记录（scribe 采集调用详情）
              └─ Step 5: 返回响应 + 保障 tool_calls 透传给 Trae
```

### 关键设计原则

1. **透明代理** — Trae 不感知后端路由过程，就像在调用一个真实模型
2. **tool_calls 透传** — 接收到的 tools 字段完整转发给实际模型，Trae Agent 功能不中断
3. **书记员旁路** — 路由决策记录到 scribe 库，不阻塞主请求
4. **三层降级** — 首选模型不可用 → fallback → 错误报告，不丢失请求
5. **配置驱动** — `config.yaml` 的 `proxy.enabled: true` 控制代理模式启停

### 对应配置

- Trae 模型配置：`http://localhost:9433/v1/chat/completions`，模型名 `autoRunning`
- 后端自动路由：RouterProvider 三层路由（intent → task → pattern → rule）
- 实际模型映射：`autoRunning` → RouterProvider.decide_route() → {local, deepseekflash, deepseekpro}
- OpenAI 兼容端点：`POST /v1/chat/completions`（兼容 Trae 的 OpenAI SDK 调用方式，接口契约详见 `docs/api-contracts.md §12`）

---

## 需求锚定子系统（v2 架构 · 2026-06-01 设计评审通过）

### 设计背景

AI 生成式开发的根本缺陷：大模型基于已有案例产生"幻觉式设计"（看起来专业但不吻合用户真实需求）。
三层失效模型：
1. **需求解读失真** — AI 用已有案例的"相似性"替代用户的"独特性"
2. **约束丢失** — 用户隐含约束在 Agent 间传递中被稀释/遗忘
3. **验证短路** — 产出验证的是技术指标而非用户体验指标

### 五阶段需求锚定管线

```
Phase 0: 需求形式化 → RequirementContract（不可变锚点）
Phase 1: 约束注入   → 所有 Agent 共享约束上下文
Phase 2: 探索型设计 → 用户画像驱动，延迟案例参考
Phase 3: 约束受限开发 → 中程验证门
Phase 4: 体验验证   → 用户视角验收
```

### 核心数据结构: RequirementContract

```python
class RequirementContract(BaseModel):
    user_raw_input: str                    # 用户原始描述，不可改写
    extracted_pain_points: list[PainPoint] # 提取的用户痛点
    target_behaviors: list[TargetBehavior] # Given-When-Then 行为定义
    explicit_constraints: list[Constraint] # 用户明确表达的约束
    implicit_constraints: list[Constraint] # 推断约束（标记"待验证"）
    non_goals: list[NonGoal]              # 明确不做的事
    success_criteria: list[SuccessCriterion] # 可验证的验收标准
```

### 新增模块规划

| 模块 | 目录 | 优先级 | 状态 | 描述 |
|------|------|:---:|:----:|------|
| RequirementContract 模型 | `backend/contracts/schema.py` | P0 | 待建 | 需求契约 Pydantic 数据模型 |
| ContractExtractor | `.trae/skills/requirement-extractor/` | P0 | 待建 | 从用户原始描述提取结构化需求契约 |
| ConstraintInjector | agent-os Pre-Execution 插件 | P0 | 待建 | 将需求契约注入所有 Agent 上下文 |
| DeviationDetector | `backend/contracts/deviation.py` | P1 | 已完成 | 语义偏离度检测（embedding 对比） |
| ExploratoryValidator | `.trae/skills/exploratory-validator/` | P1 | 待建 | 用户视角体验走查 |

### 本 Sprint 已完成模块（Sprint 13）

| 模块 | 完成时间 | 产出文件 | 说明 |
|------|:--------:|----------|------|
| DeviationDetector | 2026-06-01 | `backend/contracts/deviation.py` | 语义偏离度检测器，支持 cosine + 词频两种 embedding 降级方案 |
| feedback API | 2026-06-01 | `backend/routes/feedback.py` | 反馈数据采集路由，含 ops-logs / annotations / health 端点 |
| MidDevVerificationGate | 2026-06-01 | `backend/sop/engine.py`（verify_step 方法） | 中程验证门，advance 返回 REQUIREMENT_VERIFY 暂停态 |
| health-scorer | 2026-06-01 | `backend/evaluator/health_score.py` | 五维度健康度评分引擎（含占位维度标记） |
| exploratory-dev SOP 模板 | 2026-06-01 | `backend/sop/templates/exploratory-dev.yaml` | 探索型开发 7 步 SOP 模板 |

> 注意：RequirementContract（schema.py）和 ContractExtractor、ConstraintInjector 仍为待建状态，计划 Sprint 14。

### 探索型开发 SOP 模板

SOP 模板定义于 `backend/sop/templates/exploratory-dev.yaml`，包含 8 个步骤：
1. **需求锚定** — solution-consultant 提取需求契约
2. **关闭先例参考** — 禁止 case-retriever，防止设计锚定
3. **用户体验映射** — product-manager 绘制用户旅程
4. **痛点-功能映射** — architect 做双向追溯映射
5. **开启先例参考** — case-retriever 切换为 reference_only 模式
6. **约束受限开发** — 中程验证门
7. **探索型验证** — qa-engineer 用户视角验收
8. **偏离检测** — DeviationDetector 语义对比

### 反馈闭环（三层）

```
Layer 1: 实时反馈 — MidDevVerificationGate（每完成一个 User Story 触发）
Layer 2: 阶段反馈 — ExploratoryValidator（开发阶段完成触发）
Layer 3: 元反馈   — DeviationDetector + error-guard 联动（Sprint 结束触发）
```

### 渐进式落地路径

| Sprint | 动作 | 改动范围 |
|--------|------|---------|
| Sprint 13 | 扩展 error-guard 增加 requirement_fidelity 字段 | Skill 定义 |
| Sprint 13 | agent-os REFLECTION 增加需求吻合度自评 | Skill 定义 |
| Sprint 13 | SOP 引擎新增 REQUIREMENT_VERIFY 状态 | sop/schema.py + sop/engine.py |
| Sprint 14 | RequirementContract + ContractExtractor + ConstraintInjector | 新建模块 |
| Sprint 14 | exploratory-dev SOP 模板 | YAML 模板 |
| Sprint 15+ | DeviationDetector + ExploratoryValidator | 新建模块 |

---

## 三层级联架构：Agent 强制调度 + Skill 全覆盖 + SOP 真空兜底（2026-06-01 新增）

### 设计背景

现有调度体系存在三层真空地带：

| 层 | 现有系统 | 缺口 |
|---|---------|------|
| Agent 调度 | `team-sop` 角色表，但无强制路由 | 无 Dispatch Table，依赖 SOLO Coder 手工派工 |
| Skill 路由 | `skill-orchestrator` 6 域覆盖，但置信度 < 50% 反问用户 | 反问不是覆盖，是放弃 |
| SOP 兜底 | `SOPEngine` 管理已知 5 模板，无自动发现机制 | 只处理已知场景，未知场景无流程可走 |

**核心缺陷**：三层之间有空隙，用户请求可能在层间丢失或卡住。

### 三层级联过滤架构

```
        用户请求
            │
            ▼
    ┌───────────────────────────────────────┐
    │  Layer 1: Agent 强制调度               │
    │  ┌─────────────────────────────────┐  │
    │  │  Mandatory Dispatching           │  │
    │  │  ├─ Dispatch Table（精确匹配）    │  │
    │  │  ├─ Intent Classifier（模糊匹配） │  │
    │  │  └─ Default: solution-consultant │  │  ← 永不空手返回
    │  └──────────┬──────────────────────┘  │
    │  [必须返回一个 Agent, 无例外]          │
    └─────────────┬─────────────────────────┘
                  │ Agent 已分配
                  ▼
    ┌───────────────────────────────────────┐
    │  Layer 2: Skill 全覆盖                 │
    │  ┌─────────────────────────────────┐  │
    │  │  Catalog-First Routing           │  │
    │  │  ├─ Exact Match（已知场景）      │  │
    │  │  ├─ Similarity Match（语义相似） │  │
    │  │  └─ Generic Task Skill（兜底）   │  │  ← 永不无 Skill 可用
    │  └──────────┬──────────────────────┘  │
    │  [必须返回一个 Skill 链, 无例外]       │
    └─────────────┬─────────────────────────┘
                  │ Agent 调度或 Skill 匹配失效
                  ▼
    ┌───────────────────────────────────────┐
    │  Layer 3: SOP 真空兜底                 │
    │  ┌─────────────────────────────────┐  │
    │  │  Vacuum Auto-Activation          │  │
    │  │  ├─ Auto-Discovery SOP（自动触发）│  │
    │  │  ├─ Step-by-step execution       │  │
    │  │  └─ enrich-catalog（闭环回填）   │  │
    │  └─────────────────────────────────┘  │
    │  [永不请求超时或放弃]                   │
    └───────────────────────────────────────┘
```

### Layer 1: Agent 强制调度

**核心原则**：接收任何请求，必须返回一个 Agent（组），永不空手。

**Dispatch Table**：

```
┌──────────────────┬─────────────────────────┬────────────────────┐
│ task_id / intent │ 主 Agent                │ 辅 Agent           │
├──────────────────┼─────────────────────────┼────────────────────┤
│ deep-thinking    │ architect               │ solution-consultant│
│ code-generation  │ backend-developer       │ qa-engineer        │
│ bug-fix          │ backend-developer       │ qa-engineer        │
│ frontend-ui      │ frontend-developer      │ (无)               │
│ architecture     │ architect               │ (无)               │
│ research         │ technical-researcher    │ solution-consultant│
│ devops           │ devops-engineer         │ (无)               │
│ content-creation │ writing-expert          │ (无)               │
│ data-analysis    │ qa-engineer             │ (无)               │
│ meeting/decision │ solution-consultant     │ multi-agent-meeting│
│ *fallback*       │ solution-consultant     │ architect          │
└──────────────────┴─────────────────────────┴────────────────────┘
```

**强制规则**：
- 无匹配 → **强制**路由到 `solution-consultant`
- 不允许返回 null/None
- 不允许反问"你想找谁"——用户不关心 Agent 分配

### Layer 2: Skill 全覆盖

**核心原则**：每个 Agent 接入时，必须有一个 Skill（链）可用，永不无 Skill 可调用。

**覆盖规则**：
- 每个 Agent 的 Skill 链中，最后一项必须是 Fallback Skill
- Fallback Skill 不能被跳过
- Catalog 更新是 SOP 真空兜底的必有产出

**每个 Agent 的强制 Skill 链**：

| Agent | 主 Skill 链 | Fallback Skill |
|-------|-----------|---------------|
| architect | `api-design` / `code-review` | `generic-task`（分析→设计） |
| backend-developer | `db-migration` / `write-tests` | `generic-task`（开发） |
| frontend-developer | `frontend-design` | `generic-task`（UI） |
| solution-consultant | `solution-planning` / `feasibility-assessment` | `generic-task`（咨询） |
| technical-researcher | `open-source-research` / `tech-selection` | `generic-task`（调研） |
| qa-engineer | `write-tests` / `playwright-cli` | `generic-task`（测试） |
| writing-expert | `writing-expert` | `generic-task`（写作） |

### Layer 3: SOP 真空兜底

**核心原则**：当 Layer 1 和 Layer 2 都失效时，SOP 自动吸入、结构化兜底。

**真空触发器**（任一满足即激活）：
- **A 级**：Agent 调度层返回 fallback（未知 task_id）
- **B 级**：Skill 层返回 generic-task（无精确匹配）
- **C 级**：当前 Skill 链连续 2 步执行失败（error-guard 检测到）
- **D 级**：Agent 主动上报"无法处理当前请求"

**真空发现 SOP 模板**（`backend/sop/templates/vacuum-discovery.yaml` — 待建）：

| 步骤 | 名称 | 负责 Agent | 说明 |
|:----:|------|:----------:|------|
| 1 | analyze-input | solution-consultant | 分析输入，提取领域/目标/约束/交付物 |
| 2 | generate-hypotheses | solution-consultant | 生成 2-3 个执行假设（含置信度） |
| 3 | propose-to-user | solution-consultant | 提交假设让用户选择确认 |
| 4 | execute-confirmed-path | architect | 按确认方向生成正式任务并分派 |
| 5 | enrich-catalog | writing-expert | 回填 Dispatch Table 和 Skill Coverage Matrix |

**真空深度分级**：

| 级别 | 触发条件 | SOP 步骤 | 目标 |
|:----:|---------|---------|------|
| ⚡ 轻度 | A 或 B | 1→2→3→路由 | 快速补位，5 步内回到正轨 |
| 🛡️ 深度 | C 或 D | 全流程 1→5 | 彻底解决 + 知识沉淀 |
| 🔄 自愈 | B（同一 task 第 3 次触发） | 全流程 + 自动创建新 DT 条目 | 不再需要兜底 |

### 三层联动闭环

```
未知请求
  │
  ▼
Layer 1: Agent 调度 → 命中 Dispatch Table? → 是 → 路由到 Agent
  │                                              │
  否                                              ▼
  ▼                                         Layer 2: Skill 匹配
Layer 1: 强制路由 solution-consultant             │
  │                                               命中?
  ▼                                                │
Layer 2: solution-consultant 的 Skill 链         是 ▼
  │                                          执行 Skill 链
  命中? ← ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ┘
  │
  否
  ▼
Layer 3: SOP 真空兜底触发
  ├─ analyze-input → generate-hypotheses → propose-to-user
  ├─ → execute-confirmed-path
  └─ → enrich-catalog → 回填 Layer 1 / Layer 2
      下次同类请求直达 Layer 1，不再触发真空
```

### 实现提示

- 三层架构主要在 `.trae/` 配置层和中枢仓库 Skill 定义层实现，**不修改后端代码**
- `backend/sop/templates/vacuum-discovery.yaml` 是唯一需要新创建的后端文件
- `generic-task` Skill 在中枢仓库定义，项目引用即可
- Dispatch Table 声明在 `team-sop` SKILL.md 中集中维护
