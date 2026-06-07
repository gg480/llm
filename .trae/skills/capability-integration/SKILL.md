---
name: capability-integration
description: 开源能力本地集成。从 GitHub 等开源平台发现项目，按四角赋能体系全流程接入本地开发环境，涵盖调研→架构→注册→部署→归档。当需要将外部开源项目集成到本地开发体系时调用。
dependency:
  skills:
    - open-source-research
    - tech-selection
    - api-design
    - db-migration
    - backend-dev-sop
    - write-tests
    - deploy-check
    - memory-handover-writer
  specs:
    - 四角赋能体系-架构蓝图（Obsidian）
    - decisions.md
    - architecture.md
---

# 开源能力本地集成 —— Capability Integration

## 任务目标

- **本 Skill 用于**：将 GitHub 等平台的开源项目完整集成到本地四角赋能体系中，使项目成为 llm 能力中心的一个可调用能力
- **能力包含**：
  - 从用户一句话需求出发，自动完成调研 → 架构决策 → 注册部署 → 测试验证 → 知识归档全流程
  - 按四角赋能体系（llm → skill → test-exper → Obsidian）的职责分工调度对应 Agent
  - 集成完成后，该能力可通过 MCP 工具或能力中心 API 被直接调用
- **触发条件**：用户提出"把 GitHub 上的 XX 项目集成到本地"、"接入 XX 能力"、"试试 XX 开源项目"

## 四角赋能体系参考

本 Skill 严格遵循 [四角赋能体系-架构蓝图](file:///D:/001ob/个人/2-领域/AI开发体系/四角赋能体系-架构蓝图.md) 定义的四个角色分工：

| 角色 | 位置 | 在本流程中的职责 |
|------|------|----------------|
| **llm（中枢网关）** | `d:\02工作\llm` | 能力注册、MCP 工具封装、案例采集、调用链路追踪 |
| **skill（知识中枢）** | `d:\02工作\skill` | 集成经验沉淀为可复用 Skill、技能上下文生成 |
| **test-exper（关门测试）** | `d:\02工作\test-exper` | E2E 测试、回归验证、失败自动生成新案例 |
| **Obsidian（记忆持久层）** | `D:\001ob\个人` | 关键决策归档、集成经验归档 |

## 核心概念：三级集成深度

集成不是"装上跑通"就完了，按深度分三级：

| 级别 | 名称 | 含义 | 完成标志 |
|:----:|------|------|---------|
| L1 | **可用** | 项目能在本地跑起来，可通过能力中心调用 | 注册到 llm 能力中心，健康检查在线 |
| L2 | **可管** | 集成到 MIP 总览，有开机自启、健康监控、一键启停 | MIP 面板可管理，错误自动告警 |
| L3 | **可复用** | 集成经验提炼为 Skill，沉淀到 skill 项目和 Obsidian | skill 目录有对应 SKILL.md，Obsidian 有归档笔记 |

**默认目标：L2**。只有当该项目后续可能被反复集成或对多项目有用时，才需要走到 L3。

## 核心流程（6 步）

```
用户："把 GitHub 上的 XX 项目集成进来"
  │
  ▼
┌──────────────────────────────────────────────────────────┐
│ Step 1: 调研评估（technical-researcher）                  │
│  输出：调研报告 + 集成可行性评估                          │
│  耗时：~30min（轻量）/ ~2h（深度）                        │
├──────────────────────────────────────────────────────────┤
│ Step 2: 架构决策（architect）                             │
│  输出：集成方案 + ADR（如需）                            │
│  耗时：~15min                                             │
├──────────────────────────────────────────────────────────┤
│ Step 3: 注册部署（backend-developer）                     │
│  输出：能力注册到 llm + 部署脚本 + 健康检查              │
│  耗时：~1-3h（取决于项目复杂度）                         │
├──────────────────────────────────────────────────────────┤
│ Step 4: 测试验证（qa-engineer）                           │
│  输出：E2E 测试 + 回归验证 + 失败案例自动采集           │
│  耗时：~30min                                             │
├──────────────────────────────────────────────────────────┤
│ Step 5: 知识沉淀（writing-expert）                        │
│  输出：Skill 沉淀到 skill 项目 + Obsidian 归档           │
│  耗时：~30min                                             │
├──────────────────────────────────────────────────────────┤
│ Step 6: 交接记录（writing-expert）                        │
│  输出：handover.md 条目更新 + 决策记录                   │
│  耗时：~10min                                             │
└──────────────────────────────────────────────────────────┘
```

---

## 各步骤详细 SOP

### Step 1: 调研评估 —— @technical-researcher

**输入**：用户需求描述（"把 XX 项目集成进来"）

**动作**：

```
1.1 项目信息采集
  ├─ 读取 GitHub 仓库 README / 文档 / 许可证
  ├─ 确认技术栈（语言、框架、依赖）
  ├─ 确认对外接口（CLI / HTTP API / SDK / Python 包）
  └─ 确认运行环境要求（OS、内存、GPU、Python 版本）

1.2 集成可行性评估
  ├─ 技术兼容性：与本机技术栈（Python FastAPI + Windows）是否兼容
  ├─ 集成难度：L1/L2/L3 分别需要多少工作量
  ├─ 维护成本：项目活跃度、版本发布频率、API 稳定性
  └─ 许可证合规：MIT/Apache/GPL 等是否允许本地集成

1.3 输出调研报告
```

**输出**：结构化调研报告，包含：

```yaml
project:
  name: "项目名"
  repo: "GitHub URL"
  tech_stack: ["Python", "FastAPI"]
  interface_type: "HTTP API"  # CLI / HTTP / SDK / Python包
  license: "MIT"
integration:
  feasibility: "high"  # high / medium / low
  l1_effort: "30min"   # L1 可用
  l2_effort: "1h"      # L2 可管
  l3_effort: "2h"      # L3 可复用
  risks: ["Windows 兼容性问题"]
recommendation: "建议集成到能力中心，走 L2"
```

**Skill 引用**：加载 `open-source-research`、`feasibility-assessment`

---

### Step 2: 架构决策 —— @architect

**输入**：Step 1 的调研报告

**动作**：

```
2.1 确定集成模式
  ┌─ 已有 HTTP API → 注册为 capability（配置远程代理）
  ├─ Python 包     → 注册为 capability（同进程调用 或 子进程管理）
  ├─ CLI 工具      → 包装为 capability（process 部署适配器）
  └─ 其他          → 自定义适配器

2.2 设计能力注册信息
  ├─ 能力名称、版本、描述
  ├─ 输入参数 Schema（JSON Schema）
  ├─ 输出参数 Schema
  └─ 健康检查路径（如适用）

2.3 决策记录
  ├─ 是否需要新增数据库表？
  ├─ 是否需要新增 MCP 工具？
  ├─ 是否需要修改 config.yaml？
  └─ 是否需要新增 deploy 适配器？
```

**输出**：
- 集成方案摘要（直接写入对接开发任务）
- 如需重大架构变更 → 写入 ADR 到 `decisions.md`
- 能力注册表和 API 契约

**Skill 引用**：加载 `api-design`、`architecture-review`

---

### Step 3: 注册部署 —— @backend-developer

**输入**：Step 2 的集成方案

**动作**：

```
3.1 环境准备
  ├─ 安装项目依赖（pip install / npm install 等）
  ├─ 验证本地可运行
  └─ 配置开机自启（如适用）

3.2 注册到能力中心
  ├─ 编辑 config.yaml → capability.capabilities 新增条目
  │   name, type(docker/process/remote), endpoint, health_check_path
  ├─ 如有自定义逻辑 → 新增 deploy 适配器
  │   backend/capability/deploy/{name}_adapter.py
  └─ 能力中心自动发现 → 健康检查在线

3.3 MCP 工具封装（可选，L2 以上）
  ├─ 在 backend/mcp/tools.py 中新增工具函数
  ├─ 工具签名：输入 → 调用能力中心 → 输出
  └─ 注册到 ToolRegistry

3.4 项目总览接入（L2）
  ├─ 前端 MIP 面板新增项目卡片
  ├─ 端口探活 + HTTP health check
  └─ 一键启停脚本
```

**输出**：
- 能力已注册且健康检查 online
- 配置变更已提交
- 对应测试可运行

**Skill 引用**：加载 `backend-dev-sop`、`db-migration`（如需要）

---

### Step 4: 测试验证 —— @qa-engineer

**输入**：Step 3 已完成部署

**动作**：

```
4.1 集成测试
  ├─ 调用能力中心 API 验证注册成功
  ├─ 调用能力功能验证（典型的输入→输出）
  ├─ 健康检查验证
  └─ 错误场景验证（服务不可用时的降级）

4.2 回归验证
  ├─ python -m pytest tests/ -x --tb=no -q，零 failed
  └─ pnpm build（如涉及前端变更），零 error

4.3 测试案例自动采集
  ├─ 测试通过案例 → cases 表（mode: auto）
  └─ 测试失败案例 → cases 表（标记未通过，触发后续修复）
```

**输出**：测试报告（通过/失败 + 覆盖率）

**Skill 引用**：加载 `write-tests`、`case-collector`

---

### Step 5: 知识沉淀 —— @writing-expert

**输入**：Step 1-4 的完整产出

**动作**：

```
5.1 判断是否走 L3（可复用）
  条件：
  ├─ 该项目后续可能被反复集成？→ 是 → L3
  ├─ 该集成经验对其他项目有价值？→ 是 → L3
  ├─ Step 1 评估为 L3 深度？→ 是 → L3
  └─ 以上皆否 → 只走 L2，跳过 5.2

5.2 Skill 沉淀到 skill 项目（L3 专属）
  ├─ 在 d:\02工作\skill\.trae\skills\ 下创建 {name}-skill/SKILL.md
  ├─ 内容：该能力的操作手册，供其他 Agent 调用时参考
  └─ 更新 skill 项目的项目注册表

5.3 Obsidian 归档
  ├─ 关键决策、技术选型理由 → 归档到 Obsidian
  ├─ 集成过程踩坑记录 → 归档到 Obsidian
  └─ 后续维护注意事项 → 归档到 Obsidian
```

**输出**：
- L3 时：skill 项目新增 SKILL.md + Obsidian 笔记
- L2 时：仅 Obsidian 笔记

**Skill 引用**：加载 `writing-expert`、`obsidian-km`

---

### Step 6: 交接记录 —— @writing-expert

**输入**：全流程完成

**动作**：

```
6.1 更新 handover.md
  ├─ 新增条目：集成了什么能力、集成级别、涉及文件
  └─ 每条 ≤ 15 行

6.2 更新 decisions.md（如有架构决策）
  └─ ADR 格式：背景、决策、备选方案、理由

6.3 通知相关方
  └─ 向 project_rules.md 的技能体系表新增条目（如走 L3）
```

**输出**：handover.md 条目 + 可选 ADR

**Skill 引用**：加载 `memory-handover-writer`

---

## 调度序列

```
用户："把 XX 项目集成进来"
  │
  ├─ 方案评估阶段
  │   ├─ @technical-researcher → Step 1（调研）
  │   └─ @architect → Step 2（架构决策）
  │
  ├─ 执行阶段
  │   └─ @backend-developer → Step 3（注册部署）
  │       └─ 如需数据库变更 → × db-migration
  │
  ├─ 验证阶段
  │   └─ @qa-engineer → Step 4（测试验证）
  │       └─ 测试失败 → 回退 Step 3 修复
  │
  └─ 归档阶段
      ├─ @writing-expert → Step 5（知识沉淀）
      └─ @writing-expert → Step 6（交接记录）
```

## 调用示例

### 示例 1：集成 PaddleOCR（已有能力参考）

```
用户："把 PaddleOCR 集成进来"
  │
  Step 1: @technical-researcher
  → PaddleOCR 已有 Docker 镜像，HTTP API 接口，MIT 许可证
  → 可行性：high，L1 预估 30min

  Step 2: @architect
  → 集成模式：Docker 容器 + 远程代理适配器
  → 能力名称：paddle-ocr，端口 9435
  → ADR 更新：D-CAPABILITY-HUB-001

  Step 3: @backend-developer
  → config.yaml 新增 paddle-ocr 条目
  → deploy/remote.py 复用（已有 remote 适配器）
  → 能力中心自动发现成功

  Step 4: @qa-engineer
  → 调用 POST /api/v1/capabilities/paddle-ocr/invoke 验证
  → 回归测试通过

  Step 5: @writing-expert
  → L2 集成（PaddleOCR 已有 paddle-ocr Skill）
  → 仅归档到 Obsidian

  Step 6: @writing-expert
  → handover.md 新增条目
```

### 示例 2：集成一个新的 AI 能力（从零开始）

```
用户："试试那个叫 Screenshot-to-Code 的项目"
  │
  Step 1: @technical-researcher
  → 调研：abi/screenshot-to-code，Python + OpenAI API
  → 可行性：medium（依赖 OpenAI API key），L2 预估 2h

  Step 2: @architect
  → 集成模式：本地进程管理（process 适配器）
  → 能力名称：screenshot-to-code，端口 9450
  → 需要新增 deploy/process.py 适配器

  Step 3: @backend-developer
  → 安装依赖 + 配置环境变量
  → 新增 deploy/screenshot_to_code_adapter.py
  → 注册到能力中心 + MCP 工具

  Step 4: @qa-engineer
  → 端到端测试（截图→代码）
  → 回归测试通过

  Step 5: @writing-expert
  → 判断：后续可能反复使用 → L3
  → 在 skill 项目创建 screenshot-to-code-skill/SKILL.md
  → Obsidian 归档集成经验

  Step 6: @writing-expert
  → handover.md + decisions.md 更新
```

## 验收标准

- [ ] Step 1 产出结构化调研报告（含可行性评估）
- [ ] Step 2 产出集成方案（含能力注册信息）
- [ ] Step 3 能力注册成功，健康检查 online
- [ ] Step 3 MIP 面板可管理（L2 以上）
- [ ] Step 4 后端回归测试 0 failed
- [ ] Step 4 测试案例已采集到 cases 表
- [ ] Step 5（L3）skill 项目有对应 SKILL.md
- [ ] Step 5 Obsidian 有归档笔记
- [ ] Step 6 handover.md 已更新
- [ ] 全流程耗时不超过预估的 1.5 倍

## 不做的边界

- 不做需要修改项目核心运行环境的集成（如要求系统级驱动）
- 不做未经许可证审查的集成
- 不做需要 GPU 但本机无 GPU 的集成（除非用户明确要求）
- 不做需要购买第三方付费服务的集成（除非用户明确要求）
- 不强制走 L3 — L2 是默认目标，L3 需判断后执行
