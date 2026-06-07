# Sprint 15 — 6个待建 Skill 内容框架设计

**设计者**：系统架构师
**日期**：2026-06-01
**状态**：设计草稿（待 `@skill-creator` 转为正式 SKILL.md）
**范围**：T-1501（`architecture-review` / `backend-dev-sop` / `deploy-sop` / `requirements-analyst` / `case-verifier` / `review-reporter`）

---

## 设计原则

1. **格式对齐** — 每个 Skill 的 SKILL.md 产出格式严格对齐 `.trae/skills/` 中已有 Skill（YAML frontmatter / 定位 / 触发条件 / SOP / 输入输出 / 验收标准）
2. **联动声明** — 每个 Skill 必须声明其依赖/联动的其他 Skill 和能力
3. **HUMAN-REVIEW 显式标记** — 需要人工确认的步骤用 `[HUMAN-REVIEW]` 标注
4. **与 team-sop 调度序列衔接** — 每个 Skill 最后声明其在三层级联架构中的位置

---

## 1. architecture-review — 架构评审与 ADR 撰写

### 1.1 定位

系统架构师的核心 Skill。对新增/变更的架构设计进行结构化评审，确保架构一致性、模块边界清洁、技术债务可控，并将评审结论固化为 ADR（Architecture Decision Record）。

与 `code-review` 的关系：`architecture-review` 关注模块级/系统级的架构设计决策，`code-review` 关注代码级实现质量。两者形成"架构层→代码层"的两级评审防线。

### 1.2 触发条件

| 场景 | 调用 | 说明 |
|------|:----:|------|
| 新模块创建/删除 | 是 | 任何新增 backend/ 目录下的模块 |
| 目录结构变更 | 是 | 文件归属权变更或新文件落地 |
| API 接口定义完成 | 是 | `api-contracts.md` 更新后 |
| 普通代码提交 | 否 | 应使用 `code-review` |
| 前端组件变更 | 否 | 应使用 `frontend-component` |
| Sprint 规划阶段 | 是 | 检查新模块是否产出 architecture.md 更新 |
| `architecture.md` 变更 | 是 | 强制触发评审，确保变更被记录 |

### 1.3 SOP 步骤

```
Step 1: 范围界定
    ├─ 读取变更文件列表
    ├─ 确定评审范围（模块级/接口级/依赖级）
    └─ 检查 architecture.md 是否有对应当前变更的记录
    ↓

Step 2: 架构一致性检查
    ├─ 模块边界检查：新模块是否与现有模块职责重叠？
    ├─ 依赖方向检查：是否违反"backend/ 不依赖 frontend/" 原则？
    ├─ 数据流检查：新增 API 端点是否遵循现有 API 设计风格？
    └─ [HUMAN-REVIEW] 当 2 项以上检查出现冲突时暂停输出

    [HUMAN-REVIEW 点说明]:
    - 当架构检查发现 2 项以上冲突 → 输出冲突分析报告，由人工决策
    - 单项冲突 → 直接输出整改建议，无需人工介入
    ↓

Step 3: 技术债务评估
    ├─ 估算变更引入的技术债务（复杂度增量/耦合度/测试覆盖缺口）
    ├─ 记录到 tech-debt.md（债务描述 + 估算偿还工时）
    └─ 债务≥8 工时标记为 P0，建议另开 Sprint 处理
    ↓

Step 4: ADR 撰写
    ├─ 检查是否需要新 ADR（新模块/删除模块/引入新依赖/API 范式变更）
    ├─ 是 → 按 decisions.md ADR 模板撰写（背景/决策/理由/影响/替代方案）
    ├─ 否 → 记录"无新 ADR 必要" 及理由
    └─ 写入 decisions.md
    ↓

Step 5: 评审报告输出
    ├─ 汇总步骤 1-4 结果
    ├─ 标注 [BLOCK] 或 [ACCEPT]
    └─ 输出到 code-review 的输入格式（供 qa-engineer 消费）
```

### 1.4 输入输出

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
  couplingDelta: number;               // 耦合度标记（new/cut/unchanged）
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

### 1.5 与 team-sop 调度序列的衔接点

| 调度阶段 | 衔接方式 |
|---------|---------|
| architect 的 Layer-2 Skill 链 | `architecture-review` 作为 `api-design` 的下游 Skill，`code-review` 的上游 |
| 新模块创建流程 | SOP `new-feature.yaml` 中 Step "架构设计" → 自动触发 `architecture-review` |
| Sprint 规划 | PM 分配新模块任务时，同时标记"需架构评审" |
| `architecture.md` 变更 | 任意 Agent 修改 architecture.md 后，须调用 `architecture-review` 验证变更完整性 |

### 1.6 验收标准

- [ ] 架构评审后 architecture.md 内容与变更文件一致
- [ ] 新模块必须有对应的 ADR 条目写入 decisions.md
- [ ] 技术债务评估写入 tech-debt.md，估算工时精确到 1h
- [ ] `[BLOCK]` 时 code-review 自动跳过（不浪费 QA 时间）
- [ ] 变更前后架构快照对比可回溯

---

## 2. backend-dev-sop — 后端实现标准化流程

### 2.1 定位

后端开发的标准化 SOP。统一 backend-developer 在实现新功能、修改现有代码时的操作流程，保证所有后端变更都经过"设计→实现→迁移→测试→验证"五步闭环。

与 `dev-scribe` 的关系：`dev-scribe` 负责**记录每次 LLM 调用**（书记员旁路），`backend-dev-sop` 负责**规范开发过程本身**（给 backend-developer Agent 的 SOP）。两者是记录与规范的分工关系。

与 `db-migration` 的关系：`backend-dev-sop` 的 Step 3 中自动调用 `db-migration` 处理 schema 变更，不重复定义数据库操作。

### 2.2 触发条件

| 场景 | 调用 | 说明 |
|------|:----:|------|
| 新建 backend/ 下文件或修改 >50 行 | 是 | 任何后端代码变更 |
| 数据库 schema 变更 | 是 | 联动 `db-migration` |
| 新增 API 端点 | 是 | 必须先有 `api-contracts.md` 定义 |
| 修复 Bug | 是 | 需先写回归测试 |
| 修改注释/参数名/类型标注 < 10 行 | 否 | 直接提交 |
| 前端代码变更 | 否 | 应使用 `frontend-component` |
| 纯配置修改（config.yaml） | 否 | 直接提交 |

### 2.3 SOP 步骤

```
Step 1: 设计确认（设计先行）
    ├─ 读取 current-sprint.md 确认任务描述和验收标准
    ├─ 检查 api-contracts.md 是否有对应接口定义
    ├─ 没有接口定义 → 暂停，要求 @Architect 先完成 api-design
    └─ 确认数据流：输入 → 处理 → 输出

    [HUMAN-REVIEW 点说明]:
    - 当 api-contracts.md 与任务描述矛盾 → 暂停，输出矛盾分析
    ↓

Step 2: 实现（函数级规范）
    ├─ 检查是否涉及数据库操作
    │   ├─ 是 → 调用 db-migration skill，生成迁移文件
    │   └─ 否 → 跳过
    ├─ 遵守函数长度 ≤50 行（超过必须拆分）
    ├─ 遵守 async 函数必须 try/catch
    └─ 遵守变量/函数/类名使用英文，注释使用中文

    [自动化检查]: 每个提交前自动校验
    - 最大函数长度 ≤50 行
    - 无 TODO 注释（如有 → 转为 tech-debt 条目）
    - 无 `Any` 类型（仅限 TypeScript，Python 可放宽到 `Any` 但需加注释说明）
    ↓

Step 3: 测试
    ├─ 新建功能：至少 1 个单元测试 + 1 个集成测试
    ├─ 修复 Bug：先写回归测试 → 修复 → 验证通过
    ├─ 执行 `python -m pytest tests/ -x --tb=no -q`
    └─ 失败 > 0 → 阻断，修复后重试
    ↓

Step 4: 代码规范化
    ├─ 检查代码是否符合 fastapi_utils 等现有工具的用法
    ├─ 检查日志层级是否合理（info/debug/error）
    └─ 检查异常信息是否可读（对用户友好）
    ↓

Step 5: 产出记录
    ├─ 更新 handover.md（调用 memory-handover-writer）
    ├─ 确保 scribe 记录了这次开发的 LLM 调用
    └─ 确认验收标准全部满足
```

### 2.4 输入输出

```typescript
// 输入
interface BackendDevSopInput {
  taskId: string;                      // current-sprint.md 中的任务编号
  taskDescription: string;             // 任务描述
  taskType: 'new_feature' | 'bug_fix' | 'refactor' | 'db_change';
  acceptanceCriteria: string[];        // 验收标准列表
  involvesDb: boolean;                 // 是否涉及数据库变更
  apiContractDefined: boolean;         // api-contracts.md 是否有对应定义
}

// 输出
interface BackendDevSopOutput {
  stepResults: {
    designConfirmed: boolean;
    apiContractDefined: boolean;
    implementationFiles: string[];      // 新建/修改的文件列表
    dbMigrationGenerated: boolean;      // 是否生成了迁移文件
    dbMigrationFile?: string;           // 迁移文件路径
  };
  testResults: {
    passed: number;
    failed: number;
    skipped: number;
    newTests: number;                  // 新增测试数
  };
  validationResults: {
    maxFunctionLength: number;         // 最大函数长度
    hasTodo: boolean;
    hasAnyType: boolean;
    allChecksPassed: boolean;
  };
  handoverEntryWritten: boolean;
  allCriteriaMet: boolean;            // 验收标准全部满足
}
```

### 2.5 与 team-sop 调度序列的衔接点

| 调度阶段 | 衔接方式 |
|---------|---------|
| backend-developer 的 Layer-2 Skill 链 | `backend-dev-sop` 作为主入口，内嵌调用 `db-migration` 和 `write-tests` |
| SOP new-feature.yaml | 实现步骤中自动触发 `backend-dev-sop` |
| 任务分配时 | PM 在 current-sprint.md 标记 `involvesDb` 和 `apiContractRequired` |
| qa-engineer 验证 | `backend-dev-sop` 的输出直接作为 `case-verifier` 的输入 |

### 2.6 验收标准

- [ ] 每个后端实现都经过 5 步完整流程
- [ ] 数据库变更自动调用 db-migration
- [ ] api-contracts.md 缺失时暂停开发
- [ ] 函数长度 ≤50 行自动检查
- [ ] 新增功能的测试覆盖率 ≥60%
- [ ] Bug 修复先写回归测试

---

## 3. deploy-sop — 部署标准化

### 3.1 定位

部署交付的标准化流程。确保每次部署前经过完整的检查清单验证，包括环境配置一致性、依赖完整性、健康检查通过等。

与 `deploy-check` 的关系：`deploy-check` 是部署**前的检查**（静态检查清单），`deploy-sop` 是**全流程 SOP**（从触发到验证再到回滚）。`deploy-sop` 的 Step 4 中调用 `deploy-check` 进行前置检查，不重复定义检查项。

### 3.2 触发条件

| 场景 | 调用 | 说明 |
|------|:----:|------|
| 首次部署到新环境 | 是 | 全流程执行 |
| 版本发布（生产环境） | 是 | 全流程执行 |
| 配置变更后重新部署 | 是 | 跳过 Step 1/3 |
| 开发环境日常更新 | 否 | 直接 git pull + 重启 |
| 仅前端变更 | 否 | 跳过后端检查项 |

### 3.3 SOP 步骤

```
Step 1: 部署前准备
    ├─ 确认当前分支已合并到目标分支（main/release）
    ├─ 确认版本号已更新（backend/__init__.py 或 package.json）
    └─ 读取 deployment target 配置（dev/staging/prod）

    [HUMAN-REVIEW 点说明]:
    - 生产环境部署前 → 输出完整变更日志供人工审批
    - dev/staging → 自动执行，无需审批
    ↓

Step 2: 构建验证
    ├─ 后端：`python -m pytest tests/ -x --tb=no -q`（必须全通过）
    ├─ 前端：`cd frontend && pnpm build`（零 error）
    └─ 构建产物完整性检查（文件存在 + 非空）
    ↓

Step 3: 依赖检查
    ├─ Python 依赖：`pip list --format=freeze` 对比 requirements.txt
    ├─ Node 依赖：`cd frontend && pnpm audit` 检查安全漏洞
    └─ 新依赖引入确认：对比上次部署的依赖清单
    ↓

Step 4: 前置检查（调用 deploy-check）
    ├─ 环境变量检查（config.yaml / .env 必需的键是否存在）
    ├─ 端口可用性检查（9433 / 5173 / 5000）
    ├─ 磁盘空间检查（>= 500MB 可用）
    └─ 汇总检查结果 → FAIL 时阻断部署
    ↓

Step 5: 部署执行
    ├─ 停止旧服务 → 拉取最新代码 → 安装依赖 → 启动新服务
    ├─ 健康检查：GET /health 返回 200
    ├─ 如果健康检查失败 → 自动回滚到上一个稳定版本
    └─ 记录部署时间戳 + git commit hash 到 deploy-log
    ↓

Step 6: 部署后验证
    ├─ API 烟雾测试：调用关键端点确认正常
    ├─ 前端烟雾测试：访问主页确认加载
    ├─ 比较部署前后 metrics（响应时间 / 错误率）
    └─ [HUMAN-REVIEW] 烟雾测试失败 > 2 项时标记[DEPLOY_FAIL]，触发人工回滚决策

    [HUMAN-REVIEW 点说明]:
    - 部署后烟雾测试失败超过 2 项 → 输出详细报告供人工决策是否回滚
    - 1-2 项失败 → 记录到 tech-debt，继续运行
```

### 3.4 输入输出

```typescript
// 输入
interface DeploySopInput {
  environment: 'dev' | 'staging' | 'production';
  targetBranch: string;                // 部署分支
  versionTag: string;                  // 版本标签
  skipSteps?: ('prep' | 'build' | 'deps')[];  // 可跳过的步骤
  autoRollback: boolean;               // 是否自动回滚（默认 true）
}

// 输出
interface DeploySopOutput {
  preChecksPassed: boolean;
  buildPassed: boolean;
  dependencyCheckPassed: boolean;
  deployCheckResults: DeployCheckResult;  // from deploy-check
  deployTimestamp: string;
  commitHash: string;
  healthCheckPassed: boolean;
  smokeTestResults: {
    apis: { name: string; passed: boolean }[];
    frontend: { passed: boolean; error?: string };
  };
  deployed: boolean;
  rolledBack: boolean;                // 是否触发了回滚
  metricsBefore: Metrics;
  metricsAfter: Metrics;
}
```

### 3.5 与 team-sop 调度序列的衔接点

| 调度阶段 | 衔接方式 |
|---------|---------|
| devops-engineer 的 Layer-2 Skill 链 | `deploy-sop` 作为主 Skill，内嵌调用 `deploy-check` |
| 版本发布触发 | Git tag push 或 GitHub Release 创建时自动触发 |
| Sprint 结束 | QA 验证通过后，自动进入部署流程 |
| 部署日志 | 每次部署结果记录到 `backend/deploy-log.json` |

### 3.6 验收标准

- [ ] 部署前强制运行测试 + 构建
- [ ] 生产环境部署需人工审批
- [ ] 健康检查失败自动回滚
- [ ] 烟雾测试覆盖关键 API 和首页
- [ ] 部署日志可追溯（时间戳 + commit hash）
- [ ] 环境变量缺失时 100% 阻断

---

## 4. requirements-analyst — 需求分析 / PRD

### 4.1 定位

产品经理的核心 Skill。将用户模糊的描述转化为结构化的 PRD（Product Requirements Document），包含功能列表、验收标准、非功能需求、约束条件。

与 pm 角色的关系：`pm` 是 Agent 角色，`requirements-analyst` 是该角色的核心 Skill。pm 在接到需求分析任务时调用此 Skill。

### 4.2 触发条件

| 场景 | 调用 | 说明 |
|------|:----:|------|
| 用户提出新功能想法 | 是 | 核心场景 |
| 用户描述模糊（"我想要个 XX"） | 是 | 自动触发澄清+结构化 |
| 已有 PRD 但需细化 | 是 | 补充非功能需求和约束 |
| Bug 报告 | 否 | 走 Bug fix 流程 |
| 技术方案讨论 | 否 | 走 architecture-review |
| Sprint 复盘 | 否 | 走 review-reporter |

### 4.3 SOP 步骤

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
    │   ├─ 3. 功能列表（Feature List，区分 P0/P1/P2）
    │   ├─ 4. 验收标准（Acceptance Criteria，Given-When-Then 格式）
    │   ├─ 5. 非功能需求（NFR: 性能/安全/可用性）
    │   ├─ 6. 约束条件（技术栈/时间/预算）
    │   └─ 7. 排除项（Non-Goals，明确不做的事）
    └─ 写入 sprint 规划或 PRD 文档

    [一致性检查]: PRD 中的功能列表是否都能追溯到原始描述中的对应语句？
    - 是 → 可发布
    - 否 → 标记"[NOT_TRACEABLE]"并补充说明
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

### 4.4 输入输出

```typescript
// 输入
interface RequirementsAnalystInput {
  userInput: string;                   // 用户原始描述（不可改写）
  contextHints?: {
    existingProjectType?: string;      // 已有项目类型（web/cli/api）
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

### 4.5 与 team-sop 调度序列的衔接点

| 调度阶段 | 衔接方式 |
|---------|---------|
| pm 的 Layer-2 Skill 链 | `requirements-analyst` 作为 pm 主 Skill |
| SOP 需求阶段 | 用户提出需求 → `requirements-analyst` 产出 PRD → 通知 @Architect |
| 任务分配 | PRD 的 taskBreakdown 直接写入 current-sprint.md |
| 三层级联 | 连续 3 次同类型需求模糊 → 触发 vacuum-discovery 生成新需求模板 |

### 4.6 验收标准

- [ ] PRD 中的每个功能都能追溯到用户原始描述
- [ ] 清晰度红色时必输出澄清问题
- [ ] 验收标准使用 Given-When-Then 格式
- [ ] 排除项（Non-Goals）至少列出 3 项
- [ ] 任务拆解的依赖关系无循环依赖

---

## 5. case-verifier — 案例质量验证

### 5.1 定位

案例库的质量守护者。对 `case-collector` 采集的 `draft` 状态案例进行结构化验证，确认其信息完整性、质量达标后标记为 `verified`。

与 `case-collector` 的关系：`case-collector` 负责采集入库（产出 `draft` 状态），`case-verifier` 负责验证后提升为 `verified` 状态。两者形成采集→验证的两阶段管线。

### 5.2 触发条件

| 场景 | 调用 | 说明 |
|------|:----:|------|
| 新案例入库（状态 = draft） | 是 | 自动触发批量验证 |
| 手动请求验证特定案例 | 是 | 通过案例 ID 指定 |
| 定时批量验证 | 是 | 每天一次扫描所有 draft 案例 |
| case-collector 直接入库 | 否 | 上游不负责验证 |
| 案例已 verified | 否 | 跳过 |

### 5.3 SOP 步骤

```
Step 1: 信息完整性检查
    ├─ 必填字段检查：
    │   ├─ user_input（非空，≥10 字符）
    │   ├─ response（非空，≥10 字符）
    │   ├─ model（非空）
    │   ├─ provider（非空）
    │   ├─ created_at（有效日期）
    │   └─ quality_score（>= 0）
    └─ 缺失 ≥2 必填字段 → 标记为 invalid，不进入验证

    [HUMAN-REVIEW 点说明]: 无（全自动检查，无需人工介入）
    ↓

Step 2: 质量门槛检查
    ├─ quality_score >= 60 → 进入 Step 3
    ├─ quality_score 30-59 → 标记为 low_quality，定期巡检
    └─ quality_score < 30 → 标记为 rejected，自动删除（保留 7 天）

    [配置项]: quality_score 阈值可配置（默认 60）
    ↓

Step 3: 去重深度检查（超越 case-collector 的浅层去重）
    ├─ 与已 verified 案例做语义相似度对比（cosine similarity）
    ├─ similarity > 0.85 → 标记为 duplicate_of_{existing_id}
    └─ similarity ≤ 0.85 → 标记为 unique
    ↓

Step 4: 标签一致性验证
    ├─ 检查案例的标签是否 ≥3 个
    ├─ 检查标签是否与 user_input 内容相关（关键词匹配率 ≥30%）
    └─ 标签不足或无关 → 自动补充/纠正
    ↓

Step 5: 状态提升 & 通知
    ├─ 通过全部验证 → 状态更新为 verified
    ├─ 记录验证时间戳 + 验证者（case-verifier skill）
    ├─ 更新案例库统计（verified_count / draft_count / rejected_count）
    └─ [HUMAN-REVIEW] 批量验证完成后输出统计报告，供人工抽查

    [HUMAN-REVIEW 点说明]:
    - 批量验证完成后输出统计报告（已验证数/拒绝数/重复数）
    - 建议人工抽查 ≥5% 的已验证案例确认质量
```

### 5.4 输入输出

```typescript
// 输入
interface CaseVerifierInput {
  mode: 'auto_batch' | 'manual_single' | 'scheduled';
  caseIds?: string[];                  // manual_single 模式指定
  qualityThreshold: number;            // 质量门槛（默认 60）
  similarityThreshold: number;         // 去重门槛（默认 0.85）
}

// 输出
interface CaseVerifierOutput {
  processed: number;                   // 处理总数
  verified: number;                    // 提升为 verified
  rejected: number;                    // 质量不达标
  duplicates: number;                  // 重复案例
  invalid: number;                     // 必填字段缺失
  summary: {
    draftCount: number;                // 剩余 draft
    verifiedCount: number;             // 总 verified
    rejectedCount: number;             // 总 rejected
  };
  report: string;                      // 人类可读的验证报告
}

// 输出到 cases 表的状态变更
interface CaseStatusChange {
  caseId: string;
  fromStatus: 'draft' | 'verified';
  toStatus: 'verified' | 'rejected' | 'invalid' | 'duplicate';
  reason: string;
  verifiedAt: string;
  verifiedBy: 'case-verifier';
}
```

### 5.5 与 team-sop 调度序列的衔接点

| 调度阶段 | 衔接方式 |
|---------|---------|
| qa-engineer 的 Layer-2 Skill 链 | `case-verifier` 作为 `write-tests` 的并行 Skill，负责数据质量 |
| case-collector 完成后 | 自动触发批量验证（event-driven） |
| Sprint 复盘 | `review-reporter` 调用 `case-verifier` 的输出统计案例库健康度 |
| 案例检索前 | `case-retriever` 读取的增量数据应已通过 verification |

### 5.6 验收标准

- [ ] 新案例自动进入验证管线
- [ ] 必填字段缺失自动标记 invalid
- [ ] quality_score < 30 自动标记 rejected
- [ ] 语义去重准确性 ≥90%（与人工标注对照）
- [ ] 标签自动补充/纠正后增至 ≥3 个
- [ ] 批量验证延迟 ≤5s（100 条案例）

---

## 6. review-reporter — 复盘报告生成器

### 6.1 定位

Sprint 结束时的自动复盘工具。聚合 Sprint 期间的开发数据（案例统计、测试结果、技术债务变化、架构变更、成本数据），生成结构化的复盘报告，辅助团队改进。

与 `memory-handover-writer` 的关系：`memory-handover-writer` 负责**每项任务完成后的即时交接记录**（微观层面），`review-reporter` 负责**Sprint 结束时的全局复盘报告**（宏观层面）。`review-reporter` 复用 `memory-handover-writer` 的交接条目作为复盘数据源之一。

### 6.2 触发条件

| 场景 | 调用 | 说明 |
|------|:----:|------|
| Sprint 结束 | 是 | 核心场景 |
| 用户主动请求复盘 | 是 | 通过 CLI 或 Dashboard |
| 月度/季度回顾 | 是 | 聚合多个 Sprint 数据 |
| Sprint 中途 | 否 | 数据不完整，无意义 |
| 单个任务完成 | 否 | 应使用 memory-handover-writer |

### 6.3 SOP 步骤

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
    └─ [HUMAN-REVIEW] 任何指标环比恶化 > 20% → 标记为[ATTENTION]

    [HUMAN-REVIEW 点说明]:
    - 环比恶化 > 20% 的指标标记为[ATTENTION]，输出详细数据分析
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

### 6.4 输入输出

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

### 6.5 与 team-sop 调度序列的衔接点

| 调度阶段 | 衔接方式 |
|---------|---------|
| writing-expert 的 Layer-2 Skill 链 | `review-reporter` 作为 writing-expert 的复盘 Skill，与 `memory-handover-writer` 互补 |
| Sprint 结束阶段 | QA 全链路验证（T-1512）完成后自动触发 |
| PM 规划下个 Sprint | 复盘报告的改进建议作为下个 Sprint 的输入 |
| 三阈值触发 | 复盘报告中评估每个 Skill 成功率，触发 Skill 迭代/废弃流程 |

### 6.6 验收标准

- [ ] 复盘报告包含所有 5 个维度的健康评分
- [ ] 环比数据准确（与上 Sprint 对比）
- [ ] 恶化 > 20% 的指标自动标记 [ATTENTION]
- [ ] 改进建议至少覆盖评分 < 70 的维度
- [ ] 报告写入 docs/reports/ 目录
- [ ] 关键指标更新到 handover.md 顶部摘要

---

## 附录 A：Skill 间依赖关系图

```
Architecture Layer:
  requirements-analyst (pm → @Architect)
        │
        ▼
  architecture-review (architect → decisions.md + architecture.md)
        │
        ▼
  backend-dev-sop (backend-developer → dev-scribe + db-migration)
        │
        ▼
  deploy-sop (devops-engineer → deploy-check)
        │
        ▼

Data Quality Layer:
  case-collector (backend-developer → cases table [draft])
        │
        ▼
  case-verifier (qa-engineer → cases table [verified])
        │
        ▼
  case-retriever (global → FTS5 search on verified cases)

Review Layer:
  memory-handover-writer (writing-expert → handover.md)
        │
        ▼
  review-reporter (writing-expert → docs/reports/sprint-X.md)
        │
        ▼
  error-guard (global → monitor points)
```

## 附录 B：各 Skill 文件创建清单（供 T-1502~T-1507 使用）

| 任务 | 创建路径 | 设计章节 |
|:----:|----------|:--------:|
| T-1502 | `.trae/skills/architecture-review/SKILL.md` | §1 |
| T-1503 | `.trae/skills/backend-dev-sop/SKILL.md` | §2 |
| T-1504 | `.trae/skills/deploy-sop/SKILL.md` | §3 |
| T-1505 | `.trae/skills/requirements-analyst/SKILL.md` | §4 |
| T-1506 | `.trae/skills/case-verifier/SKILL.md` | §5 |
| T-1507 | `.trae/skills/review-reporter/SKILL.md` | §6 |

每个 SKILL.md 的编写规范：
1. YAML frontmatter：`name` / `description` / `dependency`
2. 正文结构：定位 → 触发条件 → SOP（含[HUMAN-REVIEW]标注）→ 输入输出（TypeScript 类型）→ 与 team-sop 衔接点 → 验收标准
3. OWNERSHIP 声明：在文件顶部注释 `@owner: <agent>`
