# LLM-Router 产品需求文档（PRD）- Sprint 0

## 一、项目背景

### 1.1 问题陈述
Trae IDE 支持配置多种 LLM 模型（本地 + 云端 API），但当前缺乏智能调度机制：
- 所有任务统一使用同一模型，无法根据任务类型差异化选择
- 深度推理任务（架构设计、代码审查）与简单任务（代码补全、文案生成）混用同一模型
- API 调用成本不可见，月底才知道花了多少钱
- 没有调用质量反馈闭环，无法判断"这个模型适不适合这类任务"

### 1.2 市场调研结论

#### 现存方案对比

| 项目 | 定位 | 我们的差异化 |
|------|------|-------------|
| **LiteLLM** | 通用 LLM 网关（2000+ Provider） | 专注「开发任务」路由，非通用 API 代理 |
| **OpenRouter** | LLM 聚合 SaaS（5% markup） | 本地优先 + 自托管，成本透明 |
| **Portkey** | 企业级 AI 网关（$49/mo） | 面向个人开发者，零额外费用 |
| **Helicone** | 高性能网关 + 可观测性 | 专注「任务分类 + 质量评估」闭环 |

**结论**：不造 Provider 适配器轮子，底层借用 LiteLLM，上层自研「任务分类 + 成本策略 + 质量评估」

#### API 定价格局（2025-2026）

| 层级 | 模型 | 输入/MTok | 输出/MTok | 适用场景 |
|------|------|-----------|-----------|---------|
| **Budget** | Gemini Flash-Lite | $0.25 | — | 简单代码补全 |
| **Budget** | DeepSeek V4 | $0.30 | $0.50 | 日常开发辅助 |
| **Mid** | GPT-5.4 Mini | $0.75 | $4.50 | 代码生成 |
| **Mid** | Claude Haiku 4.5 | $1.00 | $5.00 | 快速分析 |
| **Flagship** | GPT-5.4 | $2.50 | $15.00 | 深度推理 |
| **Flagship** | Claude Sonnet 4.6 | $3.00 | $15.00 | 架构设计 |
| **本地** | Ollama (qwen2.5) | 免费 | 免费 | 本地调试 |

> 输入价格差 12 倍（$0.25 → $3.00），输出价格差 30 倍（$0.50 → $15.00）
> **正确路由 = 直接决定项目运行成本**

## 二、产品定位

### 2.1 一句话定义

> **LLM-Router 是一个面向开发场景的智能模型调度控制器——给定开发任务，自动选最省钱且能胜任的模型。**

### 2.2 核心价值

| 价值 | 说明 | 量化目标 |
|------|------|---------|
| 成本优化 | 按任务类型自动降级/升级模型 | API 支出降低 40-60% |
| 质量保证 | 深度推理任务不走廉价模型 | 关键任务零降级 |
| 透明可查 | 每次调用都有成本 + 质量记录 | 调用记录 100% 可查 |
| 持续改进 | 根据质量反馈自动调整路由策略 | 路由准确率 ≥ 90% |

### 2.3 目标用户
- AI 开发者（使用 Trae IDE）
- 需要在本地模型 + API 之间灵活切换的个人/小团队
- 关注 API 成本但不想手动管理分配的用户

## 三、功能架构

### 3.1 系统架构图

```mermaid
graph TB
    subgraph "LLM-Router"
        A[任务分类器] --> B[路由引擎]
        B --> C[Provider 适配层]
        C --> D[LiteLLM Core]
        
        B --> E[成本追踪器]
        B --> F[质量评估器]
        
        G[配置管理] --> A
        G --> B
        G --> E
        
        H[Dashboard] --> E
        H --> F
    end

    D --> O[Ollama 本地]
    D --> OA[OpenAI API]
    D --> CA[Claude API]
    D --> DS[DeepSeek API]

    T[Trae IDE] --> A
```

### 3.2 核心模块

| 模块 | 职责 | 技术方案 |
|------|------|---------|
| **任务分类器** | 将开发任务分为「深度推理/代码生成/快速响应」等类别 | 规则引擎 + 可选 LLM 辅助分类 |
| **路由引擎** | 根据任务类别 + 成本策略 + 实时状态选择最优模型 | Python 策略模式 |
| **Provider 适配层** | 统一调用接口，屏蔽各 Provider 差异 | 基于 LiteLLM SDK |
| **成本追踪器** | Token 级精确计量、预算告警、成本回溯 | SQLite 本地存储 |
| **质量评估器** | 调用质量评分（准确率/延迟/错误率） | 基于结果元数据评估 |
| **配置管理** | Provider/Model 注册、路由策略配置 | YAML 配置文件 |
| **Dashboard** | 可视化查看调用记录、成本分布、质量趋势 | React 前端 |

### 3.3 任务分类体系

| 任务类别 | 描述 | 推荐模型层级 | 示例 |
|---------|------|-------------|------|
| `deep-thinking` | 深度推理 | Flagship（GPT-5.4/Claude Sonnet） | 架构设计、代码审查、复杂 Debug |
| `code-generation` | 代码生成 | Mid（GPT-5.4 Mini） | 写函数、生成测试、CRUD |
| `quick-response` | 快速响应 | Budget（DeepSeek/Gemini Flash） | 代码补全、文案、简单问答 |
| `local-only` | 本地执行 | 本地（Ollama） | 敏感数据处理、离线场景 |
| `fallback` | 兜底路由 | 按可用性降级 | API 不可用时自动切换 |

## 四、实施路线图

### Phase 1：核心引擎（预计 2 周）

建立最小可用闭环：**任务路由 → 模型调用 → 成本记录**

```
backend/
├── router/
│   ├── classifier.py      # 任务分类器（规则引擎版）
│   ├── engine.py           # 路由引擎（策略模式）
│   └── rules.yaml          # 路由规则配置
├── providers/
│   ├── base.py             # Provider 抽象基类
│   ├── litellm_provider.py # LiteLLM 封装
│   └── ollama_provider.py  # 本地 Ollama 适配
├── tracker/
│   ├── cost.py             # Token/成本追踪
│   └── store.py            # SQLite 存储
├── api/
│   ├── chat.py             # /v1/chat/completions 端点
│   └── models.py           # /v1/models 端点
└── config.yaml             # 全局配置
```

**交付物**：
- [ ] 可运行的路由服务（CLI 模式）
- [ ] 支持 OpenAI / Anthropic / DeepSeek / Ollama 四种 Provider
- [ ] 规则引擎版任务分类器
- [ ] Token 成本记录存入 SQLite
- [ ] 自定义配置（config.yaml）

### Phase 2：评估与调试（预计 1 周）

```
backend/
└── evaluator/
    ├── score.py            # 调用质量评分
    ├── feedback.py         # 用户反馈（手动/自动）
    └── reporter.py         # 周报/月报生成
```

**交付物**：
- [ ] 质量评估模块（延迟/错误率/重试率）
- [ ] 调用历史查看 CLI
- [ ] 成本周报输出
- [ ] 路由规则优化建议

### Phase 3：管理界面（预计 2 周）

```
frontend/
├── pages/
│   ├── dashboard.tsx       # 总览看板
│   ├── calls.tsx           # 调用记录
│   ├── costs.tsx           # 成本分析
│   └── config.tsx          # 配置管理
└── components/
    ├── ModelSelector.tsx   # 模型选择器
    ├── CostChart.tsx       # 成本图表
    └── QualityBar.tsx      # 质量指标
```

**交付物**：
- [ ] React 管理界面
- [ ] 成本分布图表
- [ ] 调用记录查询
- [ ] Provider/Model 配置管理
- [ ] 路由策略在线配置

### Phase 4：Trae 集成（预计 1 周）

**交付物**：
- [ ] Trae 模型配置生成器（自动生成配置文件）
- [ ] LLM-Router 作为 Trae 自定义 Provider 的接入方案
- [ ] 一键启动脚本

## 五、技术选型

| 组件 | 选择 | 理由 |
|------|------|------|
| 运行时 | Python 3.11+ | LLM 生态最成熟 |
| Web 框架 | FastAPI | 异步支持、流式响应原生支持 |
| Provider 桥接 | LiteLLM SDK | 成熟、2000+ Provider、MIT 协议 |
| 本地模型 | Ollama | 最简部署、支持主流开源模型 |
| 数据存储 | SQLite | 个人开发工具，无需独立 DB |
| 配置格式 | YAML | 人类可读、易于版本管理 |
| 前端 | React + Vite | 轻量、快速迭代 |
| 图表 | ECharts | 成本趋势/质量分析可视化 |

**依赖检查**：
- `pip install litellm` - 核心依赖，必须
- `pip install openai anthropic` - Provider SDK（LiteLLM 底层使用）
- Ollama 可在本地独立运行，不是代码依赖

## 六、风险登记表

| 风险 | 概率 | 影响 | 缓解措施 |
|------|------|------|---------|
| LiteLLM 版本升级导致接口不兼容 | 中 | 高 | 锁定版本号，使用 `pip freeze` |
| 任务分类不准导致路由错误 | 高 | 中 | Phase 1 用规则引擎，避免自动推理 |
| API 价格频繁变动导致成本估算偏差 | 高 | 低 | 成本追踪器使用 Provider 实时返回的 usage |
| 本地模型性能不足 | 低 | 中 | 自动检测本地模型可用性，不可用时降级到 Budget API |

## 七、验收标准

| 验收项 | 标准 | 阶段 |
|-------|------|------|
| 路由引擎可用 | `curl /v1/chat/completions` 返回正确响应 | P1 |
| 三路 Provider 调用 | OpenAI / Anthropic / Ollama 均可正常调用 | P1 |
| 成本记录 | 每次调用的 Token 用量和成本存入 SQLite | P1 |
| 任务分类 | 至少 4 种任务类别可配置路由策略 | P1 |
| 质量评分 | 每次调用记录延迟 + 错误状态 | P2 |
| 管理界面 | 可查看调用历史 + 成本分布 | P3 |
| Trae 集成 | 提供 Trae 自定义 Provider 配置方案 | P4 |
