# @weight: 4 | @owner: solution-consultant | @ttl: 1_sprint | @monitor_point: requirement_fidelity

# 优化方向讨论纪要 2026-06-02

**参与角色**: solution-consultant(主持), architect, ai-engineering-consultant, pm
**用户输入**: autoRunning 已能开发 + 本地模型未深度使用 + 有对话历史数据且前端已改好

---

## 核心结论

下一阶段核心是 **兑现省成本承诺 + 让数据产生价值**，本地模型深度使用需用户确认硬件条件后再推进。

---

## 优先级排序

| 优先级 | 任务 | 价值 | 成本 | 负责人 | 关联债务 |
|:------:|------|:----:|:----:|:------:|:--------:|
| **P0** | 启用 Prompt 缓存（cache/ 模块已存在但未启用） | 高 | 低 | @Backend | D-006 |
| **P1** | 批量导入历史对话数据（已有导入能力） | 中 | 低 | @Backend | 无 |
| **P1** | 用量监控仪表盘（复用前端框架） | 高 | 中 | @Frontend | D-006 |
| **P1** | 启用 PatternMiner 自动注入（数据量达标后） | 高 | 低 | @Backend | 无 |
| **P1** | 下载量化 qwen2.5:7b Q4_K_M | 中 | 低 | @DevOps | D-006 |
| **P1** | 用量告警（基于仪表盘） | 中 | 低 | @Backend | D-006 |
| **P2** | 用户自定义路由规则 | 低 | 低 | @Backend | 无 |
| **P2** | 基于历史相似请求的智能路由 | 高 | 中 | @Backend | 无 |
| **P2** | 本地 RAG（embedding 模型） | 中 | 中 | @Backend | 无 |
| **P3** | 代码补全/离线模式 | 高 | 高 | — | 无 |

---

## 各议题分析

### 议题1: autoRunning 后续价值挖掘

**architect**: 当前三层路由工作正常，建议增加 user_overrides 让用户指定强制路由到 local/cloud；用量监控数据已有（scribe + tracker），缺阈值告警。

**ai-engineering-consultant**: 自定义路由规则技术上简单，但建议只开放"强制 local"和"强制 cloud"两级，避免用户配置错误导致体验下降。用量监控比路由规则更有价值——D-006 未解决前，没有用量数据就无法做成本优化。

**pm**: 用量监控/告警 P1，配合 D-006 一起做；自定义路由规则 P2。

### 议题2: 本地模型深度使用

**architect**: 代码补全需要专用模型（CodeQwen/DeepSeek-Coder 量化版），当前 qwen2.5:7b 能力有限。轻量 RAG 可用 scribe 库的 FTS5 全文索引，不引入新依赖。

**ai-engineering-consultant**: 建议优先级：Prompt 缓存启用（最高价值，省 90%+ 成本）> 量化模型配置 > 本地 RAG > 代码补全。当前硬件条件（推测无 GPU）下代码补全不可行。

**pm**: Prompt 缓存 P0（基础设施），量化模型 P1（依赖用户确认），本地 RAG P2，代码补全 P3。

### 议题3: 对话历史数据利用

**architect**: case-retriever Skill 已建，FTS5 已就绪。PatternMiner 的 min_samples=5 可能不够，当前数据量可能不足以产生统计意义。

**ai-engineering-consultant**: "基于历史相似请求的智能路由"是最有价值的方向——将 case-retriever 结果作为 RouterProvider pattern 层输入。但需要数据量 >= 100 条才有统计意义。建议先通过对话历史导入功能批量导入。

**pm**: 历史相似路由 P1（高价值但依赖数据量），案例检索辅助开发 P1（Skill 已建），路由决策回溯 P2。

---

## 推荐 Sprint 16 调度序列

```
Phase 1（串行）:
  - 启用 Prompt 缓存 → @Backend
  - 批量导入历史对话数据 → @Backend

Phase 2（并行）:
  - 用量监控仪表盘 → @Frontend
  - 启用 PatternMiner 自动注入 → @Backend
  - 下载量化 qwen2.5:7b Q4_K_M → @DevOps

Phase 3（串行）:
  - 用量告警 → @Backend
  - 全链路回归验证 → @QA
```

---

## 风险提示

1. **Prompt 缓存命中率低** — 请求多样性高时缓存效果有限。缓解：只对 temperature=0 且完全匹配的请求生效，先做统计再决定是否扩展。
2. **历史数据质量参差不齐** — 导入后低质量案例可能误导 PatternMiner。缓解：case-verifier 先过滤，min_samples 保持 5+。
3. **量化模型推理速度慢** — 用户体验可能下降。缓解：保留 fallback 到云端，量化模型仅用于低复杂度任务。
4. **D-005 过度架构** — 维护负担持续。缓解：新功能在现有模块增量添加，不新建模块。
