# Skill 分工新体系 — 方案团队与开发推理中枢双层分工架构

> 日期: 2026-06-02
> 状态: 设计稿（待评审）
> 来源: [2026-06-01 对话总结](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/sandbox/conversation-summary-2026-06-01.md) D-003

## 背景

现有 Skill 体系中，所有 Skill 的归属仅按职能划分（backend-developer / frontend-developer / qa-engineer 等），未区分 Skill 的**类型**（技术型 vs 业务型）。这导致两个问题：

1. `requirements-analyst` 和 `backend-dev-sop` 归入同一维度，但前者需要业务理解能力，后者需要技术推理能力
2. 技术攻关场景中，推理中枢（ai-engineering-consultant）的角色未被显式定义

2026-06-01 达成的新决策：**技术型 Skill 由开发推理中枢（ai-engineering-consultant）处理，业务/需求型 Skill 由方案团队（solution-consultant）处理。** 混合型 Skill 由双方协作。

---

## 1. 两层 Skill 分工矩阵

### 划分原则

| 维度 | 技术型 | 业务型 | 混合型 |
|------|--------|--------|--------|
| 核心能力 | 代码推理、算法选择、最佳实践 | 业务理解、需求分析、策略判断 | 流程化执行 + 策略决策 |
| 负责团队 | 开发推理中枢 | 方案团队 | 双方协作 |
| 典型场景 | "这个 Bug 怎么改"、"这个架构怎么设计" | "这个需求合不合理"、"这个方案划不划算" | "部署流程怎么跑" |

### 完整矩阵

| Skill | 类型 | 负责团队 | 说明 |
|-------|:----:|:--------:|------|
| **`backend-dev-sop`** | 技术型 | 开发推理中枢 | 后端实现流程，需推理最佳实践和代码质量把控 |
| **`db-migration`** | 技术型 | 开发推理中枢 | Schema 变更策略，需技术推理以评估影响范围 |
| **`write-tests`** | 技术型 | 开发推理中枢 | 测试编写策略（单元覆盖、边界条件、mock 策略） |
| **`frontend-component`** | 技术型 | 开发推理中枢 | 组件开发模式、状态管理、渲染性能 |
| **`deploy-check`** | 技术型 | 开发推理中枢 | 部署前的技术检查清单（依赖完整性、健康检查） |
| **`architecture-review`** | 技术型 | 开发推理中枢 | 架构评审需推理模块边界、技术债务、扩展性 |
| **`code-review`** | 技术型 | 开发推理中枢 | 代码评审需技术判断（性能、安全、规范） |
| **`trae-local-model-setup`** | 技术型 | 开发推理中枢 | 本地模型配置属于基础设施技术决策 |
| **`case-retriever`** | 业务型 | 方案团队 | "检索什么案例"影响设计决策方向，需业务判断 |
| **`requirements-analyst`** | 业务型 | 方案团队 | PRD 输出、需求理解需业务判断和用户视角 |
| **`solution-planning`** | 业务型 | 方案团队 | 方案规划是方案团队核心职责 |
| **`feasibility-assessment`** | 业务型 | 方案团队 | 可行性评估依赖业务理解（成本、风险、ROI） |
| **`case-collector`** | 业务型 | 方案团队 | "采集哪些案例值得记录"需业务价值判断 |
| **`cost-tracker`** | 业务型 | 方案团队 | 成本策略（预算分配、告警阈值）需业务考量 |
| **`error-guard`** | 业务型 | 方案团队 | 错误模式识别需经验判断和优先级决策 |
| **`review-reporter`** | 业务型 | 方案团队 | 复盘报告依赖业务视角和项目全局理解 |
| **`memory-handover-writer`** | 业务型 | 方案团队 | 交接记录需理解业务上下文和项目历史 |
| **`deploy-sop`** | 混合型 | 双方协作 | 流程化部署执行由推理中枢负责，部署策略决策（回滚策略、灰度比例）由方案团队负责 |
| **`dev-scribe`** | 混合型 | 双方协作 | 技术记录（路由决策、模型性能）由推理中枢负责，采集策略（什么值得记、什么优先级高）由方案团队负责 |

> **注**：此矩阵将同步更新到 `project_rules.md` 技能体系表的相关 Owner 说明中。

---

## 2. 完整开发 SOP 阶段体系

传统开发 SOP 分为"需求→开发→测试→部署"四阶段。新体系在此基础上扩展了 Phase 0（需求研讨）和 Phase 3（复盘沉淀），并在 Phase 1 中区分了"有经验开发"和"技术攻关开发"。

```
                           ┌──────────────────────────────────┐
                           │  Phase 0: 需求研讨阶段             │
                           │  [方案团队主导]                    │
                           │  产出: 需求契约 + Skill 覆盖矩阵   │
                           │       + 任务分解 + 模式路由决策    │
                           └────────────┬─────────────────────┘
                                        │
                      ┌─────────────────┼─────────────────┐
                      ▼                                     ▼
         ┌───────────────────────┐         ┌───────────────────────┐
         │  Phase 1a: 有经验开发  │         │  Phase 1b: 技术攻关    │
         │  (L1/L2 - 案例充足)    │         │  (L3/L4 - 未知领域)    │
         │                       │         │                       │
         │ 推理中枢执行已有 Skill  │         │ 推理中枢做技术攻关      │
         │ 方案团队提供案例参考    │         │ 方案团队做需求锚定+验证 │
         └───────────┬───────────┘         └───────────┬───────────┘
                     │                                 │
                     └─────────────────┬─────────────────┘
                                       ▼
                         ┌──────────────────────────┐
                         │  Phase 2: 验证阶段          │
                         │                           │
                         │ QA 执行测试 Skill          │
                         │ 方案团队执行体验验证        │
                         └───────────┬──────────────┘
                                     ▼
                         ┌──────────────────────────┐
                         │  Phase 3: 复盘沉淀阶段      │
                         │                           │
                         │ 方案团队主导复盘            │
                         │ 推理中枢提供技术指标        │
                         │ 案例沉淀 → Obsidian 归档   │
                         └──────────────────────────┘
```

### 各阶段职责说明

#### Phase 0: 需求研讨阶段（NEW — design-research SOP）

> **这是传统 SOP 体系未覆盖的阶段**。在已有案例检索之前，先做需求锚定。

**主导方**：方案团队（solution-consultant）
**参与方**：用户（需求提出者）、PM（产品经理）
**产出物**：
- RequirementContract（需求契约）— 用户原始输入不可改写
- Skill 覆盖矩阵 — 标识本需求涉及哪些 Skill
- 任务分解 — 细化到可执行的 User Story
- 模式路由决策 — 走 L1/L2（案例驱动）还是 L3/L4（技术攻关）

**关键约束**：Phase 0 完成前，**禁止 case-retriever 介入**，防止设计锚定效应（详见 [decisions.md D-V2-001](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/.trae/memory/decisions.md) §2）。

#### Phase 1a: 有经验/有案例的开发（L1/L2）

**适用条件**：需求明确、案例库中有 >= 3 个相似成功案例、技术方案成熟。

**执行流程**：
1. 方案团队从案件库检索相似案例（case-retriever），输出参考摘要
2. 推理中枢（ai-engineering-consultant）根据参考摘要 + 需求契约，执行对应的技术 Skill
3. 推理中枢在每个 User Story 完成时触发 MidDevVerificationGate（中程验证门）
4. 方案团队对交付物做业务视角验证

**典型场景**：新增一个 REST API 路由、添加数据库字段、修改前端组件样式。

#### Phase 1b: 需技术攻关的开发（L3/L4）

**适用条件**：需求存在不确定性、技术方案未经验证、案例库中相似案例不足 3 个。

**执行流程**：
1. 方案团队锚定需求边界（exploratory-dev SOP）
2. 推理中枢做技术调研和方案设计（禁用案例检索防止锚定）
3. 推理中枢产出 ExploratoryValidator 报告
4. 方案团队验证是否满足需求契约
5. 方案团队决定是继续深入、调整方向还是终止

**典型场景**：引入新数据库技术、设计多 Agent 协作架构、搭建复杂缓存体系。

> 对应探索型开发 SOP 模板：`backend/sop/templates/exploratory-dev.yaml`

#### Phase 2: 验证阶段

**主导方**：QA 团队（qa-engineer）+ 方案团队（solution-consultant）

| 验证类型 | 执行方 | Skill | 触发时机 |
|---------|:------:|-------|:--------:|
| 单元测试 | QA | `write-tests` | 每个 User Story 完成 |
| 集成测试 | QA | `playwright-cli` | 功能模块完成 |
| 代码审查 | QA | `TRAE-code-review` | 合并请求前 |
| 体验验证 | 方案团队 | `exploratory-validator`（待建） | 阶段完成 |
| 偏离检测 | 方案团队 | `DeviationDetector` | Sprint 结束 |

#### Phase 3: 复盘沉淀阶段

**主导方**：方案团队（writing-expert）
**参与方**：推理中枢（提供技术指标数据）

**产出物**：
- 复盘报告（review-reporter）— Three-Part 结构
- 交接记录（memory-handover-writer）— handover.md 增量
- 案例入库（case-collector）— verified 状态
- 技术债务更新（tech-debt.md）— QA 负责
- Obsidian 归档 — 可复用资产写入知识库

---

## 3. SOP-Skill-Phase 映射表

| Phase | SOP | 主 Skill 链 | 主负责团队 | 辅负责团队 |
|:-----:|-----|-------------|:----------:|:----------:|
| 0 | **design-research**（NEW） | `requirements-analyst` → `solution-planning` | 方案团队 | — |
| 0 | ...完成后转 Phase 1 | `case-retriever`（reference_only） | — | — |
| 1a | **new-feature** | `backend-dev-sop` / `frontend-component` / `db-migration` | 推理中枢 | 方案团队（案例参考） |
| 1b | **exploratory-dev** | `backend-dev-sop` → `write-tests` | 推理中枢 | 方案团队（需求锚定） |
| 2 | **验证** | `write-tests` → `playwright-cli` → `case-verifier` | QA | 方案团队（体验验证） |
| 2 | ...代码审查 | `TRAE-code-review` / `TRAE-security-review` | QA | 推理中枢（设计审查） |
| 3 | **复盘** | `review-reporter` → `memory-handover-writer` | 方案团队 | 推理中枢（技术指标） |
| 3 | ...案例沉淀 | `case-collector`（auto） → `case-verifier` | 方案团队 | — |

### Phase 间转换条件

| 转换 | 条件 | 动作 |
|:----:|------|------|
| Phase 0 → 1a | 需求契约确认 + 案例库>=3个相似 | 开启 case-retriever，进入案例驱动开发 |
| Phase 0 → 1b | 需求不确定性高 + 案例<3个 | 执行 exploratory-dev SOP，关闭案例检索 |
| Phase 1a → 2 | 所有 User Story 完成 + 中程验证通过 | QA 执行测试 Skill |
| Phase 1b → 2 | 探索型验证通过 + 方案团队确认 | 切回标准验证流程 |
| Phase 2 → 3 | 代码审查通过 + 集成测试通过 | 方案团队启动复盘 |

---

## 4. 当前缺失 Skill 清单

基于现有 Skill 体系（见 `project_rules.md` §技能体系）和分工体系的需求，识别出以下缺口：

### P0 — 必须立即新建

| 缺失 Skill | 类型 | 负责团队 | 理由 |
|-----------|:----:|:--------:|------|
| **`design-research`**（需求研讨 SOP） | 业务型 | 方案团队 | Phase 0 的核心 SOP，当前无标准化需求研讨流程。需要输出 RequirementContract 和模式路由决策。详见 [decisions.md D-V2-001](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/.trae/memory/decisions.md) |
| **`exploratory-validator`**（探索型验证器） | 业务型 | 方案团队 | Phase 1b → Phase 2 转换必须的体验验证 Skill，当前只有 MidDevVerificationGate（技术验证），缺少用户视角验证 |

### P1 — 可在一周内建设

| 缺失 Skill | 类型 | 负责团队 | 理由 |
|-----------|:----:|:--------:|------|
| **`generic-task`**（通用任务兜底） | 混合型 | 全部 Agent | 三层级联架构的 Layer 2 兜底 Skill，当前标注为"引用中枢仓库"但尚未确认可用。如果中枢仓库不存在，需自建 |

### P2 — 记录在 tech-debt.md 中

| 缺失 Skill | 类型 | 负责团队 | 备注 |
|-----------|:----:|:--------:|:----:|
| **`integration-test`**（全链路集成测试） | 技术型 | 推理中枢 | 已在 project_rules.md 列出待建 |
| **`project-code-review`**（项目定制化代码审查） | 技术型 | 推理中枢 | 已在 project_rules.md 列出待建 |
| **`pattern-miner`**（模式挖掘器） | 技术型 | 推理中枢 | 等待 >=100 条案例数据后自动触发 |
| **`requirement-extractor`**（ContractExtractor） | 业务型 | 方案团队 | 需要先完成 RequirementContract 数据模型设计（计划 Sprint 14） |

---

## 5. 案例沉淀与复盘机制

### 当前完整链路

```
                case-collector（采集）
                      │
                      ▼
                  scribe.db（SQLite 存储）
                      │
                      ▼
                case-verifier（验证）
                      │
                   verified?
                      │
                ┌─────┴─────┐
                ▼            ▼
            已验证案例      draft 状态
                │            (标记待清理)
                ▼
        ┌───────┴───────┐
        ▼                ▼
   review-reporter    case-retriever
        │                 │
        ▼                 ▼
   复盘报告 → handover   FTS5 搜索
        │
        ▼
   handover.md（增量写入）
        │
        ▼
   handover-archive/（超 500 行自动归档）
```

### 各环节责任划分

| 环节 | Skill | 执行 Agent | 在分工体系中的归属 |
|------|-------|:----------:|:-----------------:|
| 采集 | `case-collector` | 方案团队（writing-expert） | 业务型 — "采集什么案例"需业务价值判断 |
| 验证 | `case-verifier` | QA（qa-engineer） | 业务型 — 质量判断需业务视角 |
| 检索 | `case-retriever` | 方案团队（solution-consultant） | 业务型 — "检索什么参考"影响设计方向 |
| 复盘 | `review-reporter` | 方案团队（writing-expert） | 业务型 — 复盘视角需要项目全局理解 |
| 交接 | `memory-handover-writer` | 方案团队（writing-expert） | 业务型 — 交接记录需业务上下文 |
| 技术指标 | — | 推理中枢（ai-engineering-consultant） | 技术型 — 提供路由性能、模型质量等量化数据 |

### Obsidian 归档机制

当前**缺少**自动归档到 Obsidian 知识库的机制。案例沉淀到 scribe.db 后就终止了，未与 `D:\001ob\个人\` 知识库打通。

#### 补充方案：Obsidian 归档管线

建议在 Phase 3（复盘沉淀阶段）末尾增加以下步骤：

```
review-reporter 产出复盘报告
        │
        ▼
writing-expert 判断是否可复用
        │
        ├─ 是 → 归档到 Obsidian
        │      ├─ Skill 模板 → #提示词 / #Skill模板
        │      ├─ 架构决策  → #可复用 / #踩坑
        │      └─ 复盘摘要  → #可复用
        │
        └─ 否 → 仅留在 scribe.db（draft）
                标记 next_review_date
```

**具体机制**：

| 归档类型 | 触发条件 | Obsidian 标签 | 负责 Agent |
|---------|---------|:-------------:|:----------:|
| Skill 模板归档 | 新 Skill 创建 / 迭代 | `#提示词` `#Skill模板` | writing-expert |
| 架构决策归档 | ADR 标记为 accepted | `#可复用` `#ADR` | writing-expert |
| 踩坑经验归档 | error-guard 检测到模式重复（>=2次） | `#踩坑` | writing-expert |
| 复盘摘要归档 | 每 Sprint 复盘完成 | `#可复用` | writing-expert |
| 案例摘要归档 | case-verifier 验证通过 AND 高价值标记 | `#可复用` | writing-expert |

**归档接口**：复用 `obsidian-km` Skill（中枢仓库提供），writing-expert 通过该 Skill 写入 Obsidian 笔记。

**归档频率**：
- 实时归档：Skill 模板、架构决策（高价值，当天归档）
- 批次归档：案例摘要、复盘摘要（Sprint 结束时批量归档）
- 惰性归档：踩坑经验（累积到 3 条触发一次归档）

---

## 附录 A：分工原则 FAQ

### Q1: 为什么 `case-retriever` 归方案团队而不归推理中枢？

`case-retriever` 虽然后端是技术实现（FTS5 搜索），但它的**调用决策**是业务判断："当前需求下检索什么类型的案例？权重如何分配？" 方案团队应该在 Phase 0 就决定案例检索策略（开启/关闭/reference_only），推理中枢只负责执行检索调用。

### Q2: 混合型 Skill 如何实操？

以 `deploy-sop` 为例：
- 推理中枢负责流程化执行：检查依赖、运行健康检查、执行部署命令
- 方案团队负责策略决策：回滚策略（全量/灰度）、部署窗口（何时停机影响最小）、告警阈值
- 协作方式：方案团队提前在 Phase 0 产出部署策略文档，推理中枢在部署时依策略执行

### Q3: 同一 Agent 在不同阶段归属不同团队会混乱吗？

Agent 本身不切换归属。`case-collector`、`review-reporter`、`memory-handover-writer` 在 `project_rules.md` 中仍归 `writing-expert`（方案团队）。新体系只改变 Skill 的**类型归属**（谁推理、谁决策），不改变 Agent 的执行归属。

---

## 附录 B：与现有架构的关系

### 三层级联架构的关系

本分工矩阵是三层级联架构（[architecture.md §三层级联架构](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/.trae/memory/architecture.md)）的 **Layer 2（Skill 全覆盖）** 的细化：

- Layer 1（Agent 强制调度）决定"谁来做"
- **Layer 2（Skill 全覆盖）决定"用什么 Skill 做"** — 本矩阵属于这里
- Layer 3（SOP 真空兜底）决定"没有 Skill 时怎么办"

### 与 project_rules.md 的关系

本设计稿将同步更新到 `project_rules.md` 中：
1. 新增"Skill 分工矩阵"章节（替代现有技能体系表的 @owner 分组）
2. 新增"开发 SOP 阶段"说明（补充 Phase 0 和 Phase 3 描述）
3. 更新缺失 Skill 清单
4. 补充 Obsidian 归档机制

### 变更记录

| 版本 | 日期 | 变更内容 | 作者 |
|:----:|:----:|----------|:----:|
| v0.1 | 2026-06-02 | 初稿，基于 2026-06-01 对话决策 D-003 | writing-expert |
