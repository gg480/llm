<div align="center">

# LLM-Router

**智能 LLM 路由网关 · 透明代理 + 书记员旁路**

只需一个虚拟模型接入，自动路由到最佳模型，同时旁路记录每一次调用

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18%2B-61DAFB)](https://react.dev/)
[![License](https://img.shields.io/badge/License-MIT-green)](LICENSE)

</div>

---

## 目录

- [为什么需要 LLM-Router](#为什么需要-llm-router)
- [架构概览](#架构概览)
- [快速开始](#快速开始)
- [核心功能](#核心功能)
- [路由策略](#路由策略)
- [配置说明](#配置说明)
- [项目结构](#项目结构)
- [技术栈](#技术栈)
- [开发指南](#开发指南)
- [License](#license)

---

## 为什么需要 LLM-Router

在实际开发中使用 LLM 时，你可能会遇到这些问题：

| 问题 | 后果 | LLM-Router 的解法 |
|------|------|-------------------|
| 所有请求都走云端 API | 成本高，简单问题也花冤枉钱 | 自动将简单请求路由到本地模型 |
| 多模型切换需要改代码 | 开发体验割裂，IDE 要配多个模型 | 一个 `autoRunning` 虚拟模型统一入口 |
| 调用记录无迹可寻 | 看不到花了多少钱、哪些请求在重复 | 书记员旁路记录每次调用，自动建立案例库 |
| 需要手动选模型 | 每次都要思考"这个问题该用哪个模型" | intent-based 自动路由，按任务类型分配 |

LLM-Router 的核心思想：**你的 IDE/应用只需要配一个模型，后端替你决定用哪个**。

---

## 架构概览

```
                    ┌ ─ ─ ─ ─ ─ ─ ─ ─ ─ ┐
                    │   Trae / Cursor /   │
                    │   Any IDE/Client    │
                    │   Model: autoRunning│
                    └ ─ ─ ┬ ─ ─ ─ ─ ─ ─ ┘
                          │
                  OpenAI-compatible API
                          │
                    ┌─────▼──────┐
                    │ LLM-Router  │
                    │  FastAPI    │
                    └─────┬──────┘
                          │
            ┌─────────────┼─────────────┐
            │             │             │
      ┌─────▼────┐ ┌─────▼────┐ ┌─────▼────┐
      │ DeepSeek  │ │  Ollama  │ │  LiteLLM │
      │ cloud API │ │local model│ │  proxy   │
      └───────────┘ └──────────┘ └──────────┘

    ═══════════ 旁路（不阻塞主流程）═══════════
            ┌────────────────────────┐
            │ 书记员 (Scribe)        │
            │ 案例采集 → FTS5 索引    │
            │ → 模式挖掘 → 复盘报告    │
            └────────────────────────┘
```

### 三层路由决策

```
用户请求 → intent 识别 → task 分类 → pattern 匹配 → rule 兜底 → 模型选择
```

| 层级 | 策略 | 示例 |
|------|------|------|
| intent | 按意图直接路由 | `deep-thinking` → DeepSeek Pro |
| task | 按任务类型映射 | 代码生成 → DeepSeek Flash |
| pattern | 历史模式匹配（最高优先级） | 相同请求 → 复用之前用的模型 |
| rule | 规则兜底 | token < 500 且非代码 → 本地模型 |

---

## 快速开始

### 前置条件

- Python 3.10+
- Node.js 18+（前端构建）
- [Ollama](https://ollama.ai/)（可选，用于本地模型）

### 1. 安装

```bash
# 克隆仓库
git clone https://github.com/gg480/llm.git llm-router
cd llm-router

# 安装后端依赖
pip install -r backend/requirements.txt

# 安装前端依赖（可选，如果需要 Dashboard）
cd frontend && pnpm install && cd ..
```

### 2. 配置

```bash
# 复制环境变量模板
cp .env.example .env

# 编辑 .env，填入你的 API Key
# DEEPSEEK_API_KEY=sk-your-key-here
```

### 3. 启动

```bash
# 启动后端（lite 模式，仅 API 服务）
python -m backend.api.server

# 或者使用启动脚本（full 模式：Ollama + LiteLLM + Backend）
.\llm-router.bat full
```

### 4. 接入

在你的应用中配置 OpenAI 兼容客户端：

```python
from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:9433/v1",  # LLM-Router 地址
    api_key="any-value",                   # 任意值，后端不校验
)

# 使用 autoRunning 模型，后端自动路由
response = client.chat.completions.create(
    model="autoRunning",
    messages=[{"role": "user", "content": "用 Python 写一个快速排序"}]
)
```

---

## 核心功能

### 🔀 智能路由

| 功能 | 说明 |
|------|------|
| autoRunning 虚拟模型 | 一个模型名接入所有后端模型 |
| intent-based 路由 | 按任务类型自动分配最优模型 |
| 历史模式匹配 | 相同的请求自动复用上次的模型选择 |
| 规则兜底 | 可配置的 fallback 策略 |
| 模型映射 | 支持外部模型名到内部路由的映射 |

### 📝 书记员 (Scribe)

| 功能 | 说明 |
|------|------|
| 案例采集 | 自动记录每一次 LLM 调用（不阻塞主流程） |
| FTS5 全文检索 | 基于 SQLite FTS5 的快速案例搜索 |
| 模式挖掘 | 分析历史调用，发现高频模式 |
| 质量评估 | 对 LLM 输出进行质量评分 |
| 复盘报告 | 定期生成使用报告和成本分析 |

### 💰 成本控制

| 功能 | 说明 |
|------|------|
| 成本追踪 | 按 Provider/模型/用户 维度统计 |
| 阈值告警 | 日成本/缓存命中率/错误数超过阈值自动告警 |
| Headroom 压缩 | 发送前压缩 prompt，节省 Token |
| 预算管理 | 设置每日/每月预算上限 |

### 📊 可视化 Dashboard

内置 React 管理界面，提供：
- 调用量/成本趋势图
- 路由分布分析
- 案例检索与查看
- 质量评分面板
- 设置管理

---

## 配置说明

核心配置文件 `backend/config.yaml`：

```yaml
auto_running:
  enabled: true
  routes:
    intent:
      deep-thinking: deepseek-v4-pro      # 深度思考 → 顶级模型
      code-generation: deepseek-v4-flash  # 代码生成 → 性价比模型
      quick-response: local-qwen:latest   # 快速响应 → 本地模型
    fallback_model: deepseek-v4-flash

providers:
  deepseek:
    api_key_env: DEEPSEEK_API_KEY          # 从环境变量读取
    base_url: "https://api.deepseek.com"

  ollama:
    base_url: "http://localhost:11434"

headroom:                                  # Token 压缩
  enabled: true
  min_tokens: 500                          # <500 token 不压缩
  max_ratio: 0.5                           # 保留至少 50%

alert:
  thresholds:
    daily_cost: 7.0                        # 日成本阈值（人民币）
    cache_hit_rate: 0.2                    # 缓存命中率阈值
```

---

## 项目结构

```
llm-router/
├── backend/                   # Python FastAPI 后端
│   ├── api/server.py          # 主服务（API + MCP）
│   ├── config.yaml            # 主配置
│   ├── providers/             # LLM Provider 实现
│   │   ├── router_provider.py # 核心路由逻辑
│   │   └── direct_deepseek.py # DeepSeek 直连
│   ├── scribe/                # 书记员模块
│   │   ├── collector.py       # 案例采集
│   │   ├── retriever.py       # FTS5 检索
│   │   ├── miner.py           # 模式挖掘
│   │   └── reporter.py        # 复盘报告
│   ├── headroom/              # Token 压缩
│   ├── tracker/               # 成本追踪
│   ├── sop/                   # SOP 引擎
│   └── mcp/                   # MCP 服务
├── frontend/                  # React 管理界面
│   └── src/
│       ├── pages/             # 页面组件
│       └── components/        # 通用组件
├── docs/                      # 文档
└── .trae/                     # Trae IDE 配置
```

---

## 技术栈

| 层 | 技术 | 用途 |
|:--:|------|------|
| 后端 | Python 3.10+ | 主服务语言 |
| API | FastAPI + Uvicorn | REST API & SSE 流式 |
| 检索 | SQLite FTS5 | 案例全文检索 |
| 前端 | React 18 + Vite | Dashboard |
| 样式 | TailwindCSS | UI 框架 |
| 图表 | ECharts | 数据可视化 |
| 本地模型 | Ollama | 本地 LLM 推理 |
| 代理 | LiteLLM | 多 Provider 统一代理 |

---

## 开发指南

### 本地开发

```bash
# 后端开发（热重载）
uvicorn backend.api.server:app --reload --port 9433

# 前端开发
cd frontend && pnpm dev

# 运行测试
python -m pytest tests/ -x --tb=short -q
```

### 端口说明

| 端口 | 服务 |
|:----:|------|
| 9433 | LLM-Router 主服务 |
| 9435 | PaddleOCR 服务 |
| 11434 | Ollama API |
| 4000 | LiteLLM Proxy |
| 5173 | 前端开发服务器 |

---

## License

[MIT](LICENSE)

---

<div align="center">
  <sub>Built with ❤️ for developers who care about LLM costs and quality.</sub>
</div>
