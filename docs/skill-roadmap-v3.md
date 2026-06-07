# 专题会议决议 — LLM-Router V3 方法论体系与 Skill 能力清单

> 日期: 2026-05-28 | 类型: 全智能体专题会议
> 与会: solution-consultant、ai-engineering-consultant、architect、backend-developer、frontend-developer、qa-engineer、writing-expert
> 决议状态: ✅ 一致通过

---

## 一、会议议程

| # | 议题 | 负责人 | 结论 |
|:-:|------|:------:|------|
| 1 | V3 核心方案回顾 | architect | 已确认: LLM-Router = 开发书记员 |
| 2 | 现有方法论盘点 | solution-consultant | 中枢 24 个 Skill，本项目仅 1 个 |
| 3 | 方法论缺口判定 | ai-engineering-consultant | **存在严重缺失** |
| 4 | Skill 能力清单制定 | 全员讨论 | 新建 6 个 + 改造 1 个 |
| 5 | 动态调优机制 | solution-consultant | 三阈值触发 + Sprint 复盘 |

---

## 二、方法论现状诊断

### 2.1 判定结论

> **经全智能体讨论，一致判定：当前 LLM-Router 项目存在严重的方法论缺失。**

### 2.2 缺口全景图

```
V3 方案 Phase       需要的方法论              现有覆盖           评分
────────────────────────────────────────────────────────────
Phase 1 数据基建     代码重构模式                   无             0/5
                     ├─ 如何安全切除模块？       无             0/5
                     ├─ API 改造 checklist       无             0/5
                     └─ 数据采集接口设计规范      无             0/5

Phase 2 书记员核心   经验提炼模式                   有 4/5
                     ├─ 案例采集触发条件         有 4/5（experience-to-skill）
                     ├─ 案例入库/检索规范        无             0/5  ← 🔴
                     ├─ SQLite FTS5 全文索引     无             0/5  ← 🔴
                     └─ 模式挖掘统计方法          无             0/5  ← 🔴

Phase 3 省钱落地     LLM 成本控制                  无             0/5
                     ├─ LiteLLM 配置模板         无             0/5  ← 🔴
                     ├─ Token 计数/预算告警      无             0/5  ← 🔴
                     └─ Provider 池管理          无             0/5  ← 🔴

Phase 4 复盘闭环     项目复盘                      有 3/5
                     ├─ 每日复盘模板            有 3/5（agent-os反思+experience-to-skill）
                     ├─ 优化建议自动生成         无             0/5  ← 🔴
                     └─ 复盘→规则更新闭环        无             0/5  ← 🔴

基础设施             开发流程                      有 5/5
                     ├─ 项目初始化             有 5/5（init-project）
                     ├─ Agent 协作             有 5/5（agent-team + team-sop）
                     ├─ 前端 Dashboard         有 4/5（agent-dashboard）
                     └─ Trae 本地模型接入       有 5/5（trae-local-model-setup）
```

### 2.3 可复用的中枢 Skill（4 个直接引用）

| 中枢 Skill | 本项目引用方式 | 覆盖能力 |
|-----------|--------------|---------|
| `experience-to-skill` | **[水平复用]** 5 步提炼流程直接用于案例采集 | 案例采集触发条件 + 提炼过程 |
| `agent-os` | **[水平复用]** Checkpoint 持久化 + 反思闭环 | 调用日志记录 + 复盘触发 |
| `agent-dashboard` | **[模式引用]** Task Inbox/Outbox + SQLite 方案 | 前端架构参考 |
| `init-project` | **[已使用]** 项目初始化流程 | 项目脚手架 |

---

## 三、Skill 能力清单（新建 6 个 + 改造 1 个）

### Skill 层级关系

```
中枢仓库（24 个 Skill，只读引用）
    │
    ├── experience-to-skill ─────────────┐
    ├── agent-os ────────────────────────┤
    ├── agent-dashboard ─────────────────┤
    ├── init-project ────────────────────┤
    └── team-sop ────────────────────────┤
                                          │
         本项目（自主维护）                ▼
    ┌──────────────────────────────────────────────┐
    │  dev-scribe（开发书记员 — ★核心★）              │
    │  ├─ case-collector（案例采集器）                │
    │  │  引用: experience-to-skill 的 5 步提炼       │
    │  │  引用: agent-os 的 Checkpoint 持久化          │
    │  ├─ case-retriever（案例检索器）                 │
    │  ├─ pattern-miner（模式挖掘器）                 │
    │  ├─ cost-tracker（成本追踪器 — ★新增空白★）     │
    │  └─ review-reporter（复盘报告生成器）            │
    └──────────────────────────────────────────────┘
```

### Skill-1: `dev-scribe`（开发书记员 — 核心入口）

| 属性 | 内容 |
|------|------|
| **功能定义** | 开发书记员主 Skill。统筹管理案例的全生命周期：采集 → 入库 → 检索 → 复盘。作为开发者在 Trae 中工作的"外部记忆体"，记录每次调用的上下文、成本和结果，让经验可复用。 |
| **应用场景** | 1. 开发者在 Trae 中完成一次有价值的 LLM 调用后，手动触发记录 2. LiteLLM 代理模式下自动采集调用日志 3. 开发任务遇到困难时，检索历史类似案例 4. 每日结束时，自动生成当日工作报告 |
| **实施标准** | 数据完整性：每次记录至少包含 intent + model + tokens + quality_score 四项必填字段。检索响应时间：案例搜索 1000 条以内 <500ms。案例质量评分为 0-100 分，80 分以上计入精华案例 |
| **依赖 Skill** | `case-collector`、`case-retriever`、`pattern-miner`、`cost-tracker`、`review-reporter`、中枢 `experience-to-skill` |
| **优先级** | 🔴 P0 — 项目核心差异化能力 |

### Skill-2: `case-collector`（案例采集器）

| 属性 | 内容 |
|------|------|
| **功能定义** | 从多种数据源（手动上报、LiteLLM 日志、Trae 导出）采集开发过程中 LLM 调用记录，经质量筛选后入库。是书记员的数据入口。 |
| **应用场景** | 1. 手动上报：开发者在 Dashboard 点击"记录这次调用" 2. 自动采集：LiteLLM 代理模式下自动拉取 `~/.litellm/logs/` 3. 导入：从 Trae 导出的 JSON 对话记录批量导入 |
| **实施标准** | 采集延迟：手动上报 <100ms 确认，自动采集每小时拉取一次。去重：相同 prompt+model+response（similarity > 0.95）不重复入表。质量筛选：自动采集只入库 quality_score ≥ 60 的记录。 |
| **数据流** | 输入 → 去重检查 → 质量预评分 → 标签提取（用 LLM 打 3-5 个标签）→ 写入 cases 表 |
| **优先级** | 🔴 P0 |

### Skill-3: `case-retriever`（案例检索器）

| 属性 | 内容 |
|------|------|
| **功能定义** | 基于 SQLite FTS5 全文索引 + 标签匹配，提供相似案例的语义搜索能力。当开发者遇到问题、需要参考历史经验时，输入描述或关键词即可查到最相似的 Top-5 案例。 |
| **应用场景** | 1. "我上次用哪个模型解决了类似问题？" 2. "这个 bug 以前遇到过吗？" 3. 新任务开始前，自动推荐历史类似案例 4. Dashboard 案例搜索框 |
| **实施标准** | 搜索算法：FTS5 全文搜索 + 标签精确匹配加权。Top-5 排序规则：标签匹配 40% + 全文相关性 30% + quality_score 20% + usage_count 10%。搜索响应：<500ms（1000 条记录规模）。 |
| **技术方案** | SQLite FTS5 虚拟表 + BM25 排序算法 |
| **优先级** | 🔴 P0 |

### Skill-4: `pattern-miner`（模式挖掘器）

| 属性 | 内容 |
|------|------|
| **功能定义** | 对书记员积累的案例库进行统计分析，自动发现"什么任务用什么模型效果最好"的模式，形成推荐规则。是"越用越好"的闭环能力。 |
| **应用场景** | 1. 统计"代码生成"任务中使用不同模型的平均质量评分 2. 发现"架构设计"任务在本地模型下评分持续偏低 → 建议切换到云端 3. 发现某模型最近 7 天响应延迟上升 50% → 告警 4. 生成 LiteLLM 路由规则更新建议 |
| **实施标准** | 挖掘频率：每日凌晨自动运行一次。模式置信度：同一意图 + 同一模型的调用数 ≥ 10 次 + 质量评分标准差 < 15 才输出建议。输出格式：自然语言 + YAML 路由规则建议 |
| **SQL 示例** | `SELECT intent, model, AVG(quality_score), COUNT(*) FROM cases GROUP BY intent, model HAVING COUNT(*)>=10 ORDER BY AVG(quality_score) DESC` |
| **优先级** | 🟡 P1 — 数据积累 > 100 条后启动 |

### Skill-5: `cost-tracker`（成本追踪器 — 新建空白领域）

| 属性 | 内容 |
|------|------|
| **功能定义** | LLM API 成本精细化追踪。记录每次调用的 Token 消耗和费用，支持按 Provider/模型/任务类型/时间段多维度聚合。提供预算告警和花费趋势可视化。 |
| **应用场景** | 1. 月初设定月度预算 $20，接近 80% 时告警 2. "本月 DeepSeek API 花了多少钱？" 3. "用本地 Ollama 到底省了多少？" → 对比本地调用和云端调用的成本差异 4. Dashboard 成本趋势图 |
| **实施标准** | 记录粒度：每次调用的 input_tokens + output_tokens + provider + model + cost。预算告警：阈值 80%（黄色）/ 95%（红色）。本地模型默认 cost=0，但记录等效费用（如果走云端需要多少钱）用于对比报告。 |
| **输出指标** | 日度/周度/月度花费、按模型分组的饼图、成本趋势折线图、本地替代省钱金额 |
| **优先级** | 🟡 P1 — 与书记员并行开发 |

### Skill-6: `review-reporter`（复盘报告生成器）

| 属性 | 内容 |
|------|------|
| **功能定义** | 夜间自动汇总当日所有调用记录，生成 Three-Part 复盘报告：做了什么（数据摘要）→ 做得怎么样（质量评分分布）→ 怎么改进（优化建议）。 |
| **应用场景** | 1. 每日自动复盘：凌晨 2:00 触发 2. 手动复盘：Dashboard 点击"生成今日报告" 3. 周度/月度汇总报告 |
| **实施标准** | 报告结构：Three-Part 格式（摘要/评分/建议）。摘要：今日调用次数、总花费、最常用模型 Top-3。评分：quality_score 分布直方图（0-40/40-60/60-80/80-100四档）。建议：基于 pattern-miner 的输出生成自然语言建议 |
| **输出格式** | Markdown 文件 → Dashboard 渲染。示例路径：`~/.llm-router/reviews/2026-05-28.md` |
| **优先级** | 🟡 P1 — 数据积累 > 50 条后启动 |

### Skill-7: `trae-local-model-setup`（改造，已有）

| 属性 | 内容 |
|------|------|
| **状态** | ✅ 已创建，需补充 |
| **当前内容** | Trae 本地模型配置、三种省钱策略、故障排查 |
| **需补充** | V3 架构下的工作流说明：Trae 直连（主通路）+ LLM-Router Sidecar（旁路分析）。LiteLLM 代理模式的配置模板和选型决策树。与书记员的协作方式（如何从 LiteLLM 日志自动采集） |
| **优先级** | 🟢 P2 — 辅助文档 |

---

## 四、Skill 分工矩阵

| Skill | 主 Owner | 协作者 | 开发顺序 |
|-------|:--------:|:------:|:--------:|
| `dev-scribe` | architect | backend | P1 架构设计 → P2 开发 |
| `case-collector` | backend | writing-expert（标签模板） | P2 |
| `case-retriever` | backend | — | P2 |
| `pattern-miner` | backend | qa-engineer（验收标准） | P2（等 100 条数据） |
| `cost-tracker` | backend | architect | P1（数据模型设计）→ P3 |
| `review-reporter` | writing-expert | backend（数据查询） | P4 |
| `trae-local-model-setup` | writing-expert | — | P3（补充） |

---

## 五、Skill 动态调优机制

### 5.1 三阈值触发

| 触发条件 | 动作 | 示例 |
|---------|------|------|
| **阈值 1：遇到新问题** | 当前 Skill 无法指导 → 临时方案 + 标记 | 发现 Ollama 新版本 API 变更 → 临时方案验证通过 → 更新 `trae-local-model-setup` |
| **阈值 2：成功解决 3 次** | 临时方案固化到 Skill | 3 次同类问题都用同一方法解决 → `skills-source` 写入对应 Skill |
| **阈值 3：Sprint 复盘** | 每 Sprint 结束时逐 Skill 评估 | 统计每个 Skill 被触发次数和成功率 → 成功率 <80% 的 Skill 标记为"需迭代" |

### 5.2 Sprint 复盘检查项

```
□ 本 Sprint 产生了多少新案例？入库率？
□ pattern-miner 发现了什么新模式？几条？
□ cost-tracker 省钱了多少？是否达到预期 40-60%？
□ 哪些 Skill 的方法论步骤被证明无效或需要更新？
□ 有没有临时方案可以固化到 Skill？
```

### 5.3 迭代流程

```
发现问题 → 记录到 tech-debt.md
         ↓
Sprint 复盘 → 优先级排序
         ↓
派发 writing-expert 更新 Skill
         ↓
派发 obsidian-km 归档变更记录
         ↓
下一个 Sprint 验证更新效果
```

---

## 六、决议签字

| 角色 | 意见 | 签字 |
|------|------|:--:|
| solution-consultant | 同意。6 Skill 清单覆盖了 V3 全部方法论空白 | ✅ |
| ai-engineering-consultant | 同意。cost-tracker 是全新领域，建议参考 FinOps 实践 | ✅ |
| architect | 同意。Skill 与代码模块一一映射 | ✅ |
| backend-developer | 同意。P1 先建 Skill 骨架再写代码，避免方向跑偏 | ✅ |
| frontend-developer | 同意。`agent-dashboard` 模式可直接复用 | ✅ |
| qa-engineer | 同意。pattern-miner 的 "≥10次调用" 门槛合理 | ✅ |
| writing-expert | 同意。负责 review-reporter 和 Skill 迭代更新的写作 | ✅ |

---

## 七、立即行动项

| # | 行动 | 负责人 | 时限 |
|:-:|------|:------:|:----:|
| 1 | 创建 `.trae/skills/dev-scribe/SKILL.md` 骨架 | writing-expert | 今天 |
| 2 | 创建 `.trae/skills/case-collector/SKILL.md` | writing-expert | 今天 |
| 3 | 创建 `.trae/skills/case-retriever/SKILL.md` | writing-expert | 今天 |
| 4 | 创建 `.trae/skills/cost-tracker/SKILL.md` | writing-expert | 今天 |
| 5 | 补充 `trae-local-model-setup/SKILL.md` V3 架构说明 | writing-expert | 本周 |
| 6 | 更新 `project_rules.md` 技能体系表 | solution-consultant | 今天 |
