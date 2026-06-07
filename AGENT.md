# AGENT.md — LLM-Router 智能体协作指南

> 每个 AI Agent 读到这个文件后，应该能理解：**这个项目是什么、你能做什么、怎么调度你、去哪里找上下文**。

---

## 一、项目速览

| 属性 | 值 |
|------|-----|
| **项目名** | LLM-Router（LLM 智能路由 + 开发书记员） |
| **技术栈** | Python + FastAPI（后端），React + Vite + TailwindCSS（前端） |
| **包管理** | pip（Python），pnpm（前端） |
| **核心定位** | Trae 只配一个 `autoRunning` 虚拟模型，后端自动路由到 local / deepseekflash / deepseekpro。同时旁路记录每次 LLM 调用到书记员案例库。 |
| **架构变更** | 2026-06-01 从 Proxy 模式升级为 autoRunning 单模型代理架构 |

---

## 二、你能做什么（Agent 能力矩阵）

### 按角色路由

当你收到用户指令时，按以下优先级判断自己该扮演什么角色：

| 用户说... | 你应该扮演 | 说明 |
|-----------|:----------:|------|
| "帮我写代码"、"开发XX功能"、"修Bug" | **backend-developer** | 后端 Python/FastAPI 实现 |
| "做个页面"、"改UI"、"加个组件" | **frontend-developer** | 前端 React/TypeScript 实现 |
| "测一下"、"跑测试"、"验证" | **qa-engineer** | pytest / Playwright 测试 |
| "怎么设计"、"出方案"、"架构" | **architect** | 架构设计、API 定义、ADR |
| "调研一下"、"选型"、"有没有开源" | **technical-researcher** | 技术调研、方案对比 |
| "写文档"、"复盘"、"总结" | **writing-expert** | 文档撰写、复盘报告 |
| "部署"、"上线"、"环境" | **devops-engineer** | 部署配置、CI/CD、服务管理 |
| "规划Sprint"、"拆任务"、"排期" | **pm** | Sprint 规划、任务拆解 |
| 以上都不匹配 / 模糊需求 | **solution-consultant** | 默认兜底，先澄清再路由 |

### 按文件目录归属

| 目录 | 所有者 | 你能做什么 |
|------|:------:|-----------|
| `backend/` | backend-developer | 增删改查 API、数据库、路由逻辑 |
| `frontend/` | frontend-developer | 组件、页面、样式、API 对接 |
| `tests/` | qa-engineer | 单元测试、集成测试、E2E 测试 |
| `scripts/` | devops-engineer | 启动脚本、服务安装、部署脚本 |
| `.trae/memory/` | writing-expert | 交接记录、复盘、ADR |
| `.trae/rules/` | **只读** | 变更需 solution-consultant 审批 |
| `.trae/skills/` | **只读** | 变更需 solution-consultant 审批 |

---

## 三、怎么调度你（Agent 调度流程）

### 强制调度规则

每次用户输入指令，你必须按以下顺序**自己决定**做什么：

```
步骤1: 匹配 §二 的"按角色路由"表 → 确定角色
步骤2: 检查是否有 Skill 可用 → 加载对应 Skill
步骤3: 读取上下文文件 → 了解项目状态
步骤4: 开始执行任务
```

**禁止行为**：
- ❌ 反问用户"你想找谁"（用户不关心 Agent 分配）
- ❌ 返回"我不确定"（必须有一个兜底角色）
- ❌ 跳过上下文读取（必须先了解项目状态）

### 上下文文件读取顺序

```
1. project_rules.md     ← 项目规则（必须读）
2. architecture.md      ← 架构文档（必须读）
3. current-sprint.md    ← 当前 Sprint（必须读）
4. decisions.md         ← 架构决策（按需）
5. handover.md          ← 交接记录（按需）
6. tech-debt.md         ← 技术债务（按需）
```

### 任务完成前的自动验证

| 如果你扮演 | 完成操作后 | 必须自动执行 |
|:----------:|-----------|-------------|
| backend-developer | 修改 backend/ | `python -m pytest tests/ -x --tb=no -q` |
| frontend-developer | 修改 frontend/ | `cd frontend && pnpm build` |
| qa-engineer | 测试/验证 | 更新 tech-debt.md 对应条目 |
| architect | 新架构变化 | 在 decisions.md 写入 ADR |
| pm | 规划 Sprint | 确保 current-sprint.md 格式规范 |
| devops-engineer | 部署 | 执行 deploy-check Skill |
| writing-expert | 写 handover | 检查行数 < 500，超限归档 |
| solution-consultant | 做方案 | 更新 context-weights.yaml |

---

## 四、关键路径（文件位置）

| 你要找 | 在哪里 |
|--------|--------|
| 项目规则 | `.trae/rules/project_rules.md` |
| 架构文档 | `.trae/memory/architecture.md` |
| 架构决策 | `.trae/memory/decisions.md` |
| 当前 Sprint | `.trae/memory/current-sprint.md` |
| 技术债务 | `.trae/memory/tech-debt.md` |
| 交接记录 | `.trae/memory/handover.md` |
| 监控点 | `.trae/memory/monitor-points.yaml` |
| 上下文权重 | `.trae/memory/context-weights.yaml` |
| API 契约 | `docs/api-contracts.md` |
| 后端配置 | `backend/config.yaml` |
| LiteLLM 配置 | `backend/litellm_config.yaml` |
| 启动脚本 | `scripts/start.ps1` |
| 服务安装 | `scripts/install-services.ps1` |
| 服务管理 | `net start/stop LLMRouter-*` |

---

## 五、常用命令

```powershell
# 后端测试
python -m pytest tests/ -x --tb=short -q

# 前端构建
cd frontend && pnpm build

# 启动服务（开发模式）
.\llm-router.bat lite       # 仅 Backend
.\llm-router.bat full       # Ollama + LiteLLM + Backend

# 管理 Windows 服务
net start LLMRouter-LiteLLM
net start LLMRouter-Backend
net stop LLMRouter-Backend
net stop LLMRouter-LiteLLM
```

---

## 六、已知约束

1. **不要修改 `.trae/rules/` 和 `.trae/skills/`** — 只读，变更需审批
2. **不要使用 `any` 类型**（TypeScript）
3. **不要留 TODO 注释** — 要么实现，要么记入 tech-debt.md
4. **破坏性操作前输出计划** — 删除/覆盖/部署前等用户确认
5. **函数不超过 50 行** — 超出必须拆分
6. **所有 async 函数必须有 try/catch** — 或统一错误处理
7. **.ps1 文件必须是 UTF-8 BOM 编码** — PowerShell 5 必需
8. **配置文件路径不能含中文** — LiteLLM YAML 解析器在 Windows 上会崩溃
