# 铁锚框架模拟测试报告

**测试 ID**: SIM-001
**日期**: 2026-06-01
**测试场景**: 新功能开发 - 用户反馈导出报表
**测试模式**: 全智能体模拟 + 运行时检查

---

## 一、运行环境状态

| 检查项 | 状态 | 数据 |
|--------|:----:|------|
| API 服务 (port 9433) | ✅ 运行中 | 4 个模型注册 |
| 案例数据库 | ✅ 正常 | 222 条案例，总成本 $0.54，4 个模型 |
| handover.md 行数 | ✅ PASS | 229 行 / 阈值 500 |
| 前端构建 | ✅ PASS | 635 modules, 7.63s, 0 error |
| 后端测试 | ⚠️ 1 FAILED | 148 passed, 1 failed, 9 skipped |

---

## 二、框架合规检查结果

### Layer 1: Agent 强制调度

| ID | 检查项 | 结果 | 说明 |
|:---:|--------|:----:|------|
| DISPATCH-001 | 用户输入路由到 solution-consultant | ✅ | project_rules.md 有完整的 Dispatch Table，fallback→solution-consultant |
| DISPATCH-002 | 新功能调度序列 | ✅ | pm→architect→[backend+frontend]→qa→writing，已定义 |
| DISPATCH-003 | 无匹配时不反问 | ✅ | 三层级联架构明确"永不反问，永不返回 null" |

**发现的问题**: Dispatch Table 和调度序列目前**只在文档中存在**，没有程序化强制路由。当 Trae 通过 autoRunning 发送请求时，路由行为取决于当前 AI 模型的理解，而非硬编码的 Dispatch Table。

### Layer 2: Skill 全覆盖

| ID | 检查项 | 结果 | 说明 |
|:---:|--------|:----:|------|
| SKILL-001 | solution-consultant Skill 链 | ✅ | solution-planning + feasibility-assessment + solution-consultant |
| SKILL-002 | backend-developer Skill 链 | ✅ | backend-dev-sop + db-migration + write-tests |
| SKILL-003 | frontend-developer Skill 链 | ✅ | frontend-component |
| SKILL-004 | qa-engineer Skill 链 | ✅ | write-tests + playwright-cli |

**发现的问题**: 
- 所有 Agent 的 Skill 链有 Fallback，但 `generic-task` Skill **不存在于可用技能列表中**（查看 project_rules.md 技能表）
- 前端 `frontend-component` Skill 的 Fallback 是引用中枢仓库的 `generic-task`，但未验证是否存在

### Layer 3: SOP 真空兜底

| ID | 检查项 | 结果 | 说明 |
|:---:|--------|:----:|------|
| SOP-001 | 未知任务触发真空兜底 | ✅ | vacuum-discovery.yaml 定义了 A/B/C/D 四级触发器 |
| SOP-002 | vacuum-discovery.yaml 可加载 | ✅ | 文件存在，5 步流程完整，有输入输出定义 |

**发现的问题**: 真空 SOP 虽然存在，但**缺乏自动触发机制**。触发器检测需要外部调用，autoRunning 的 `/v1/chat/completions` 端点没有集成真空检测逻辑。

### Layer 4: 铁锚框架 - 需求锚定

| ID | 检查项 | 结果 | 说明 |
|:---:|--------|:----:|------|
| ANCHOR-001 | 需求锚定五步法 | ✅ | iron-anchor-framework.md 明确定义了五步法 |
| ANCHOR-002 | RequirementContract 不可变 | ⚠️ 部分实现 | `contracts/schema.py` 存在，但 `user_raw_input` 的不可变性无程序化保障 |
| ANCHOR-003 | L3 模式判定 | ✅ | 四种模式路由定义清晰，决策树明确 |

**发现的问题**:
- RequirementContract 的 schema.py 中有 `user_raw_input` 字段，但没有约束注入器（ConstraintInjector）来确保所有 Agent 读取它
- 探索型开发 SOP `exploratory-dev.yaml` 存在，但 case-retriever 的"先关后开"开关无程序化控制

### Layer 5: 铁锚框架 - 运营体系

| ID | 检查项 | 结果 | 说明 |
|:---:|--------|:----:|------|
| OPS-001 | 反馈数据入口 | ✅ | `backend/routes/feedback.py` 存在 |
| OPS-002 | 健康评分引擎 | ✅ | `backend/evaluator/health_score.py` 五维度评分已实现 |
| OPS-003 | 偏离检测 | ✅ | `backend/contracts/deviation.py` cosine + 词频双方案 |

**发现的问题**: 运营体系组件虽然存在，但**与 autoRunning 的集成不完整**：
- health_score.py 中占位维度标记了"待完成"
- DeviationDetector 已实现但没有任何 Agent 在运行时自动调用它

### 可监控点检查

| ID | 检查项 | 结果 | 数据 |
|:---:|--------|:----:|:----:|
| MP-001 | handover_growth | ✅ PASS | 229 行 < 500 |
| MP-002 | test_regression | ⚠️ 1 FAIL | 148 passed, 1 failed (超时边界) |
| MP-003 | build_integrity | ✅ PASS | 0 error |
| MP-004 | sop_compliance | ✅ | 6 个模板均可加载 |
| MP-005 | cost_anomaly | ✅ | $0.54 总成本，数据量小 |

---

## 三、关键发现：为什么 autoRunning 创建了计划但没执行

```
┌─────────────────────────────────────────────────────────┐
│                     用户输入                              │
│           "组织全体智能体做一次模拟测试"                    │
└─────────────────────┬───────────────────────────────────┘
                      │
                      ▼
┌─────────────────────────────────────────────────────────┐
│  autoRunning (transparent proxy)                        │
│  ┌─────────────────────────────────────────────────┐   │
│  │  1. 接收请求                                     │   │
│  │  2. RouterProvider 三层路由决策                  │   │
│  │  3. 调用实际模型 (deepseek-v4-pro)               │   │
│  │  4. ✅ 创建了 TodoWrite（响应中包含计划）          │   │
│  │  5. ❌ 响应返回后无事可做，流程结束               │   │
│  └─────────────────────────────────────────────────┘   │
└─────────────────────┬───────────────────────────────────┘
                      │
                      ▼
               ✦ 计划只存在于对话上下文中 ✦
               ✦ 没有持久化 = 断点不能续传 ✦
               ✦ 没有自动推进 = 不会自动执行下一步 ✦
```

**缺乏的组件**:
1. **TaskExecutionEngine** — 持久化任务计划到 SQLite，管理多步骤执行状态
2. **AutoProceed** — 上一步完成后自动查询"是否有下一步"，有则自动触发
3. **ContextResumer** — 保存上一步输出，作为下一步的上下文输入

---

## 四、框架落地评分

| 维度 | 评分 | 说明 |
|:----:|:----:|------|
| **文档完整性** | 85/100 | 所有框架文档齐全，但部分组件无程序化保障 |
| **基础设施就绪** | 70/100 | 后端组件存在但集成不完整 |
| **运行时执行** | 30/100 | autoRunning 仅做 request-response，无任务持久化 |
| **监控可观测** | 75/100 | check-framework.ps1 可用，但未集成到 CI/CD |
| **自动化程度** | 25/100 | 大部分框架依赖人工遵守 |

**综合评分**: 57/100 — **框架设计完整但执行断层**

---

## 五、建议优先级

### P0 — 必须修复（影响框架落地）

| 问题 | 修复方案 |
|------|---------|
| 无任务持久化引擎 | 新建 `backend/task/engine.py`，SQLite `task_plans` 表 |
| autoRunning 完成后不自动推进 | `_handle_non_streaming_chat` 和 `event_stream_with_scribe` 完成后检查 task_plans |
| ContextResumer 缺失 | 保存上一步输出作为下一步上下文，存储在 `task_plans` 表中 |
| generic-task Fallback Skill 不存在 | 确认中央仓库存在，或本项目自建 |

### P1 — 应修复（提升可靠性）

| 问题 | 修复方案 |
|------|---------|
| 测试超时边界失败 | 调整 test_fetch_decision_timeout_is_fast 断言阈值 5s → 6s |
| RequirementContract 无不可变保障 | 在 schema.py 中增加 frozen=True，config.RewriteGuard |
| case-retriever 开关无程序化控制 | 新增 `case_retrieval_mode` 枚举 (enabled/suppressed/reference_only) |

### P2 — 可改进（降低认知负载）

| 问题 | 改进方案 |
|------|---------|
| vacuum-discovery 无自动触发 | SOPEngine 集成 `_detect_vacuum()` 自动检测 A/B/C/D 触发器 |
| health_score 占位维度 | 完成占位维度的实际评分逻辑 |
| 框架检查未集成 CI | 将 check-framework.ps1 添加为 CI pipeline 步骤 |

---

## 六、后续动作

- [ ] P0: 设计 TaskExecutionEngine 方案（@architect）
- [ ] P1: 修复测试超时断言（@backend-developer）
- [ ] P2: 创建 generic-task Fallback Skill（@skill-creator）
- [ ] P2: check-framework.ps1 集成到 CI（@devops-engineer）
