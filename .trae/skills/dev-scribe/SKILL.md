---
name: "dev-scribe"
description: "开发书记员主 Skill。统筹管理案例全生命周期（采集→入库→检索→复盘），作为 Trae 开发者的外部记忆体。当需要记录 LLM 调用历史、检索相似案例、或生成开发复盘报告时调用。"
---

# 开发书记员（dev-scribe）

## 定位

开发书记员是 LLM-Router 项目的核心差异化能力。它作为开发者在 Trae IDE 中工作的"外部记忆体"，记录每次 LLM 调用的上下文、成本和结果，让开发经验可沉淀、可检索、可复用。

## 触发条件

- 开发者在 Trae 中完成一次有价值的 LLM 调用后，需要记录
- 遇到问题需要检索历史类似案例
- 每日/每周需要复盘开发工作
- 需要查看 LLM 调用成本分布

## 核心子能力

```
dev-scribe（主入口）
├─ case-collector         → 案例采集（手动上报 + LiteLLM 日志拉取）
├─ case-retriever         → 案例检索（FTS5 全文搜索 + 标签匹配）
├─ pattern-miner          → 模式挖掘（统计"什么任务用什么模型效果好"）
├─ cost-tracker           → 成本追踪（Token 消耗 + 预算告警 + 省钱对比）
├─ review-reporter        → 复盘报告（Three-Part：摘要/评分/建议）
└─ memory-handover-writer → 交接记录生成（模板化 handover.md，控制膨胀）
```

## 数据流

```
用户手动上报 ─────┐
LiteLLM 日志拉取 ─┼──→ case-collector → cases 表
Trae 导出导入   ──┘
                         │
               ┌─────────┴──────────┐
               ▼                    ▼
        case-retriever        pattern-miner
        (相似案例检索)          (模式发现)
               │                    │
               └─────────┬──────────┘
                         ▼
                  Dashboard 展示
                  review-reporter
                  (每日复盘报告)
```

## 实施优先级

| Phase | 模块 | 依赖 |
|:-----:|------|------|
| P1 | case-collector + case-retriever | 数据基建 |
| P2 | cost-tracker | P1 的 cases 表 |
| P3 | pattern-miner | P2 的数据积累（≥100条） |
| P4 | review-reporter | P3 的模式发现 |

## 中枢 Skill 引用

- `experience-to-skill`（5 步提炼流程）→ 用于案例采集的标准流程
- `agent-os`（Checkpoint 持久化 + 反思闭环）→ 用于复盘报告触发
- `agent-dashboard`（Task Inbox/Outbox + SQLite）→ 用于前端架构参考

## 验收标准

- 案例 CRUD：手动上报、搜索、删除
- 数据完整性：intent + model + tokens + quality_score 必填
- 检索性能：1000 条内 < 500ms
- 报告生成：凌晨 2:00 自动触发每日复盘
