---
name: "error-guard"
description: "错误预防卫士。记录智能体操作失误日志、分析失误模式、识别结构性失真+幻觉层级传递、生成改进建议。当开发过程中反复遇到同类型错误，或需要建立假设验证机制时调用。"
---

# 错误预防卫士（error-guard）

## 定位

开发过程中的决策追踪与假设验证机制。防止因未验证的假设导致代码投入方向错误。

## 触发条件

- Sprint 启动前：检查本次任务的假设是否经过验证
- 每位 Agent 做出重大技术决策前：弹窗提醒"这个假设验证了吗？"
- Sprint 复盘：统计假设→验证→实现的吻合率
- 历史错误追溯：从错误发生到追溯到根因

## 数据模型 / 记录格式

每条 error-guard 记录包含以下字段：

| 字段 | 类型 | 说明 |
|------|------|------|
| `sprint` | TEXT | 所属 Sprint 标识 |
| `decision` | TEXT | 技术决策描述 |
| `assumption` | TEXT | 所做的假设 |
| `verification_method` | TEXT | 验证方式 |
| `verification_result` | TEXT | 验证结果 |
| `agreement_rate` | FLOAT | 假设-实现吻合率（0.0~1.0） |
| `requirement_fidelity` | FLOAT | AI 产出与需求契约的吻合度（0.0~1.0，1.0=完全吻合，0.0=完全偏离） |
| `alert_level` | ENUM | 预警级别：green / yellow / orange / red |

`requirement_fidelity` 由 DeviationDetector 在 Sprint 复盘时计算，基于需求契约与最终产出的语义 embedding 余弦相似度。低于 0.7 时触发 `requirement_deviation` 预警。

## 幻觉层级传递预警

```
假设性设计（未验证就实施）
    ↓
代码实现（基于错误假设）
    ↓  
集成测试（只测试代码逻辑，不测试假设）
    ↓
部署 → 失败 → 打补丁 → 再失败 → 循环
    ↑                                    ↓
    └──────── 幻觉层级传递预警 ─────────┘
              （每个人在错误基础上继续建设）
```

## 预警级别

| 级别 | 触发条件 | 动作 |
|:----:|---------|------|
| 🟢 绿色 | 假设已验证 + 吻合率 > 90% | 正常推进 |
| 🟡 黄色 | 假设已验证 + 吻合率 70-90% | 记录风险，持续观察 |
| 🟡 黄色 | `requirement_deviation`：requirement_fidelity < 0.7 | 标记为需要人工审查，推送建议查看原始需求契约 |
| 🟠 橙色 | 假设未验证就实施 | **暂停开发，先验证假设** |
| 🔴 红色 | 连续 2 个 Sprint 吻合率 < 70% | **触发专项整治** |

## 框架级监控点预警（2026-06-01 新增）

error-guard 自动覆盖 `monitor-points.yaml` 中的可程序化监控点：

| 框架监控点 | error-guard 预警逻辑 | 干预动作 |
|-----------|---------------------|---------|
| `handover_growth` | handover.md >= 400 行 | 🟡 黄色预警 → 写入前自动归档 |
| `test_regression` | 基线 `pass_count` 下降 | 🔴 红色预警 → 阻断提交，列出失败测试 |
| `build_integrity` | pnpm build 有 error | 🔴 红色预警 → 阻断提交 |
| `cost_anomaly` | 月度 cost 环比 > 20% | 🟡 黄色预警 → 推送本地模型使用建议 |
| `sop_compliance` | SOP 状态 BLOCKED 持续 | 🟠 橙色预警 → 暂停该任务，等待人工确认 |
| `skill_success_rate` | 某 Skill 成功率 < 80% | 🟡 黄色预警 → Sprint 复盘时标记该 Skill 迭代 |

### 自动执行规则
- 每个 Agent 在任务完成时自动调用 `error-guard.get_sprint_accuracy()`
- 框架级预警直接介入（阻断/归档），不等待用户确认
- Sprint 结束时 error-guard 汇总所有监控点生成健康报告

## 使用方式

### 记录决策（做出重大技术选择时）

```python
error_guard.log_decision(
    sprint="Sprint 7",
    decision="使用 LiteLLM 替代自研路由",
    assumption="LiteLLM 的复杂度路由器能满足 80% 的路由需求",
    verification_method="对比 LiteLLM 路由结果 vs 人工判断 50 个样本",
    verification_result="45/50 一致，吻合率 90%",
)
```

### 事后验证

```python
error_guard.verify_decision(
    decision_id=14,
    was_correct=True,
    wasted_hours=0,
)
```

### 检查 Sprint 健康度

```python
result = error_guard.get_sprint_accuracy("Sprint 7")
# {"accuracy": 90.0, "alert_level": "green", ...}
```

## 验收标准

- [ ] Sprint 启动时自动检查是否有未验证决策
- [ ] 橙色/红色预警时开发自动暂停
- [ ] 吻合率统计准确
- [ ] 历史错误可追溯到根因假设
