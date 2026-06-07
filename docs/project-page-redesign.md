# 项目管理页面改造方案：从"事件流"到"状态演变视图"

## 1. 用户真实需求分析

### 用户原话

> "基于生成式开发的理解，输入进项目的是我的指令，指令是修改项目的整体生命线，但是整个项目是如何基于这个对话流改动的，是怎么到达现在这个状态的要展现出来"

### 需求拆解

用户的核心诉求不是"看对话记录"，而是 **看项目如何一步步演变到现在**。这里有几个关键洞察：

| 用户说的 | 本质需求 |
|----------|---------|
| "输入进项目的是我的指令" | 用户视角的原子操作不是"一次对话"，而是"一个指令/需求" |
| "指令是修改项目的整体生命线" | 每个指令都改变了项目状态，页面要展现的是**状态变迁**而非事件堆积 |
| "怎么到达现在这个状态的" | 需要一条清晰的**演变路径**，类似 git log 的 commit 链 |
| "展现出来" | 信息需要结构化、可视化，而非平铺列表 |

### 与当前实现的对比

| 维度 | 当前实现（事件流） | 用户想要的（状态演变） |
|------|------------------|---------------------|
| 核心单元 | lifeline_event（事件） | instruction → state_transition（指令→状态变迁） |
| 组织方式 | 时间倒序平铺 | 正向演变路径，阶段划分 |
| 信息粒度 | 每个事件独立 | 指令→对话→文件变更→状态变化 的完整链路 |
| 项目概览 | 基础元信息卡片 | 项目全景图（当前状态、关键指标、演进阶段） |
| 时间感 | 看到"发生了什么" | 看到"从什么变成什么，为什么变" |

---

## 2. 当前实现不足的详细诊断

### 2.1 数据模型层面

当前数据模型的核心问题：**事件和状态没有分离**。

```sql
-- 当前：事件表只有 event_type，没有"前状态→后状态"的变迁记录
CREATE TABLE lifeline_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT NOT NULL,       -- prompt_sent / file_change / decision / milestone / note
    description TEXT NOT NULL,
    -- 缺少：before_state / after_state / state_diff
);
```

**缺失的关键字段**：
- 没有 `project_state` 表记录项目在任意时间点的整体状态快照
- 没有 `state_transition` 表记录"从状态A→状态B"的变迁（含变更原因）
- 没有 `instruction` 实体将用户的"一个指令"聚合为更高层级的单元

### 2.2 后端 API 层面

| 缺失能力 | 影响 |
|----------|------|
| 无项目状态快照 API | 无法获取项目在任意时间点的状态摘要 |
| 无变迁链路 API | 前端只能拿到扁平事件列表，无法构建"指令→对话→变更→状态"的树形链路 |
| 无阶段/里程碑聚合 API | 无法按阶段分组展示 |
| 无文件变更聚合 API | 无法回答"这个项目改动了哪些文件"这类问题 |

### 2.3 前端展示层面

| 问题 | 具体表现 |
|------|---------|
| **缺乏项目全景** | 详情页顶部只有基础元信息（ID/来源/版本），没有项目当前状态摘要（总指令数/总文件变更/当前阶段/健康度） |
| **事件平铺无聚合** | 500 条 lifeline 事件按时间倒序排列，用户无法一眼看出"这个项目现在处于什么阶段" |
| **指令链路断裂** | 一个用户指令可能产生多次对话、多个文件变更，但这些事件在 lifeline 中是独立的扁平条目，没有"从属于同一个指令"的聚合关系 |
| **无正向演变路径** | 时间倒序展示适合"查看最新动态"，但不适合"理解演变过程"。用户需要正向时间线才能看清"从初始状态一步一步变成现在" |
| **无状态对比** | 用户无法看到"这个文件从什么变成什么"、"这个功能从不存在到存在"的对比 |
| **信息密度低** | 每条事件只展示类型/描述/时间，缺乏结构化摘要（如文件变更不显示该 prompt 总共改了多少文件） |

---

## 3. 改造方案

### 3.1 核心设计理念：从"事件流"到"状态演变视图"

改造后的页面围绕三个核心概念重新组织：

```
指令（Instruction）          用户的一次完整意图表达
  ├── 对话（Conversation）    为实现该指令产生的多轮对话
  │     ├── prompt_1         → 文件变更 A, B
  │     ├── prompt_2         → 文件变更 C
  │     └── prompt_3         → 文件变更 D, E
  └── 状态变迁（Transition）  该指令完成后，项目状态从 X 变为 Y
        ├── 新增文件: ...
        ├── 修改文件: ...
        └── 删除文件: ...
```

### 3.2 页面结构

#### 3.2.1 项目列表页（改造后）

保持现有卡片布局，每张卡片增加：

```
┌─────────────────────────────────────────────┐
│ 项目名称                           [状态标签]│
│ 项目描述（2行截断）                          │
│                                              │
│ 阶段进度条：███░░░░░░░░ 25%                  │
│ 当前阶段：需求分析                           │
│ 总指令数：12  |  文件变更：47  |  最后活跃：2h前│
│ 创建时间：2026-06-01                         │
└─────────────────────────────────────────────┘
```

**新增字段**：
- 阶段进度条（基于 milestones 自动计算）
- 当前阶段名称
- 总指令数（聚合后的 instruction 计数）
- 文件变更总数

#### 3.2.2 项目详情页（改造后）

采用 **三栏布局**：

```
┌─────────────────────────────────────────────────────────┐
│  项目名称  |  状态  |  当前阶段  |  总指令数  |  文件变更数  │  ← 项目全景栏
├──────────┬──────────────────────────────────────────────┤
│          │                                              │
│  阶段导航  │  状态演变时间线                              │
│          │                                              │
│  Phase 1  │  ┌── 指令 #1: "添加用户登录功能"            │
│  需求分析  │  │  2026-06-01 10:00                        │
│  (3指令)  │  │  ├─ 对话: 5 轮                           │
│  ✅ 完成  │  │  ├─ 文件变更: +3 (auth.py, login.tsx...) │
│          │  │  └─ 状态: 新增登录模块, 修改路由配置      │
│  ───────  │  │                                          │
│  Phase 2  │  ├── 指令 #2: "实现 JWT 令牌验证"           │
│  核心开发  │  │  2026-06-01 11:30                        │
│  (5指令)  │  │  ├─ 对话: 8 轮                           │
│  🔄 进行中 │  │  ├─ 文件变更: +2, ~1 (auth.py, ...)    │
│          │  │  └─ 状态: 登录模块完成, 新增令牌验证      │
│  ───────  │  │                                          │
│  Phase 3  │  ├── 指令 #3: "添加权限管理"                │
│  测试优化  │  │  2026-06-02 09:00                        │
│  (0指令)  │  │  ...                                     │
│  ⏳ 待开始 │  │                                          │
│          │  └──────────────────────────────────────      │
│          │                                              │
│          │  文件变更全景                                 │
│          │  ┌──────────────────────────────────────┐    │
│          │  │  src/auth/auth.py      ++++++  (6次) │    │
│          │  │  src/pages/login.tsx   +++    (3次)  │    │
│          │  │  src/config.py         ~      (1次)  │    │
│          │  └──────────────────────────────────────┘    │
│          │                                              │
├──────────┴──────────────────────────────────────────────┤
│  底部：基线管理 | 导出 | 删除项目                       │
└─────────────────────────────────────────────────────────┘
```

### 3.3 关键信息组织方式

#### 3.3.1 指令（Instruction）聚合层

这是本次改造的核心新概念。当前数据模型中，lifeline_events 是扁平列表，没有"指令"这个层级。

**聚合规则**：
- 用户在一次对话中发出的第一个 prompt 视为一个"指令"的起点
- 该会话中后续的 prompts（用户的追问、AI 的回复）归入同一个指令
- 该指令关联的所有文件变更归入该指令的"变更集"
- 该指令完成后，生成一个"状态变迁摘要"

**前端展示格式**：

```
指令 #N: "{指令摘要}"
时间: 2026-06-01 10:00
对话轮次: 5
文件变更: +3 文件, -1 文件, ~2 文件
状态变迁: 从"无登录功能" → "基础登录可用"
├── 点击展开对话详情
├── 点击展开文件变更详情
└── 点击查看状态对比
```

#### 3.3.2 阶段（Phase/Milestone）划分

用户需要知道"项目现在到哪了"。阶段应该由里程碑事件自动划分：

- 每个 `milestone` 类型事件标记一个阶段的结束
- 两个 milestone 之间的事件归入同一个阶段
- 没有里程碑的阶段自动标记为"未划分阶段"

**阶段卡片展示**：

```
Phase 2: 核心功能开发
状态: 🔄 进行中
时间: 2026-06-01 ~ 至今
指令数: 5/8 (62.5%)
文件变更: +12, ~4, -1
里程碑: JWT 验证完成 ✅ | 权限管理 ⏳
```

#### 3.3.3 文件变更全景

从项目维度聚合所有文件变更，回答"这个项目改动了哪些文件"：

```
文件变更热力图（按文件路径分组）
┌──────────────────────────────────────┐
│ src/auth/auth.py      ████████  8次  │
│ src/pages/login.tsx   ████      4次  │
│ src/config.py         ██        2次  │
│ src/utils/token.js    █         1次  │
└──────────────────────────────────────┘

点击文件 → 查看该文件的所有变更历史（时间线）
```

#### 3.3.4 状态对比视图

用户需要看到"从什么变成什么"。在每条指令展开时，提供状态对比：

```
指令前状态                       指令后状态
┌──────────────┐               ┌──────────────┐
│ 功能: 无登录  │   ──指令──▶   │ 功能: 登录完成 │
│ 文件: 0个    │               │ 文件: +3个    │
│ 配置: 默认   │               │ 配置: +JWT    │
└──────────────┘               └──────────────┘
```

#### 3.3.5 正向/倒叙切换

默认展示正向时间线（从项目创建到现在），让用户看清演变路径。提供切换按钮：

```
[正向演变] [倒序查看]
```

### 3.4 数据模型扩展

需要在后端新增/修改以下模型：

#### 3.4.1 新增 `instructions` 表

```sql
CREATE TABLE instructions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id TEXT NOT NULL,
    session_id TEXT NOT NULL,
    sequence INTEGER NOT NULL,           -- 项目内指令序号
    summary TEXT NOT NULL,               -- 指令摘要（用户原始输入的前 N 字）
    full_input TEXT NOT NULL,            -- 用户完整输入
    prompt_count INTEGER DEFAULT 0,      -- 该指令产生的 prompt 数
    file_change_count INTEGER DEFAULT 0, -- 该指令产生的文件变更数
    before_state TEXT DEFAULT '{}',      -- 指令前的项目状态快照（JSON）
    after_state TEXT DEFAULT '{}',       -- 指令后的项目状态快照（JSON）
    state_diff TEXT DEFAULT '{}',        -- 状态差异摘要（JSON）
    phase_id INTEGER DEFAULT NULL,       -- 所属阶段
    created_at TEXT,
    FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE,
    FOREIGN KEY(session_id) REFERENCES sessions(id) ON DELETE CASCADE
);
```

#### 3.4.2 新增 `phases` 表

```sql
CREATE TABLE phases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id TEXT NOT NULL,
    name TEXT NOT NULL,                  -- 阶段名称
    sequence INTEGER NOT NULL,           -- 阶段序号
    status TEXT DEFAULT 'pending',       -- pending / active / completed
    milestone_event_id INTEGER DEFAULT NULL,  -- 关联的里程碑事件
    instruction_count INTEGER DEFAULT 0,
    started_at TEXT,
    completed_at TEXT DEFAULT NULL,
    FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
);
```

#### 3.4.3 扩展 `lifeline_events` 表

```sql
ALTER TABLE lifeline_events ADD COLUMN instruction_id INTEGER DEFAULT NULL;
ALTER TABLE lifeline_events ADD COLUMN phase_id INTEGER DEFAULT NULL;
```

#### 3.4.4 新增状态快照生成逻辑

在 `backend/project_manager/store.py` 中新增函数：

```python
def compute_project_state(project_id: str) -> dict:
    """计算项目当前状态快照"""
    # 1. 统计文件变更（按路径聚合，最新状态为准）
    # 2. 统计总指令数 / 已完成阶段数
    # 3. 统计各类型事件分布
    # 4. 返回结构化状态摘要
```

#### 3.4.5 索引策略（最终版）

```sql
-- instructions 表索引
CREATE INDEX IF NOT EXISTS idx_instructions_project ON instructions(project_id);
CREATE INDEX IF NOT EXISTS idx_instructions_session ON instructions(session_id);
CREATE INDEX IF NOT EXISTS idx_instructions_phase ON instructions(phase_id);
CREATE INDEX IF NOT EXISTS idx_instructions_sequence ON instructions(project_id, sequence);

-- phases 表索引
CREATE INDEX IF NOT EXISTS idx_phases_project ON phases(project_id);
CREATE INDEX IF NOT EXISTS idx_phases_sequence ON phases(project_id, sequence);

-- lifeline_events 扩展索引
CREATE INDEX IF NOT EXISTS idx_lifeline_events_instruction ON lifeline_events(instruction_id);
CREATE INDEX IF NOT EXISTS idx_lifeline_events_phase ON lifeline_events(phase_id);
```

**索引说明**：
- `idx_instructions_sequence` 复合索引覆盖 `WHERE project_id=? ORDER BY sequence` 查询，是 timeline 和 instructions 列表的核心查询路径
- `idx_phases_sequence` 同理，覆盖阶段列表的顺序查询
- `idx_lifeline_events_instruction` 和 `idx_lifeline_events_phase` 用于按指令/阶段过滤事件
- 所有索引使用 `IF NOT EXISTS` 保证幂等性

> **最终版说明**：以上 SQL Schema（§3.4.1-3.4.5）为 Sprint 17 的最终数据模型设计，与 ADR D-INSTRUCTION-PHASE-001 一致。接口契约详见 `docs/api-contracts.md §13`。

### 3.5 后端 API 新增/修改

| 方法 | 端点 | 用途 | 优先级 |
|------|------|------|:------:|
| GET | `/api/v1/projects/{id}/timeline` | 获取正向演变时间线（指令聚合） | P0 |
| GET | `/api/v1/projects/{id}/phases` | 获取阶段列表 | P0 |
| GET | `/api/v1/projects/{id}/file-changes` | 获取文件变更全景（按路径聚合） | P0 |
| GET | `/api/v1/projects/{id}/state` | 获取项目当前状态快照 | P0 |
| GET | `/api/v1/projects/{id}/instructions` | 获取指令列表（含状态变迁） | P0 |
| GET | `/api/v1/instructions/{id}` | 获取指令详情（含关联对话+文件变更） | P1 |
| POST | `/api/v1/projects/{id}/phases` | 手动创建阶段（可选） | P2 |

### 3.6 前端组件拆分方案

参考 D-PROJECT-PAGE-001 的目录化拆分方案，但根据本次改造重新调整组件清单：

```
frontend/src/pages/Projects/
├── index.tsx                    # 导出 Projects + ProjectDetail
├── Projects.tsx                 # 项目列表页（增强卡片）
├── ProjectDetail.tsx            # 项目详情页容器（三栏布局）
├── components/
│   ├── ProjectHeader.tsx        # 项目全景栏（名称/状态/指标）
│   ├── PhaseNav.tsx             # 左侧阶段导航
│   ├── TimelineView.tsx         # 状态演变时间线（正向）
│   ├── InstructionCard.tsx      # 单条指令卡片（含状态变迁）
│   ├── InstructionExpand.tsx    # 指令展开详情（对话+文件）
│   ├── StateDiffView.tsx        # 状态对比视图（前/后）
│   ├── FileChangeHeatmap.tsx    # 文件变更全景热力图
│   ├── FileChangeHistory.tsx    # 单文件变更历史
│   ├── BaselineManager.tsx      # 基线管理（从原页面迁移）
│   └── CreateProjectModal.tsx   # 新建项目弹窗
├── hooks/
│   ├── useProject.ts            # 项目元信息
│   ├── useTimeline.ts           # 演变时间线
│   ├── usePhases.ts             # 阶段列表
│   ├── useInstructions.ts       # 指令列表
│   └── useFileChanges.ts        # 文件变更全景
└── types.ts                     # 组件专用类型定义
```

**与 D-PROJECT-PAGE-001 的关系**：
- 复用其目录化拆分思路（单文件 → 目录）
- 但组件清单重新设计，不再使用原来的 12 个组件
- 原有的事件筛选/编辑/删除功能作为指令展开的子功能保留

### 3.7 数据流

```
后端计算层
┌───────────────────────────────────────────────┐
│  compute_project_state()                       │
│  ├─ 聚合文件变更 → 生成文件全景                │
│  ├─ 聚合指令 → 生成演变时间线                  │
│  ├─ 按里程碑划分阶段                          │
│  └─ 生成状态快照 + 状态差异                   │
└───────────────┬───────────────────────────────┘
                │
                ▼
API 层
┌───────────────────────────────────────────────┐
│  GET /api/v1/projects/{id}/timeline           │
│  GET /api/v1/projects/{id}/phases             │
│  GET /api/v1/projects/{id}/file-changes       │
│  GET /api/v1/projects/{id}/state              │
└───────────────┬───────────────────────────────┘
                │
                ▼
前端 Hooks 层
┌───────────────────────────────────────────────┐
│  useTimeline → TimelineView                   │
│  usePhases → PhaseNav                         │
│  useInstructions → InstructionCard            │
│  useFileChanges → FileChangeHeatmap           │
└───────────────┬───────────────────────────────┘
                │
                ▼
UI 层
┌───────────────────────────────────────────────┐
│  ProjectDetail（三栏布局容器）                 │
│  ├─ 左侧：PhaseNav                            │
│  ├─ 中间：TimelineView                        │
│  │     └─ InstructionCard[]                   │
│  │           └─ InstructionExpand             │
│  │                 └─ StateDiffView           │
│  └─ 右侧（Tab切换）：                         │
│        ├─ FileChangeHeatmap                   │
│        └─ BaselineManager                     │
└───────────────────────────────────────────────┘
```

---

## 4. 优先级建议（分阶段实施）

### Phase 1（P0）：数据模型扩展 + 后端聚合层

**目标**：让后端能回答"项目当前状态是什么"和"演变路径是什么"

| 任务 | 预估工时 | 说明 |
|------|:--------:|------|
| 新增 `instructions` 表 + `phases` 表 | 2h | 数据库迁移 |
| 扩展 `lifeline_events` 加 instruction_id/phase_id | 1h | 已有数据的回填脚本 |
| 实现 `compute_project_state()` 状态快照函数 | 3h | 核心聚合逻辑 |
| 实现指令聚合逻辑（session 的第一个 prompt → instruction） | 2h | 聚合算法 |
| 新增 5 个 API 端点（timeline/phases/file-changes/state/instructions） | 3h | 含单元测试 |
| 已有数据迁移脚本（回填 instruction 和 phase） | 2h | 保证现有项目可用 |

**依赖**：无
**验收标准**：后端测试通过，API 返回正确的聚合数据

### Phase 2（P0）：前端组件拆分 + 状态演变视图

**目标**：用户能看到改造后的三栏布局和演变时间线

| 任务 | 预估工时 | 说明 |
|------|:--------:|------|
| 目录化拆分（创建 Projects/ 目录结构） | 1h | 按 3.6 的组件清单 |
| 实现 `ProjectHeader` 全景栏 | 1h | 聚合指标展示 |
| 实现 `PhaseNav` 阶段导航 | 2h | 左侧阶段树 |
| 实现 `TimelineView` + `InstructionCard` | 4h | 核心演变时间线 |
| 实现 `InstructionExpand` + `StateDiffView` | 3h | 指令展开和状态对比 |
| 实现正向/倒叙切换 | 1h | 时间线方向控制 |

**依赖**：Phase 1
**验收标准**：pnpm build 0 error，演变时间线展示正确

### Phase 3（P1）：文件变更全景 + 详情增强

**目标**：用户能从项目维度查看文件变更

| 任务 | 预估工时 | 说明 |
|------|:--------:|------|
| 实现 `FileChangeHeatmap` | 2h | 按文件路径聚合的热力图 |
| 实现 `FileChangeHistory` | 2h | 单文件变更历史时间线 |
| 后端 `GET /api/v1/instructions/{id}` 端点 | 1h | 指令详情 |

**依赖**：Phase 2
**验收标准**：文件全景展示正确，点击文件可查看历史

### Phase 4（P2）：基线管理 + 事件编辑/删除

**目标**：补齐管理能力

| 任务 | 预估工时 | 说明 |
|------|:--------:|------|
| 基线管理组件迁移 | 1h | 从原页面迁移到新布局 |
| 事件编辑/删除功能 | 2h | 指令级别的编辑能力 |
| URL query param 同步 | 1h | 筛选状态可分享 |

**依赖**：Phase 2
**验收标准**：基线 CRUD 正常，编辑/删除操作正确

---

## 5. 与 D-PROJECT-PAGE-001 的关系

| 维度 | D-PROJECT-PAGE-001（原方案） | 本方案（新方案） |
|------|---------------------------|----------------|
| **核心目标** | 解决单文件过大、缺乏筛选编辑 | 解决信息组织方式，展现状态演变 |
| **数据模型** | 不涉及 | 新增 instructions/phases 表 |
| **组件清单** | 12 个组件（事件管理为主） | 10 个组件（状态演变为主） |
| **hooks** | 3 个（useProject/useLifeline/useSessions） | 5 个（新增 useTimeline/usePhases/useInstructions/useFileChanges） |
| **布局** | 两栏（会话列表+事件时间线） | 三栏（阶段导航+演变时间线+文件全景） |
| **后端改动** | 5 个端点（编辑/删除） | 5 个端点（聚合/状态）+ 数据模型扩展 |
| **关系** | 原方案的 Phase 1（组件拆分）可复用 | 但组件清单需要重新设计，hooks 需要新增 |

**建议**：
- 放弃原方案的 Phase 3-7（筛选栏/编辑删除/批量操作等事件管理功能）
- 保留原方案的 Phase 1（目录化拆分思路）但组件清单重新设计
- 保留原方案的 Phase 2（后端端点补齐）但改为本方案的新端点
- 事件编辑/删除降级为 Phase 4（P2），不作为核心功能

---

## 6. 风险与缓解

| 风险 | 概率 | 影响 | 缓解措施 |
|------|:----:|:----:|---------|
| 已有项目数据没有 instruction 划分 | 高 | 中 | 写迁移脚本自动聚合；旧数据展示为"未分组指令" |
| 状态快照计算在数据量大时性能差 | 中 | 低 | 指令完成时增量更新，不实时计算；加 Redis 缓存 |
| 用户习惯从"事件流"到"演变视图"的切换成本 | 中 | 低 | 保留"倒序查看"模式作为过渡；提供切换开关 |
| 三栏布局在窄屏下拥挤 | 低 | 中 | 响应式设计，窄屏自动折叠左侧阶段导航为下拉 |
| 指令聚合边界不清晰（用户可能在一个 session 中发出多个不相关的指令） | 中 | 中 | 提供手动拆分/合并指令的能力（Phase 4） |
