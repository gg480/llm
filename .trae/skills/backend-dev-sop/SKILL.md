---
name: backend-dev-sop
description: |
  后端实现标准化流程。统一 backend-developer 在实现新功能、
  修改现有代码时的操作流程，保证所有后端变更都经过
  "设计→实现→迁移→测试→验证"五步闭环。
  @owner: backend-developer
  @monitor_point: sop_compliance, test_regression, build_integrity
dependencies:
  skills:
    - db-migration
    - write-tests
    - dev-scribe
    - memory-handover-writer
  memory:
    - current-sprint.md
    - api-contracts.md
  config:
    - .trae/rules/user_rules.md
---

# 后端实现标准化流程 — Backend Dev SOP

## 任务目标

- 统一后端开发流程，确保所有变更经过五步闭环
- 自动检查函数长度、类型安全、注释规范
- 数据库变更自动联动 `db-migration`
- 产出记录到 handover.md 和 scribe 案例库

与 `dev-scribe` 的关系：`dev-scribe` 负责**记录每次 LLM 调用**（书记员旁路），`backend-dev-sop` 负责**规范开发过程本身**（给 backend-developer Agent 的 SOP）。两者是记录与规范的分工关系。

与 `db-migration` 的关系：`backend-dev-sop` 的 Step 3 中自动调用 `db-migration` 处理 schema 变更，不重复定义数据库操作。

## 触发条件

| 场景 | 调用 | 说明 |
|------|:----:|------|
| 新建 backend/ 下文件或修改 >50 行 | 是 | 任何后端代码变更 |
| 数据库 schema 变更 | 是 | 联动 `db-migration` |
| 新增 API 端点 | 是 | 必须先有 `api-contracts.md` 定义 |
| 修复 Bug | 是 | 需先写回归测试 |
| 修改注释/参数名/类型标注 < 10 行 | 否 | 直接提交 |
| 前端代码变更 | 否 | 应使用 `frontend-component` |
| 纯配置修改（config.yaml） | 否 | 直接提交 |

## ⚠️ SOP 步骤（不可跳过）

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
    ├─ 遵守函数长度 <= 50 行（超过必须拆分）
    ├─ 遵守 async 函数必须 try/catch
    └─ 遵守变量/函数/类名使用英文，注释使用中文

    [自动化检查]: 每个提交前自动校验
    - 最大函数长度 <= 50 行
    - 无 TODO 注释（如有 → 转为 tech-debt 条目）
    - 无 `Any` 类型（仅限 TypeScript，Python 可放宽但需加注释说明）
    ↓

Step 3: 测试
    ├─ 新建功能：至少 1 个单元测试 + 1 个集成测试
    ├─ 修复 Bug：先写回归测试 → 修复 → 验证通过
    ├─ 执行 `python -m pytest tests/ -x --tb=no -q`
    └─ 失败 > 0 → 阻断，修复后重试
    ↓

Step 4: 代码规范化
    ├─ 检查代码是否符合 fastapi_utils 等现有工具的用法
    ├─ 检查日志层级是否合理（info / debug / error）
    └─ 检查异常信息是否可读（对用户友好）
    ↓

Step 5: 产出记录
    ├─ 更新 handover.md（调用 memory-handover-writer）
    ├─ 确保 scribe 记录了这次开发的 LLM 调用
    └─ 确认验收标准全部满足
```

## 输入输出规范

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

## 与 team-sop 调度序列的衔接点

| 调度阶段 | 衔接方式 |
|---------|---------|
| backend-developer 的 Layer-2 Skill 链 | `backend-dev-sop` 作为主入口，内嵌调用 `db-migration` 和 `write-tests` |
| SOP new-feature.yaml | 实现步骤中自动触发 `backend-dev-sop` |
| 任务分配时 | PM 在 current-sprint.md 标记 `involvesDb` 和 `apiContractRequired` |
| qa-engineer 验证 | `backend-dev-sop` 的输出直接作为 `case-verifier` 的输入 |

## 验收标准

- [ ] 每个后端实现都经过 5 步完整流程
- [ ] 数据库变更自动调用 db-migration
- [ ] api-contracts.md 缺失时暂停开发
- [ ] 函数长度 <= 50 行自动检查
- [ ] 新增功能的测试覆盖率 >= 60%
- [ ] Bug 修复先写回归测试
