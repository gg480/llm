# LLM-Router V3 — 核心实现方案

> 日期: 2026-05-28
> 来源: ai-engineering-consultant 6 大模块研判报告
> 核心结论: LLM-Router = 开发书记员（dev-scribe），不是路由中间件

---

## 一、研判摘要

### 6 模块逐条结论

| # | 模块 | 结论 | 原因 |
|:-:|------|:----:|------|
| 1 | 智能路由与成本控制 | **外包给 LiteLLM** | Trae 手动切换已解决 80%，LiteLLM 自动路由比自研更好 |
| 2 | 指令优化与意图识别 | **完全放弃** | LLM 本身就是最好的意图识别器，Trae 已注入完整上下文。前置分类是冗余 |
| 3 | 知识库与技能管理 | **核心投入** | Trae 完全不提供，这是 LLM-Router 不可替代的价值 |
| 4 | 工作流自动化 | **暂缓** | Trae Agent 模式已解决基本流程控制。可视化编辑器是独立产品 |
| 5 | 多项目管理 | **融合到模块 3** | 书记员跨项目 = 多项目管理 |
| 6 | 自动化复盘 | **依赖模块 3** | 复盘 = 分析书记员积累的数据 |

### 一句话重定位

> **删掉路由、删掉分类、删掉预处理。LLM-Router = 开发书记员（dev-scribe）。**

---

## 二、核心架构

```
┌──────────────────────────────────────────────────────────┐
│                    LLM-Router Server                      │
│                    (FastAPI, port 9433)                    │
├──────────────────────────────────────────────────────────┤
│                                                           │
│  ┌───────────────────────────────────────────────────┐   │
│  │  Core API（核心 API）                              │   │
│  │  ─────────────────────                             │   │
│  │  POST /api/v2/calls/record  手动上报调用记录        │   │
│  │  GET  /api/v2/cases         案例搜索                │   │
│  │  POST /api/v2/cases         手动上报好案例          │   │
│  │  GET  /api/v2/patterns      发现模式                │   │
│  │  GET  /api/v2/review        今日复盘报告            │   │
│  │  GET  /api/v2/suggest       优化建议                │   │
│  └───────────────────────────────────────────────────┘   │
│                                                           │
│  ┌───────────────────────────────────────────────────┐   │
│  │  Scribe Engine（书记员引擎）                        │   │
│  │  ─────────────────────                             │   │
│  │                                                   │   │
│  │  collector.py     采集器                           │   │
│  │    ├─ 被动采集：用户手动上报 → cases 表             │   │
│  │    └─ 主动采集：从 LiteLLM 日志拉取 → cases 表      │   │
│  │                                                   │   │
│  │  retriever.py     检索器                           │   │
│  │    ├─ 按意图 + 标签检索相似案例                     │   │
│  │    ├─ Top-5 返回                                   │   │
│  │    └─ SQLite FTS5 全文索引                         │   │
│  │                                                   │   │
│  │  miner.py         模式挖掘                         │   │
│  │    ├─ 统计同意图高频使用模型                         │   │
│  │    ├─ 统计同意图平均质量评分                         │   │
│  │    └─ 输出模式建议                                  │   │
│  └───────────────────────────────────────────────────┘   │
│                                                           │
│  ┌───────────────────────────────────────────────────┐   │
│  │  Storage（存储层）                                  │   │
│  │  ─────────────────                                  │   │
│  │  SQLite 3 表:                                       │   │
│  │  - cases:    案例库（intent/prompt/response/模型/评分）│   │
│  │  - case_tags:标签索引                                │   │
│  │  - patterns: 提炼出的模式                            │   │
│  └───────────────────────────────────────────────────┘   │
│                                                           │
│  ┌───────────────────────────────────────────────────┐   │
│  │  Frontend（管理界面，React）                        │   │
│  │  ─────────────────────                             │   │
│  │  - Dashboard: 今日概览（调用数/成本/质量）            │   │
│  │  - Cases: 案例搜索 + 浏览                           │   │
│  │  - Patterns: 发现模式 + 建议                        │   │
│  │  - Review: 每日复盘报告                             │   │
│  └───────────────────────────────────────────────────┘   │
│                                                           │
└──────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────┐
│  辅助能力（可选组件）                                     │
├──────────────────────────────────────────────────────────┤
│                                                           │
│  LiteLLM Proxy（port 4000）                               │
│  ───────────────────────                                 │
│  Trae → LiteLLM → Ollama/DeepSeek                        │
│  提供自动模型路由 + 调用日志（LLM-Router 从日志采集数据）   │
│                                                           │
└──────────────────────────────────────────────────────────┘
```

---

## 三、数据流

### 3.1 主通路（Trae 直连模型，零中间件）

```
用户 → Trae → Ollama（本地）/ DeepSeek（云端）
                                   ↓
用户手动在 LLM-Router Dashboard 上报调用记录
                                   ↓
                          cases 表 ← collector.py
                                   ↓
                          miner.py 分析模式
                                   ↓
                          Dashboard 展示建议
```

### 3.2 辅助通路（启用 LiteLLM 代理时）

```
用户 → Trae → LiteLLM(port 4000) → Ollama/DeepSeek
                                         ↓
                              LiteLLM 日志文件
                                         ↓
                    collector.py 自动拉取日志 → cases 表
```

---

## 四、渐进式实施路线图

### Phase 1：数据基建（现有代码改造，1-2 天）

| 任务 | 内容 | 产出 |
|:----:|------|------|
| P1-1 | 切除 router/preprocessor/enhancer 多余模块 | 干净的代码库 |
| P1-2 | api/server.py 改造：/v1/chat/completions 可选 LiteLLM 代理 | 可运行的 Sidecar |
| P1-3 | tracker/store.py 加手动上报 API：POST /api/v2/calls/record | 数据采集入口 |
| P1-4 | frontend Dashboard 适配新数据流 | 可视化 |

### Phase 2：书记员核心（2-3 天）

| 任务 | 内容 | 产出 |
|:----:|------|------|
| P2-1 | scribe/collector.py：案例采集器（手动上报 + 自动拉取） | 数据积累 |
| P2-2 | scribe/retriever.py：相似案例检索（FTS5 全文搜索） | 知识复用 |
| P2-3 | scribe/miner.py：模式挖掘（统计 + 聚合） | 优化建议 |
| P2-4 | Frontend Cases 页面：搜索 + 浏览案例 | 可视化 |

### Phase 3：省钱落地（1 天）

| 任务 | 内容 | 产出 |
|:----:|------|------|
| P3-1 | LiteLLM 配置模板（复杂度路由） | 自动省钱 |
| P3-2 | Ollama 量化配置指导 | 显存省 30-40% |
| P3-3 | Prompt 缓存策略 | 输入成本省 90% |

### Phase 4：复盘闭环（2-3 天）

| 任务 | 内容 | 产出 |
|:----:|------|------|
| P4-1 | scribe/reviewer.py：每日复盘报告生成 | 日报 |
| P4-2 | scribe/suggester.py：优化建议生成 | 改进方向 |
| P4-3 | Frontend Review 页面 | 可视化 |

---

## 五、SQLite Schema（书记员核心）

```sql
-- 案例库
CREATE TABLE cases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    intent TEXT NOT NULL,              -- 意图/任务类型
    user_input TEXT NOT NULL,          -- 用户原始输入
    optimized_prompt TEXT,             -- 优化后的 prompt
    response_content TEXT NOT NULL,    -- 响应内容
    provider TEXT,                     -- 使用的 Provider
    model TEXT,                        -- 使用的模型
    input_tokens INTEGER DEFAULT 0,
    output_tokens INTEGER DEFAULT 0,
    cost REAL DEFAULT 0.0,
    latency_ms INTEGER DEFAULT 0,
    quality_score REAL DEFAULT 0,      -- 质量评分 (0-100)
    tags TEXT,                         -- JSON 标签数组
    source TEXT DEFAULT 'manual',      -- 'manual' | 'litellm' | 'import'
    usage_count INTEGER DEFAULT 1,     -- 被检索次数
    created_at TEXT DEFAULT (datetime('now','localtime')),
    updated_at TEXT DEFAULT (datetime('now','localtime'))
);

CREATE INDEX idx_cases_intent ON cases(intent);
CREATE INDEX idx_cases_quality ON cases(quality_score DESC);
CREATE INDEX idx_cases_created ON cases(created_at DESC);

-- 全文索引（用于相似案例搜索）
CREATE VIRTUAL TABLE cases_fts USING fts5(
    user_input, response_content, tags,
    content='cases', content_rowid='id'
);

-- 提炼的模式
CREATE TABLE patterns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    intent TEXT NOT NULL,
    description TEXT,
    template TEXT NOT NULL,            -- 可复用模板
    recommended_model TEXT,            -- 推荐模型
    confidence REAL DEFAULT 0.5,
    source_case_ids TEXT,              -- 来源案例 ID 列表
    created_at TEXT DEFAULT (datetime('now','localtime'))
);
```

---

## 六、无需交付的功能（已排除）

| 功能 | 排除原因 | 替代方案 |
|------|---------|---------|
| 关键词任务分类器 | 不可靠，请求体 644KB 无法分类 | LiteLLM 复杂度路由 |
| 前置意图识别 | LLM 自带意图理解能力 | 直接问 LLM |
| Prompt 自动改写 | 可能改变用户意图 | 用户手动使用 Prompt 助手 |
| 可视化工作流编辑器 | 独立产品级别的工作量 | 用 markdown 写 SOP |
| 智能体调度器 | Trae Agent 模式已做 | 手动触发 Agent |
| 多项目独立管理 | 融合到书记员 | 案例库跨项目标签 |
| 优先级队列 | 单人工具不需要 | 无 |

---

## 七、工作量估算

| Phase | 内容 | 预估工时 |
|:-----:|------|:--------:|
| P1 | 数据基建（切除+改造+Dashboard） | 1-2 天 |
| P2 | 书记员核心（采集+检索+挖掘） | 2-3 天 |
| P3 | 省钱落地（LiteLLM+量化+缓存） | 1 天 |
| P4 | 复盘闭环（报告+建议） | 2-3 天 |
| **合计** | | **6-9 天** |
