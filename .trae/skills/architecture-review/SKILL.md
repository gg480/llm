---
name: architecture-review
description: |
  架构评审与ADR撰写。对新增/变更的架构设计进行结构化评审，
  确保架构一致性、模块边界清洁、技术债务可控，
  并将评审结论固化为 ADR（Architecture Decision Record）。
  @owner: architect
  @monitor_point: architecture_deviation, decision_completeness
dependencies:
  skills:
    - code-review
    - api-design
  memory:
    - architecture.md
    - decisions.md
    - tech-debt.md
---

# 架构评审与 ADR 撰写 — Architecture Review

## 任务目标

- 对新增/变更的架构设计进行结构化评审
- 确保架构一致性、模块边界清洁、技术债务可控
- 将评审结论固化为 ADR 写入 decisions.md
- 输出评审报告供 qa-engineer 消费

与 `code-review` 的关系：`architecture-review` 关注模块级/系统级的架构设计决策，`code-review` 关注代码级实现质量。两者形成"架构层 → 代码层"的两级评审防线。

## 触发条件

| 场景 | 调用 | 说明 |
|------|:----:|------|
| 新模块创建/删除 | 是 | 任何新增 backend/ 目录下的模块 |
| 目录结构变更 | 是 | 文件归属权变更或新文件落地 |
| API 接口定义完成 | 是 | `api-contracts.md` 更新后 |
| 普通代码提交 | 否 | 应使用 `code-review` |
| 前端组件变更 | 否 | 应使用 `frontend-component` |
| Sprint 规划阶段 | 是 | 检查新模块是否产出 architecture.md 更新 |
| `architecture.md` 变更 | 是 | 强制触发评审，确保变更被记录 |

## ⚠️ SOP 步骤（不可跳过）

```
Step 1: 范围界定
    ├─ 读取变更文件列表
    ├─ 确定评审范围（模块级 / 接口级 / 依赖级）
    └─ 检查 architecture.md 是否有对应当前变更的记录
    ↓

Step 2: 架构一致性检查
    ├─ 模块边界检查：新模块是否与现有模块职责重叠？
    ├─ 依赖方向检查：是否违反 "backend/ 不依赖 frontend/" 原则？
    ├─ 数据流检查：新增 API 端点是否遵循现有 API 设计风格？
    └─ [HUMAN-REVIEW] 当 2 项以上检查出现冲突时暂停输出

    [HUMAN-REVIEW 点说明]:
    - 当架构检查发现 2 项以上冲突 → 输出冲突分析报告，由人工决策
    - 单项冲突 → 直接输出整改建议，无需人工介入
    ↓

Step 3: 技术债务评估
    ├─ 估算变更引入的技术债务（复杂度增量 / 耦合度 / 测试覆盖缺口）
    ├─ 记录到 tech-debt.md（债务描述 + 估算偿还工时）
    └─ 债务 >= 8 工时标记为 P0，建议另开 Sprint 处理
    ↓

Step 4: ADR 撰写
    ├─ 检查是否需要新 ADR（新模块 / 删除模块 / 引入新依赖 / API 范式变更）
    ├─ 是 → 按 decisions.md ADR 模板撰写（背景 / 决策 / 理由 / 影响 / 替代方案）
    ├─ 否 → 记录 "无新 ADR 必要" 及理由
    └─ 写入 decisions.md
    ↓

Step 5: 评审报告输出
    ├─ 汇总步骤 1-4 结果
    ├─ 标注 [BLOCK] 或 [ACCEPT]
    └─ 输出到 code-review 的输入格式（供 qa-engineer 消费）
```

## 输入输出规范

```typescript
// 输入
interface ArchitectureReviewInput {
  changeFiles: string[];               // 变更文件列表
  changeType: 'new_module' | 'delete_module' | 'api_change' | 'dependency_change' | 'refactor' | 'other';
  architectureMd: string;              // 当前 architecture.md 内容
  decisionsMd: string;                 // 当前 decisions.md 内容
  techDebtMd: string;                  // 当前 tech-debt.md 内容
}

// 输出
interface ArchitectureReviewOutput {
  verdict: 'ACCEPT' | 'BLOCK' | 'CONDITIONAL_ACCEPT';
  conflicts: Conflict[];               // 发现的架构冲突
  techDebtDelta: TechDebtDelta;        // 技术债务增量
  adrEntries: ADREntry[];              // 需写入 decisions.md 的 ADR
  reviewReport: string;                // 人类可读的评审报告
  blocksCodeReview: boolean;           // true 时阻塞后续 code-review
}

interface Conflict {
  level: 'ERROR' | 'WARNING' | 'INFO';
  rule: string;                        // 违反的架构规则
  description: string;                 // 冲突描述
  suggestion: string;                  // 建议修复方案
}

interface TechDebtDelta {
  estimatedHours: number;              // 估算偿还工时
  complexityDelta: number;             // 复杂度增量（1-5）
  couplingDelta: string;               // 耦合度标记（new / cut / unchanged）
  testGapDescription: string;          // 测试覆盖缺口描述
}

interface ADREntry {
  title: string;
  status: 'proposed' | 'accepted' | 'deprecated';
  context: string;
  decision: string;
  alternatives: string[];
  impact: string;
}
```

## 与 team-sop 调度序列的衔接点

| 调度阶段 | 衔接方式 |
|---------|---------|
| architect 的 Layer-2 Skill 链 | `architecture-review` 作为 `api-design` 的下游 Skill，`code-review` 的上游 |
| 新模块创建流程 | SOP `new-feature.yaml` 中 Step "架构设计" → 自动触发 `architecture-review` |
| Sprint 规划 | PM 分配新模块任务时，同时标记"需架构评审" |
| `architecture.md` 变更 | 任意 Agent 修改 architecture.md 后，须调用 `architecture-review` 验证变更完整性 |

## 验收标准

- [ ] 架构评审后 architecture.md 内容与变更文件一致
- [ ] 新模块必须有对应的 ADR 条目写入 decisions.md
- [ ] 技术债务评估写入 tech-debt.md，估算工时精确到 1h
- [ ] `[BLOCK]` 时 code-review 自动跳过（不浪费 QA 时间）
- [ ] 变更前后架构快照对比可回溯
