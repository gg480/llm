---
name: requirements-analyst
description: |
  需求分析/PRD。将用户模糊的描述转化为结构化的 PRD，
  包含功能列表、验收标准、非功能需求、约束条件。
  自动检测需求清晰度，生成任务拆解。
  @owner: pm
  @monitor_point: requirement_fidelity
dependencies:
  skills:
    - task-breakdown
  memory:
    - current-sprint.md
  config:
    - docs/ (PRD 输出目录)
---

# 需求分析/PRD — Requirements Analyst

## 任务目标

- 将用户模糊的描述转化为结构化的 PRD
- 自动检测需求清晰度（红/黄/绿）
- 验收标准使用 Given-When-Then 格式
- 任务拆解写入 current-sprint.md

与 pm 角色的关系：`pm` 是 Agent 角色，`requirements-analyst` 是该角色的核心 Skill。pm 在接到需求分析任务时调用此 Skill。

## 触发条件

| 场景 | 调用 | 说明 |
|------|:----:|------|
| 用户提出新功能想法 | 是 | 核心场景 |
| 用户描述模糊（"我想要个 XX"） | 是 | 自动触发澄清+结构化 |
| 已有 PRD 但需细化 | 是 | 补充非功能需求和约束 |
| Bug 报告 | 否 | 走 Bug fix 流程 |
| 技术方案讨论 | 否 | 走 architecture-review |
| Sprint 复盘 | 否 | 走 review-reporter |

## ⚠️ SOP 步骤（不可跳过）

```
Step 1: 需求澄清
    ├─ 读取用户的原始输入（保留原文，不得改写）
    ├─ 自动检测需求清晰度：
    │   ├─ 功能边界明确？→ 绿色（可进入 PRD）
    │   ├─ 功能模糊但意图可推断？→ 黄色（需人工确认推断）
    │   └─ 完全模糊？→ 红色（输出澄清问题列表）
    └─ [HUMAN-REVIEW] 红色清晰度 → 输出 3-5 个澄清问题，请求用户补充

    [HUMAN-REVIEW 点说明]:
    - 清晰度红色（完全模糊）→ 必须输出澄清问题，等待人工回复
    - 清晰度黄色（可推断）→ 推断结论标记为"待验证"，直接写 PRD 草案
    ↓

Step 2: 结构化 PRD
    ├─ 按标准模板输出 PRD：
    │   ├─ 1. 项目背景（用户原始描述作为 Problem Statement）
    │   ├─ 2. 目标用户（谁用，什么场景）
    │   ├─ 3. 功能列表（Feature List，区分 P0 / P1 / P2）
    │   ├─ 4. 验收标准（Acceptance Criteria，Given-When-Then 格式）
    │   ├─ 5. 非功能需求（NFR: 性能 / 安全 / 可用性）
    │   ├─ 6. 约束条件（技术栈 / 时间 / 预算）
    │   └─ 7. 排除项（Non-Goals，明确不做的事）
    └─ 写入 sprint 规划或 PRD 文档

    [一致性检查]: PRD 中的功能列表是否都能追溯到原始描述中的对应语句？
    - 是 → 可发布
    - 否 → 标记 "[NOT_TRACEABLE]" 并补充说明
    ↓

Step 3: 任务拆解
    ├─ 将功能列表拆解为可执行的任务
    ├─ 标注依赖关系（A 完成后 B 才能开始）
    ├─ 标注负责人（@Architect / @Backend / @Frontend / @QA）
    └─ 输出到 current-sprint.md 的任务表格式
    ↓

Step 4: 评审移交
    ├─ 输出 PRD 到 docs/ 目录（按功能命名）
    ├─ 通知 @Architect 进行架构评审
    └─ 更新 handover.md
```

## 输入输出规范

```typescript
// 输入
interface RequirementsAnalystInput {
  userInput: string;                   // 用户原始描述（不可改写）
  contextHints?: {
    existingProjectType?: string;      // 已有项目类型（web / cli / api）
    targetTechStack?: string[];
    deadline?: string;
    budget?: string;
  };
}

// 输出
interface RequirementsAnalystOutput {
  clarityLevel: 'red' | 'yellow' | 'green';
  clarificationQuestions?: string[];   // 红色清晰度时必填
  prd: StructuredPRD;
  acceptanceCriteria: AcceptanceCriterion[];
  nonFunctionalRequirements: NFR[];
  constraints: Constraint[];
  nonGoals: NonGoal[];
  taskBreakdown: Task[];
}

interface StructuredPRD {
  problemStatement: string;            // 与 userInput 一致
  targetUsers: string[];
  featureList: Feature[];
  traceabilityMap: Map<string, string>;  // feature → original text
}

interface Feature {
  id: string;
  name: string;
  priority: 'P0' | 'P1' | 'P2';
  description: string;
  traceableToOriginal: boolean;        // 是否可追溯到原始需求
}

interface AcceptanceCriterion {
  id: string;
  given: string;
  when: string;
  then: string;
}

interface Task {
  id: string;
  name: string;
  assignee: string;
  dependsOn: string[];
  estimatedHours: number;
}
```

## 与 team-sop 调度序列的衔接点

| 调度阶段 | 衔接方式 |
|---------|---------|
| pm 的 Layer-2 Skill 链 | `requirements-analyst` 作为 pm 主 Skill |
| SOP 需求阶段 | 用户提出需求 → `requirements-analyst` 产出 PRD → 通知 @Architect |
| 任务分配 | PRD 的 taskBreakdown 直接写入 current-sprint.md |
| 三层级联 | 连续 3 次同类型需求模糊 → 触发 vacuum-discovery 生成新需求模板 |

## 验收标准

- [ ] PRD 中的每个功能都能追溯到用户原始描述
- [ ] 清晰度红色时必输出澄清问题
- [ ] 验收标准使用 Given-When-Then 格式
- [ ] 排除项（Non-Goals）至少列出 3 项
- [ ] 任务拆解的依赖关系无循环依赖
