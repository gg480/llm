---
name: case-verifier
description: |
  案例质量验证。对 case-collector 采集的 draft 状态案例进行
  结构化验证，确认信息完整性、质量达标后标记为 verified。
  包含信息完整性检查、质量门槛检查、去重深度检查、标签一致性验证。
  @owner: qa-engineer
  @monitor_point: skill_success_rate
dependencies:
  skills:
    - case-collector
    - case-retriever
  database:
    - cases 表（SQLite FTS5）
---

# 案例质量验证 — Case Verifier

## 任务目标

- 对 `draft` 状态案例进行结构化验证
- 信息完整性检查 + 质量门槛过滤 + 语义去重 + 标签验证
- 通过验证的案例提升为 `verified` 状态
- 不合格案例标记 `rejected` 或 `invalid`

与 `case-collector` 的关系：`case-collector` 负责采集入库（产出 `draft` 状态），`case-verifier` 负责验证后提升为 `verified` 状态。两者形成采集 → 验证的两阶段管线。

## 触发条件

| 场景 | 调用 | 说明 |
|------|:----:|------|
| 新案例入库（状态 = draft） | 是 | 自动触发批量验证 |
| 手动请求验证特定案例 | 是 | 通过案例 ID 指定 |
| 定时批量验证 | 是 | 每天一次扫描所有 draft 案例 |
| case-collector 直接入库 | 否 | 上游不负责验证 |
| 案例已 verified | 否 | 跳过 |

## ⚠️ SOP 步骤（不可跳过）

```
Step 1: 信息完整性检查
    ├─ 必填字段检查：
    │   ├─ user_input（非空，>= 10 字符）
    │   ├─ response（非空，>= 10 字符）
    │   ├─ model（非空）
    │   ├─ provider（非空）
    │   ├─ created_at（有效日期）
    │   └─ quality_score（>= 0）
    └─ 缺失 >= 2 必填字段 → 标记为 invalid，不进入验证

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
    └─ similarity <= 0.85 → 标记为 unique
    ↓

Step 4: 标签一致性验证
    ├─ 检查案例的标签是否 >= 3 个
    ├─ 检查标签是否与 user_input 内容相关（关键词匹配率 >= 30%）
    └─ 标签不足或无关 → 自动补充/纠正
    ↓

Step 5: 状态提升 & 通知
    ├─ 通过全部验证 → 状态更新为 verified
    ├─ 记录验证时间戳 + 验证者（case-verifier skill）
    ├─ 更新案例库统计（verified_count / draft_count / rejected_count）
    └─ [HUMAN-REVIEW] 批量验证完成后输出统计报告，供人工抽查

    [HUMAN-REVIEW 点说明]:
    - 批量验证完成后输出统计报告（已验证数/拒绝数/重复数）
    - 建议人工抽查 >= 5% 的已验证案例确认质量
```

## 输入输出规范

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

## 与 team-sop 调度序列的衔接点

| 调度阶段 | 衔接方式 |
|---------|---------|
| qa-engineer 的 Layer-2 Skill 链 | `case-verifier` 作为 `write-tests` 的并行 Skill，负责数据质量 |
| case-collector 完成后 | 自动触发批量验证（event-driven） |
| Sprint 复盘 | `review-reporter` 调用 `case-verifier` 的输出统计案例库健康度 |
| 案例检索前 | `case-retriever` 读取的增量数据应已通过 verification |

## 验收标准

- [ ] 新案例自动进入验证管线
- [ ] 必填字段缺失自动标记 invalid
- [ ] quality_score < 30 自动标记 rejected
- [ ] 语义去重准确性 >= 90%（与人工标注对照）
- [ ] 标签自动补充/纠正后增至 >= 3 个
- [ ] 批量验证延迟 <= 5s（100 条案例）
