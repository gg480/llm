---
name: review-reporter
description: |
  复盘报告生成器。Sprint 结束时的自动复盘工具。
  聚合 Sprint 期间的开发数据（案例统计、测试结果、
  技术债务变化、架构变更、成本数据），生成结构化的复盘报告。
  @owner: writing-expert
  @monitor_point: handover_growth, skill_success_rate, memory_weight_decay
dependencies:
  skills:
    - memory-handover-writer
    - dev-scribe
    - cost-tracker
    - error-guard
  memory:
    - handover.md
    - tech-debt.md
    - context-weights.yaml
  database:
    - cases 表（SQLite FTS5）
---

# 复盘报告生成器 — Review Reporter

## 任务目标

- Sprint 结束时自动聚合开发数据生成结构化复盘报告
- 5 维度健康评分（代码质量 / 案例质量 / 成本效率 / 需求吻合度 / 流程合规）
- 环比趋势分析，恶化 > 20% 自动标记 [ATTENTION]
- 改进建议生成，辅助团队持续优化

与 `memory-handover-writer` 的关系：`memory-handover-writer` 负责**每项任务完成后的即时交接记录**（微观层面），`review-reporter` 负责**Sprint 结束时的全局复盘报告**（宏观层面）。`review-reporter` 复用 `memory-handover-writer` 的交接条目作为复盘数据源之一。

## 触发条件

| 场景 | 调用 | 说明 |
|------|:----:|------|
| Sprint 结束 | 是 | 核心场景 |
| 用户主动请求复盘 | 是 | 通过 CLI 或 Dashboard |
| 月度/季度回顾 | 是 | 聚合多个 Sprint 数据 |
| Sprint 中途 | 否 | 数据不完整，无意义 |
| 单个任务完成 | 否 | 应使用 memory-handover-writer |

## ⚠️ SOP 步骤（不可跳过）

```
Step 1: 数据聚合
    ├─ 从 handover.md 读取本 Sprint 的所有交接条目
    ├─ 从 dev-scribe 读取本 Sprint 的案例统计
    │   ├─ 总调用次数 / 成功次数 / 失败次数
    │   ├─ 各模型调用分布
    │   └─ 平均 quality_score + 标准差
    ├─ 从 cost-tracker 读取本 Sprint 的成本数据
    │   ├─ 总费用 / 各 Provider 占比 / 省钱金额
    │   └─ 月度预算使用率
    ├─ 从 error-guard 读取本 Sprint 的决策记录
    │   ├─ 验证通过率 / 未验证假设数
    │   └─ 最高预警级别
    ├─ 从 tech-debt.md 读取技术债务变化
    └─ 从测试结果读取测试覆盖率变化
    ↓

Step 2: 趋势分析
    ├─ 环比上 Sprint：
    │   ├─ 案例质量提升/下降
    │   ├─ 成本变化
    │   ├─ 测试通过率变化
    │   ├─ 技术债务增减（+5h / -3h）
    │   └─ 架构偏离度趋势
    └─ [HUMAN-REVIEW] 任何指标环比恶化 > 20% → 标记为 [ATTENTION]

    [HUMAN-REVIEW 点说明]:
    - 环比恶化 > 20% 的指标标记为 [ATTENTION]，输出详细数据分析
    - 连续 2 个 Sprint 恶化的指标自动生成改进建议
    ↓

Step 3: 健康评分
    ├─ 基于 error-guard 和 data aggregator 计算 5 维度评分：
    │   ├─ 代码质量（测试通过率 + 代码规范检查）
    │   ├─ 案例质量（平均 quality_score + verified 率）
    │   ├─ 成本效率（cost per 1K tokens + 本地模型占比）
    │   ├─ 需求吻合度（requirement_fidelity 平均值）
    │   └─ 流程合规（SOP 执行率 + skill 成功率）
    └─ 输出雷达图数据（供 Dashboard 渲染）
    ↓

Step 4: 改进建议生成
    ├─ 基于健康评分 < 70 的维度自动生成改进建议
    ├─ 基于 error-guard 的未验证假设生成风险提示
    ├─ 基于 skill_success_rate < 80% 的 Skill 标记迭代建议
    └─ 更新 tech-debt.md 中本 Sprint 新增的技术债务
    ↓

Step 5: 报告输出
    ├─ 写入 docs/reports/ 目录（按 sprint 命名）
    ├─ 关键指标写入 handover.md 顶部摘要
    ├─ 更新 context-weights.yaml（如有新增 memory 文件）
    └─ [HUMAN-REVIEW] 完整复盘报告输出后，建议 PM 人工确认

    [HUMAN-REVIEW 点说明]:
    - 复盘报告生成后建议 PM 人工确认
    - 改进建议中涉及 Skill 废弃的（连续 2 Sprint < 60%），必须人工决策
```

## 输入输出规范

```typescript
// 输入
interface ReviewReporterInput {
  sprintId: string;                    // 如 "Sprint-15"
  sprintStartDate: string;
  sprintEndDate: string;
  previousSprintId?: string;           // 用于环比
}

// 输出
interface ReviewReporterOutput {
  sprintSummary: {
    tasksCompleted: number;
    tasksTotal: number;
    completionRate: number;            // 0.0-1.0
    linesOfCodeChanged: number;
    filesChanged: number;
  };
  metrics: {
    callVolume: number;
    successRate: number;
    avgQualityScore: number;
    totalCost: number;
    localModelRatio: number;           // 本地调用占比
    budgetUsage: number;               // 0.0-1.0
    techDebtDelta: number;             // +5 表示新增 5 小时
    testPassRate: number;
    verificationRate: number;          // error-guard 假设验证率
    requirementFidelity: number;       // 需求吻合度
  };
  trendAnalysis: {
    metrics: string[];                 // 恶化 > 20% 的指标名
    improvements: string[];            // 改善 > 20% 的指标名
  };
  healthScores: {
    codeQuality: number;
    caseQuality: number;
    costEfficiency: number;
    requirementFidelity: number;
    processCompliance: number;
  };
  recommendations: {
    dimension: string;
    currentScore: number;
    suggestion: string;
    priority: 'P0' | 'P1' | 'P2';
  }[];
  reportPath: string;                  // docs/reports/sprint-15.md
}
```

## 与 team-sop 调度序列的衔接点

| 调度阶段 | 衔接方式 |
|---------|---------|
| writing-expert 的 Layer-2 Skill 链 | `review-reporter` 作为 writing-expert 的复盘 Skill，与 `memory-handover-writer` 互补 |
| Sprint 结束阶段 | QA 全链路验证完成后自动触发 |
| PM 规划下个 Sprint | 复盘报告的改进建议作为下个 Sprint 的输入 |
| 三阈值触发 | 复盘报告中评估每个 Skill 成功率，触发 Skill 迭代/废弃流程 |

## 验收标准

- [ ] 复盘报告包含所有 5 个维度的健康评分
- [ ] 环比数据准确（与上 Sprint 对比）
- [ ] 恶化 > 20% 的指标自动标记 [ATTENTION]
- [ ] 改进建议至少覆盖评分 < 70 的维度
- [ ] 报告写入 docs/reports/ 目录
- [ ] 关键指标更新到 handover.md 顶部摘要
