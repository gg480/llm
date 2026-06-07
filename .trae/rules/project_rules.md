---
alwaysApply: true
---

# LLM-Router - 项目规则

## 最高权重规则（Override All）：每次指令输入时强制调度智能体

**优先级**：本规则优先级高于文件中任何其他规则。每个 Agent 在收到用户指令后，**必须先完成智能体调度决策**，才能进入具体执行。

### 强制调度流程（不可跳过、不可反问）

```
用户输入指令
  │
  ▼
步骤1: 检查 project_rules.md §团队阵容 — 匹配到 Agent？
  ├─ 匹配 → 直接路由到该 Agent
  └─ 不匹配 → 进入步骤2

步骤2: 检查 team-sop Dispatch Table — 匹配到 intent？
  ├─ 匹配 → 路由到主 Agent（辅 Agent 按需激活）
  └─ 不匹配 → 进入步骤3

步骤3: 检查 skill-orchestrator — skill 归属哪类？
  ├─ 匹配 → 路由到 Skill 归属的 Agent
  └─ 不匹配 → 进入步骤4

步骤4: 强制兜底 → 路由到 solution-consultant
  ├─ 永不返回空
  ├─ 永不反问"你想找谁"
  ├─ 永不放弃处理
  └─ 若连续3次同类型发到 solution-consultant → 触发 vacuum-discovery SOP（自动创建新 Dispatch Table 条目）
```

### 强制规则（违反 = 任务未完成）
1. **必须返回一个 Agent** — 任何指令输入，最终必须路由到某个 Agent。不允许返回 null/None。
2. **禁止反问"你想找谁"** — 用户不关心 Agent 分配，不应该看到 Agent 名字。
3. **Agent 不匹配必触发 vacuum-discovery** — 当连续 3 次同类型指令都落在 solution-consultant 兜底时，必须触发真空发现流程（`backend/sop/templates/vacuum-discovery.yaml`），由 writing-expert 回填 Dispatch Table。
4. **skill-orchestrator 不允许反问** — 置信度不足时直接降级到 `generic-task` Skill，不允许反问用户。

### 三层级联架构参考
详见 [architecture.md](.trae/memory/architecture.md) §三层级联架构 和 [decisions.md](.trae/memory/decisions.md) D-THREE-LAYER-001。

## 来源声明
rules-source: .trae/rules/project_rules.md
skills-source: .trae/skills/
agents-source: .trae/agents/

## 项目信息
- 名称: LLM-Router（LLM 智能路由 → 开发书记员 dev-scribe → autoRunning 双模式）
- 类型: 全栈项目
- 描述: 透明代理 + 书记员双模式。Trae 只配一个 `autoRunning` 虚拟模型，后端自动路由到 local / deepseekflash / deepseekpro。同时旁路记录每次调用到 scribe 库，实现案例沉淀、智能检索、模式挖掘和自动复盘。拦截 Trae 请求做智能路由，但书记员记录功能不阻塞主流程。
- 项目定位变更: 2026-06-01 autoRunning 单模型代理架构（详见 .trae/memory/decisions.md D-AUTORUN-001）
- 技术栈: Python + FastAPI + SQLite FTS5，React + Vite + TailwindCSS + ECharts
- 包管理: pip（Python），pnpm（前端）
- 本机代理: 需自行配置（用于 HuggingFace 模型下载等外网访问）

## 团队阵容
| 标识 | 角色 | 来源 | 说明 |
|------|------|------|------|
| `ai-engineering-consultant` | AI工程顾问（开发推理中枢） | 中枢仓库 | 深度技术推理，不做实现 |
| `solution-consultant` | 解决方案顾问 | 中枢仓库 | **默认兜底 Agent**，未知请求自动路由至此 |
| `architect` | 系统架构师 | 中枢仓库 | 架构设计、API定义、ADR撰写 |
| `backend-developer` | 后端工程师 | 中枢仓库 | Python/FastAPI 后端实现 |
| `frontend-developer` | 前端工程师 | 中枢仓库 | React/TypeScript 前端实现 |
| `qa-engineer` | 测试工程师 | 中枢仓库 | 测试、质量验证、代码审查 |
| `technical-researcher` | 技术调研员 | 中枢仓库 | 开源调研、技术选型、数据采集 |
| `writing-expert` | 写作专家 | 中枢仓库 | 文档撰写、Skill 撰写、知识沉淀 |
| `pm` | 产品经理 | 中枢仓库 | 需求澄清、PRD输出、Sprint规划 |
| `devops-engineer` | 运维工程师 | 中枢仓库 | 部署上线、CI/CD、环境管理 |
| `skill-creator` | Skill 创建器 | 中枢仓库 | 当需要创建新 Skill 时触发 |

## 文件所有权表
| 目录 | 所有者 | 权限 |
|------|--------|------|
| `backend/` | `backend-developer` | 可读写 |
| `frontend/` | `frontend-developer` | 可读写 |
| `tests/` | `qa-engineer` | 可读写 |
| `backend/sop/templates/` | `backend-developer` | 可读写 |
| `.trae/rules/` | SOLO Coder | 只读（变更需 solution-consultant 审批） |
| `.trae/memory/` | `writing-expert` | 可读写（handover、ADR、Sprint 规划等记忆文件） |
| `.trae/skills/` | SOLO Coder | 只读 |
| `.trae/agents/` | SOLO Coder | 只读 |
| `docs/` | `writing-expert` | 可读写 |

## 调用规则（优先级从高到低）
1. **本文件 §最高权重规则** — 每次指令输入先调度智能体，不可跳过
2. team-sop §Dispatch Table — Agent 强制调度映射
3. 中枢仓库 project_rules.md 调用时机矩阵
4. team-sop 调度序列
5. agent-os 全周期管理流程
6. **三层级联架构**（详见 architecture.md §三层级联架构）— Layer 1 Agent 调度 → Layer 2 Skill 覆盖 → Layer 3 SOP 真空兜底
7. vacuum-discovery SOP — 当 Dispatch Table 没有匹配时自动触发

## Dispatch Table（Agent 强制调度映射）

当调度序列启动后，使用以下 Dispatch Table 确定每个任务的主 Agent 和辅 Agent：

| task_id / intent | 主 Agent | 辅 Agent |
|---|---|---|
| `deep-thinking` | architect | solution-consultant |
| `code-generation` | backend-developer | qa-engineer |
| `bug-fix` | backend-developer | qa-engineer |
| `frontend-ui` | frontend-developer | (无) |
| `architecture` | architect | (无) |
| `research` | technical-researcher | solution-consultant |
| `devops` | devops-engineer | (无) |
| `content-creation` | writing-expert | (无) |
| `data-analysis` | qa-engineer | (无) |
| `external-integration` | solution-consultant（编排） | technical-researcher → architect → backend-developer → qa-engineer |
| `meeting/decision` | solution-consultant | multi-agent-meeting |
| `mcp-tool-call` | backend-developer | (无) |
| `capability-invoke` | backend-developer | qa-engineer |
| `vacuum-discovery` | solution-consultant | writing-expert |
| `*fallback*` | solution-consultant | architect |

## Agent 自动执行约定（2026-06-01 新增 · 违反此约定 = 任务未完成）
每个 Agent 在**声明任务完成前**，必须自动执行其归属的监控点验证。禁止要求用户手动执行。

### 任务完成前的自动验证清单

| 当 Agent | 完成操作 | 必须自动执行 |
|----------|---------|-------------|
| **任意 Agent 写 handover.md** | 新增交接条目 | 写入前检查 handover.md 行数，>=400 行则先归档旧 Sprint 再写入 |
| **writing-expert 写 handover** | 同上 | 严格按 memory-handover-writer Skill 模板，每条 ≤15 行 |
| **backend-developer 改代码** | 修改 backend/ | 执行 `python -m pytest tests/ -x --tb=no -q`，failed > 0 阻断 |
| **frontend-developer 改代码** | 修改 frontend/ | 执行 `cd frontend && pnpm build`，有 error 阻断 |
| **qa-engineer 完成任务** | 测试/验证 | 更新 tech-debt.md 中对应条目状态 |
| **architect 做架构决策** | 新架构变化 | 在 decisions.md 写入 ADR（新模块/删除模块必须有 ADR） |
| **pm 规划 Sprint** | 更新 current-sprint.md | 确保任务表格式规范、依赖关系明确 |
| **devops-engineer 部署** | 修改部署配置 / CI/CD | 执行部署前检查清单（deploy-check Skill），失败阻断 |
| **skill-creator 创建 Skill** | 新建 SKILL.md | 确保包含 description、触发条件、SOP、输入输出、与 team-sop 调度序列的衔接点 |
| **solution-consultant 做方案** | 引入新文件到 .trae/memory/ | 同步更新 context-weights.yaml 的权重声明 |
| **solution-consultant 触发真空兜底** | 同类请求连续3次落兜底 | 必须触发 vacuum-discovery SOP，由 writing-expert 回填 Dispatch Table |

### handover.md 自动归档规则（必须遵循）
当 writing-expert 或任意 Agent 准备写入 handover.md 时：
1. **先检查**当前行数（用 `(Get-Content .trae/memory/handover.md).Count`）
2. **>= 400 行**：触发归档 → 将非最近 3 个 Sprint 的条目移入 `handover-archive/sprint-X-Y.md`
3. **再写入**新条目（每条 5-10 行，不超过 15 行）
4. 归档后更新 handover.md 顶部「最后归档」日期

### 上下文节约约定（每个 Agent 必须遵守）
- 写 memory 文件时只写增量，不复制已有内容
- handover 条目只列文件名和验证结果，不贴完整代码
- 技术方案讨论结果写入 decisions.md（ADR），不在 handover 中重复
- 调研文件写入后评估是否可标记为 weight=3（按需加载）

## 上下文权重与监控框架（2026-06-01 新增）

### 记忆文件权重
项目所有 `.trae/memory/*` 文件按 `context-weights.yaml` 声明权重（0-100）：
- weight 10（最高）：`architecture.md` / `decisions.md` / `project_rules.md` — 始终加载
- weight 8-9：`current-sprint.md` / `tech-debt.md` / `context-weights.yaml` / `monitor-points.yaml` — 始终加载
- weight 5：`handover.md` — 条件加载（超 500 行自动触发归档警告）
- weight < 5：`research-routeLLM.md` 等 — 按需加载，不进入默认上下文

### 上下文构建策略
- 总行数上限：1500 行
- 超限策略：丢弃最低权重文件
- handover.md 上限 500 行，超过触发自动归档

### 可监控点（12 个）
详见 `monitor-points.yaml`：
- 开发受控：requirement_fidelity（需求吻合度）| non_goal_violation | sprint_burndown | sop_compliance | architecture_deviation | decision_completeness | skill_success_rate
- 省Token：handover_growth | memory_weight_decay | cost_anomaly
- 开发质量不下降：test_regression | build_integrity

### 记忆文件归属
| 文件 | 所有者 | 生成 Skill |
|------|:------:|-----------|
| architecture.md | architect | init-project（初始化）/ api-design（API 章节） |
| decisions.md | architect | solution-planning（ADR 模板） |
| current-sprint.md | pm | task-breakdown |
| tech-debt.md | qa | TRAE-code-review |
| handover.md | writing-expert | writing-expert（handover 模板） |
| context-weights.yaml | solution-consultant | solution-planning |
| monitor-points.yaml | solution-consultant | solution-planning |

## 技能体系（2026-05-28 会议决议）

### 中枢仓库引用（只读，5 个）
| Skill | 引用方式 | 用途 | 归属 Agent |
|-------|---------|------|:---------:|
| `experience-to-skill` | 水平复用 | 案例采集的 5 步提炼流程 | dev-scribe |
| `agent-os` | 水平复用 | Checkpoint 持久化 + 反思闭环 | 全部 Agent |
| `agent-dashboard` | 模式引用 | 前端 Task Inbox/Outbox + SQLite 架构 | frontend |
| `init-project` | 已使用 | 项目初始化脚手架 | architect |
| `generic-task` | **全局兜底** | 通用任务处理（skill-orchestrator 置信度不足时降级至此） | **全部 Agent** |

### 本项目自建 Skill（已按 @owner 声明分组）

| Skill | 定位 | @owner | 优先级 | 文件夹 |
|-------|------|:------:|:------:|--------|
| **@writing-expert** | | | | |
| `memory-handover-writer` | 交接记录生成器 | writing-expert | 🔴 P0 | `.trae/skills/memory-handover-writer/` |
| `review-reporter` | 复盘报告生成器 | writing-expert | 🟡 P1 | `.trae/skills/review-reporter/` |
| **@backend-developer** | | | | |
| `dev-scribe` | 开发书记员主入口 | backend-developer | 🔴 P0 | `.trae/skills/dev-scribe/` |
| `case-collector` | 案例采集器 | backend-developer | 🔴 P0 | `.trae/skills/case-collector/` |
| `case-retriever` | 案例检索器（FTS5） | backend-developer | 🔴 P0 | `.trae/skills/case-retriever/` |
| `cost-tracker` | 成本追踪器 | backend-developer | 🟡 P1 | `.trae/skills/cost-tracker/` |
| `error-guard` | 错误预防卫士 | backend-developer | 🔴 P0 | `.trae/skills/error-guard/` |
| `backend-dev-sop` | 后端实现标准化 | backend-developer | 🔴 P0 | `.trae/skills/backend-dev-sop/` |
| `pattern-miner` | 模式挖掘器 | backend-developer | 🟡 P1 | 待建（>=100条数据后） |
| `paddle-ocr` | PaddleOCR 文字识别调用 | backend-developer | 🟡 P1 | `.trae/skills/paddle-ocr/` |
| **@frontend-developer** | | | | |
| `frontend-component` | 前端组件开发 | frontend-developer | 🔴 P0 | 中枢仓库 `frontend-component` |
| `frontend-design` | 融合版前端设计主技能（Anthropic+Impeccable+taste+ui-ux-pro-max） | frontend-developer | 🔴 P0 | 中枢仓库 `frontend-design` |
| `react-best-practices` | React/Next.js 最佳实践（Vercel） | frontend-developer | 🟡 P1 | 中枢仓库 `react-best-practices` |
| `figma-implement-design` | Figma 设计→生产代码 | frontend-developer | 🟡 P1 | 中枢仓库 `figma-implement-design` |
| `web-design-guidelines` | Web 界面规范审查（Vercel） | frontend-developer | 🟡 P1 | 中枢仓库 `web-design-guidelines` |
| **@qa-engineer** | | | | |
| `case-verifier` | 案例质量验证 | qa-engineer | 🟡 P1 | `.trae/skills/case-verifier/` |
| `playwright-skill` | Playwright 测试实战（TestDino） | qa-engineer | 🟡 P1 | 中枢仓库 `playwright-skill` |
| `kane-cli` | AI 友好浏览器验证层 | qa-engineer | 🟢 P2 | 中枢仓库 `kane-cli` |
| `integration-test` | 全链路集成测试（待建） | qa-engineer | 🟢 P2 | 待建 |
| `project-code-review` | 项目定制化代码审查（待建） | qa-engineer | 🟢 P2 | 待建 |
| **@architect** | | | | |
| `architecture-review` | 架构评审与ADR撰写 | architect | 🔴 P0 | `.trae/skills/architecture-review/` |
| `gh-address-comments` | PR 评审评论自动处理 | architect | 🟡 P1 | 中枢仓库 `gh-address-comments` |
| **@solution-consultant** | | | | |
| `vacuum-discovery` | 真空发现SOP（YAML模板） | solution-consultant | 🔴 P0 | `backend/sop/templates/vacuum-discovery.yaml` |
| `project-enhancer` | LLM 项目能力增强器 — 将 GitHub 等外部项目集成到本地的全自动流水线 | solution-consultant | 🔴 P0 | `.trae/skills/project-enhancer/` |
| **@devops-engineer** | | | | |
| `deploy-sop` | 部署标准化 | devops-engineer | 🟡 P1 | `.trae/skills/deploy-sop/` |
| `gh-fix-ci` | GitHub Actions CI 自动修复 | devops-engineer | 🟡 P1 | 中枢仓库 `gh-fix-ci` |
| **@pm** | | | | |
| `requirements-analyst` | 需求分析/PRD | pm | 🟡 P1 | `.trae/skills/requirements-analyst/` |
| **🟢 引用中枢仓库的 Skill** | | | | |
| `db-migration` | 数据库迁移 | backend-developer | 🟢 引用 |
| `write-tests` | 编写测试 | qa-engineer | 🟢 引用 |
| `playwright-cli` | 浏览器E2E测试 | qa-engineer | 🟢 引用 |
| `deploy-check` | 部署前检查 | devops-engineer | 🟢 引用 |
| `TRAE-code-review` | 代码审查 | qa-engineer | 🟢 引用 |
| `TRAE-security-review` | 安全审查 | qa-engineer | 🟢 引用 |
| `open-source-research` | 开源调研 | technical-researcher | 🟢 引用 |
| `tech-selection` | 技术选型 | technical-researcher | 🟢 引用 |
| `feasibility-assessment` | 可行性评估 | solution-consultant | 🟢 引用 |
| `solution-planning` | 方案规划 | solution-consultant | 🟢 引用 |
| `requirements-clarification` | 需求澄清 | solution-consultant | 🟢 引用 |
| `api-design` | API 设计 | architect | 🟢 引用 |
| `trae-local-model-setup` | Trae 本地模型接入 | backend-developer | 🟢 已安装 |
| `writing-expert` | 文档写作 | writing-expert | 🟢 引用 |
| `code-review` | 代码评审 | architect | 🟢 引用 |

### Skill 动态调优机制

**三阈值触发**：
| 阈值 | 条件 | 动作 |
|:----:|------|------|
| 新问题 | 某类请求第1次走generic-task兜底 | 记录到 Dispatch Table 候选 |
| 3次验证 | 同类请求第3次走generic-task兜底 | 自动触发 vacuum-discovery SOP |
| Sprint复盘 | 每 Sprint 结束时 | 评估每个 Skill 成功率 |

**Skill 成功率评估**：
- 每次 Sprint 结束时，writing-expert 评估每个 Skill 的调用成功/失败比
- < 80% → 标记迭代（修改 SKILL.md 的 SOP 或触发条件）
- 连续 2 个 Sprint < 60% → 该 Skill 废弃，由 writing-expert 写 obsidian-km 归档

**真空行为检测与回填**：
- 当 skill-orchestrator 降级到 `generic-task` 时，即生成一个"候选条目"
- 同一 task_id/intent 被 generic-task 处理 >= 3 次 → 触发 vacuum-discovery SOP
- vacuum-discovery 的 enrich-catalog 步骤自动回填：
  - Dispatch Table 新增一行
  - Skill Coverage Matrix 更新
- 详见 `backend/sop/templates/vacuum-discovery.yaml`

### Agent → Skill 映射速查
| Agent | 主 Skill | 次 Skill | Fallback |
|-------|---------|---------|----------|
| `solution-consultant` | `solution-planning` | `feasibility-assessment`, `requirements-clarification`, `project-enhancer` | `generic-task` |
| `architect` | `api-design`, `architecture-review` | `code-review`, `gh-address-comments` | `generic-task` |
| `backend-developer` | `backend-dev-sop` | `db-migration`, `dev-scribe`, `paddle-ocr`, `mcp-tool-call`, `capability-invoke` | `generic-task` |
| `frontend-developer` | `frontend-component`, `frontend-design` | `react-best-practices`, `figma-implement-design`, `web-design-guidelines` | `generic-task` |
| `qa-engineer` | `write-tests` | `playwright-cli`, `playwright-skill`, `web-design-guidelines`, `kane-cli`, `case-verifier` | `generic-task` |
| `technical-researcher` | `open-source-research` | `tech-selection` | `generic-task` |
| `writing-expert` | `writing-expert` | `memory-handover-writer`, `review-reporter` | `generic-task` |
| `pm` | `requirements-analyst` | — | `generic-task` |
| `devops-engineer` | `deploy-sop` | `deploy-check`, `gh-fix-ci` | `generic-task` |
