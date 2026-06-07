# @weight: 9 | @owner: pm | @ttl: 1_sprint | @monitor_point: sprint_burndown

# Sprint 16（已关闭）→ Sprint 17（已关闭）→ Sprint 18（进行中）

# 最后同步：2026-06-05

---

## Sprint 16 状态（已关闭）

Sprint 16 在 2026-06-02 已关闭，交付 7/7 任务全部完成。

### 验证结果
- 后端测试：382 passed, 0 failed
- 前端构建：pnpm build 0 error（636 modules）

---

## Sprint 17（已关闭）— 项目管理"状态演变视图"改造

**规划时间**：2026-06-03
**完成时间**：2026-06-03
**规划者**：产品经理
**方案来源**：
- [docs/project-page-redesign.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/docs/project-page-redesign.md)（状态演变视图改造方案）
- 架构决策 [decisions.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/.trae/memory/decisions.md) §D-PROJECT-PAGE-001
- AI 工程顾问技术推理报告（三层洞察架构：叙事→状态→模式）
**核心方向**：将项目管理页面从"事件流驱动"改造为"状态演变视图"，让用户看到项目从初始状态经过每个指令的演变过程

### 设计概要

核心变化：
1. **新增 Instruction（指令）聚合层** — 将每个 session 的第一个 prompt 视为一个指令，整轮对话+文件变更归入该指令的变更集
2. **新增 Phase（阶段）划分** — 按 milestone 事件自动划分项目阶段
3. **状态快照链** — 每个指令完成后生成 `before_state → after_state` 快照 + diff
4. **三栏布局** — 左侧阶段导航 | 中间演变时间线 | 右侧文件变更全景

### 调度序列

```
Phase 1（后端·P0）
  T-1701 @Architect → T-1702 @Backend → T-1703/1704/1705 @Backend（并行可优化）
                                        ↓
Phase 2（前端·P0）                      Phase 1.5（后端迁移）
  T-1706 @Frontend（独立启动）           T-1705 @Backend（旧数据迁移）
       ↓
  T-1707 @Frontend（依赖 T-1704 API）
       ↓
  T-1708 @Frontend
       ↓
Phase 3（验证）
  T-1709 @QA（后端回归）+ T-1710 @QA（前端构建）
```

| 任务 | Phase | 前置 |
|:----:|:-----:|:----:|
| T-1701 | P0 | — |
| T-1702 | P0 | T-1701 |
| T-1703 | P0 | T-1702 |
| T-1704 | P0 | T-1702 |
| T-1705 | P0 | T-1702 |
| T-1706 | P0 | — |
| T-1707 | P0 | T-1704, T-1706 |
| T-1708 | P0 | T-1707 |
| T-1709 | P0 | T-1703~T-1705 |
| T-1710 | P0 | T-1708 |

---

### T-1701（@Architect）— Instructions + Phases 数据模型设计 + ADR 更新

**背景**：改造方案引入了 `instructions` 和 `phases` 两张新表，并需要扩展 `lifeline_events`。原 ADR D-PROJECT-PAGE-001 未覆盖新数据模型，需要补充架构决策。

**文件**：
- 更新 `.trae/memory/decisions.md`（新增 ADR 条目）
- 更新 `docs/project-page-redesign.md`（如有设计变更）
- 输出 API 接口契约（5 个新端点的请求/响应定义）

**输入**：
- [docs/project-page-redesign.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/docs/project-page-redesign.md) §3.4-3.5

**产出**：
1. ADR 记录：instructions/phases 表设计的架构决策
2. API 契约：5 个新端点的请求/响应数据结构定义
3. 数据模型最终版 SQL Schema（含索引策略）

**验收标准**：
1. ADR 写入 decisions.md，包含选型理由和备选方案
2. API 契约与现有 `/api/v1/projects` 风格一致
3. 数据结构覆盖：指令聚合、阶段划分、状态快照、文件变更全景

---

### T-1702（@Backend）— [DB-MIGRATION] 新增 instructions/phases 表 + lifeline_events 扩展

**背景**：需要创建新表并修改已有表结构，支持指令聚合和阶段划分。

**文件**：
- `backend/project_manager/store.py`（新增表创建 + 索引）
- `backend/project_manager/models.py`（新增 Pydantic 模型）

**变更**：
1. 新增 `instructions` 表（含 before_state/after_state/state_diff）
2. 新增 `phases` 表（含 status/sequence/milestone_event_id）
3. 扩展 `lifeline_events` 表：ALTER TABLE 加 instruction_id / phase_id 列
4. models.py 新增 Instruction / Phase / StateSnapshot Pydantic 模型

**验收标准**：
1. 表创建 SQL 与 [docs/project-page-redesign.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/docs/project-page-redesign.md) §3.4 一致
2. 后端启动时自动建表（无需手动 migration）
3. 现有测试全部通过（零回归）

---

### T-1703（@Backend）— 实现指令聚合 + 状态快照函数

**背景**：核心聚合逻辑。将扁平的 session + prompt 数据聚合成"指令"单元，并计算项目在任意时间点的状态快照。

**文件**：
- `backend/project_manager/store.py`（新增聚合函数）
- `backend/project_manager/aggregator.py`（**新增**：指令聚合器）

**实现**：
1. `aggregate_instructions(project_id)` — 扫描 session 的 prompts，以每个 session 的第一个 prompt 为指令起点
2. `compute_project_state(project_id)` — 计算项目当前快照：文件数/模块分布/功能清单/变更统计
3. `compute_state_diff(before, after)` — 计算两个状态的差异摘要
4. `record_instruction(project_id, session_id)` — session 结束时自动触发指令记录

**聚合规则**：
- 同一个 session 的第一个 prompt → 指令的 summary（取前 100 字）
- 该 session 后续 prompts → 归入该指令的对话
- 该 session 关联的 file_changes → 归入该指令的变更集
- 指令完成时（session end）→ 生成 before_state / after_state / state_diff

**验收标准**：
1. 单个 session 的多轮对话正确聚合成 1 个 instruction
2. 状态快照包含文件数/模块分布/变更统计
3. 状态 diff 准确反映"新增/修改/删除"的文件列表
4. 单元测试覆盖正常路径和空数据路径

---

### T-1704（@Backend）— 新增 5 个聚合层 API 端点

**背景**：前端需要聚合后的数据来展示演变时间线、阶段导航、文件全景。

**文件**：
- `backend/api/server.py`（新增端点）

**端点**：

| 方法 | 端点 | 返回 |
|:----:|------|------|
| GET | `/api/v1/projects/{id}/timeline` | 正向演变时间线（指令聚合列表） |
| GET | `/api/v1/projects/{id}/phases` | 阶段列表（含状态/指令数/里程碑） |
| GET | `/api/v1/projects/{id}/file-changes` | 文件变更全景（按路径聚合+变更次数） |
| GET | `/api/v1/projects/{id}/state` | 项目当前状态快照 |
| GET | `/api/v1/projects/{id}/instructions` | 指令列表（含 before/after 状态） |

**验收标准**：
1. 5 个端点均返回正确数据格式
2. timeline 端点支持 `?direction=forward|reverse` 参数
3. 无数据时返回空列表而非错误
4. 单元测试覆盖正常路径

---

### T-1705（@Backend）— 旧数据迁移脚本

**背景**：已有项目数据没有 instruction 和 phase 划分，需要迁移脚本自动回填。

**文件**：
- `scripts/migrate-instructions.py`（**新增**：迁移脚本）

**实现**：
1. 扫描所有已有项目的 sessions + prompts
2. 按聚合规则生成 instruction 记录
3. 按 milestone 事件生成 phase 划分
4. 生成状态快照回填到 instructions 表

**验收标准**：
1. 迁移后每个已有项目的 session 都有对应的 instruction 记录
2. 迁移脚本可重复执行（幂等）
3. 迁移不影响已存在的 lifeline_events 数据

---

### T-1706（@Frontend）— 目录化拆分 + 5 个 hooks

**背景**：当前 Projects.tsx 511 行包含 2 个组件，需要拆为目录结构方便后续开发。

**文件**：
- 新建 `frontend/src/pages/Projects/` 目录
- 拆分 `Projects.tsx` → 目录内组件
- 新增 5 个 custom hooks

**组件清单**（拆分用，非全部新建）：
- `Projects/index.tsx` — 导出入口
- `Projects/Projects.tsx` — 项目列表页（增强卡片）
- `Projects/ProjectDetail.tsx` — 容器（三栏布局主干）
- `Projects/components/ProjectHeader.tsx` — 项目全景栏
- `Projects/hooks/useProject.ts` — 项目元信息
- `Projects/hooks/usePhases.ts` — 阶段列表
- `Projects/hooks/useInstructions.ts` — 指令列表
- `Projects/hooks/useTimeline.ts` — 演变时间线
- `Projects/hooks/useFileChanges.ts` — 文件变更全景

**验收标准**：
1. 拆分后功能等价（不破坏现有路由和功能）
2. pnpm build 0 error
3. 每个组件 ≤ 100 行，每个 hook ≤ 80 行

---

### T-1707（@Frontend）— 三栏布局 + 演变时间线

**背景**：核心 UI 改造。将当前的两栏布局改为三栏，中间栏展示指令级的演变时间线。

**文件**：
- `Projects/ProjectDetail.tsx`（改为三栏布局容器）
- `Projects/components/PhaseNav.tsx`（**新增**：左侧阶段导航）
- `Projects/components/TimelineView.tsx`（**新增**：状态演变时间线）
- `Projects/components/InstructionCard.tsx`（**新增**：指令卡片）

**布局**：

```
┌──────────────────────────────────────────────────────┐
│  ProjectHeader（全景栏：名称/状态/总指令数/文件变更数）    │
├──────────┬───────────────────────────────────────────┤
│ PhaseNav  │  TimelineView                             │
│ (左侧)    │  (中间·正向时间线)                          │
│           │  ┌── InstructionCard #1                   │
│ Phase 1   │  │  指令摘要 → 对话数 → 变更数 → 状态变迁    │
│  ✅ 完成   │  ├── InstructionCard #2                   │
│ Phase 2   │  │  指令摘要 → 对话数 → 变更数 → 状态变迁    │
│  🔄 进行中  │  └── InstructionCard #3                   │
│ Phase 3   │                                            │
│  ⏳ 待开始  │  [正向演变] [倒序查看] 切换                  │
├──────────┴───────────────────────────────────────────┤
│  右侧（Tab切换）：文件变更全景 / 基线管理                  │
└──────────────────────────────────────────────────────┘
```

**验收标准**：
1. 三栏布局正确渲染，响应式不溢出
2. 演变时间线展示指令卡片序列（正向默认）
3. 左侧阶段导航高亮当前阶段，点击滚到对应区域
4. 正向/倒叙切换按钮正常切换时间线方向
5. pnpm build 0 error

---

### T-1708（@Frontend）— 状态对比视图 + 指令展开

**背景**：用户需要看到每个指令前后的状态变化，以及完整的对话/文件变更详情。

**文件**：
- `Projects/components/InstructionExpand.tsx`（**新增**：指令展开详情）
- `Projects/components/StateDiffView.tsx`（**新增**：前后状态对比）

**实现**：
1. InstructionExpand：点击指令卡片展开，展示完整对话轮次 + 关联文件变更
2. StateDiffView：指令前 vs 指令后的状态对比（文件数/模块/功能）
3. 展开/收起动画过渡

**验收标准**：
1. 点击指令卡片展开/收起流畅
2. 状态对比视图清晰展示"前→后"的变化
3. 文件变更在指令展开中正确展示列表
4. pnpm build 0 error

---

### T-1709（@QA）— Phase 1 后端回归验证

**范围**：
- 后端测试：`python -m pytest tests/ -x --tb=no -q`，零 failed
- 新表创建验证：instructions/phases 表存在，lifeline_events 有 instruction_id/phase_id 列
- 指令聚合验证：新创建的项目 session 正确生成 instruction 记录
- 状态快照验证：compute_project_state() 返回结构化状态摘要
- API 验证：5 个新端点返回正确数据结构
- 旧数据迁移验证：已有项目的 instruction 回填成功

**验收标准**：全部子项通过

---

## Sprint 19（进行中）— MCP 工具层 + 能力中心 + 三层级联落地

**规划时间**：2026-06-05
**规划者**：产品经理
**方案来源**：
- [docs/ecc-optimization-rationale.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/docs/ecc-optimization-rationale.md)（ECC 批判性论证修正路线图）
- [decisions.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/.trae/memory/decisions.md) §D-CAPABILITY-HUB-001（能力中心架构决策）
- Sprint 18 交付状态：Headroom 集成已完成

**核心方向**：
1. **MCP 工具层** — 将后端核心能力包装为 MCP 工具，让 Trae AI 可直接调用（5-7 个核心工具）
2. **能力中心** — 实现 Capability Hub 后端，注册 PaddleOCR 能力
3. **三层级联落地** — vacuum-discovery SOP 模板 + generic-task Skill 回填

### 调度序列

```
Phase 1（P0 · MCP 工具层）
  T-1901 @Architect → T-1902 @Backend → T-1903 @Backend → T-1904 @Backend
                                              ↓
Phase 2（P0 · 三层级联落地）                  Phase 1.5（能力中心实现）
  T-1905 @Backend（vacuum-discovery.yaml）    T-1903（复用 T-1902 的 MCP 基础设施）
  T-1906 @Writing（回填 Dispatch Table）
       ↓
Phase 3（验证）
  T-1907 @QA（后端回归）+ T-1908 @QA（前端构建）
```

### 任务表

| 任务 | 负责人 | 前置 | 预估 |
|:----:|:------:|:----:|:----:|
| T-1901 | @Architect | — | 1h |
| T-1902 | @Backend | T-1901 | 2h |
| T-1903 | @Backend | T-1902 | 2h |
| T-1904 | @Backend | T-1903 | 1h |
| T-1905 | @Backend | — | 0.5h |
| T-1906 | @Writing | T-1905 | 0.5h |
| T-1907 | @QA | T-1902~T-1905 | 0.5h |
| T-1908 | @QA | — | 0.5h |

---

### T-1901（@Architect）— MCP 工具层架构设计 + ADR

**背景**：ECC 批判性论证指出，当前体系缺少 MCP 工具层——Trae AI 只能通过文本描述理解后端能力，不能直接调用。需要设计 MCP Server 架构，将核心后端能力包装为可调用工具。

**文件**：
- 更新 `.trae/memory/decisions.md`（新增 ADR 条目）
- 更新 `docs/api-contracts.md`（MCP 工具接口契约）

**设计要点**：
- 首批 5-7 个核心工具：scribe_search、sop_status、cost_stats、cache_stats、capability_invoke、project_state、pattern_hints
- 架构模式：同进程插件（复用 FastAPI 基础设施）或独立进程（不阻塞主请求）
- 与现有 Decorator 模式（CachedProvider/CompressedProvider）一致的设计风格

**验收标准**：
1. ADR 写入 decisions.md，包含选型理由和备选方案
2. 工具接口契约明确输入/输出类型
3. 覆盖 5-7 个核心工具的接口定义

---

### T-1902（@Backend）— MCP Server 核心框架（5-7 个工具）

**背景**：根据 T-1901 的架构设计，实现 MCP Server 核心框架。

**文件**：
- `backend/mcp/__init__.py`
- `backend/mcp/server.py`（MCP Server 主入口）
- `backend/mcp/tools/`（工具目录）
- `backend/mcp/config.py`（MCP 配置）
- `backend/config.yaml`（新增 mcp 配置节）

**验收标准**：
1. 5-7 个核心工具可被 Trae AI 调用
2. 工具调用不阻塞主请求
3. 现有测试全部通过

---

### T-1903（@Backend）— 能力中心（Capability Hub）后端实现

**背景**：按 ADR D-CAPABILITY-HUB-001 实现能力中心后端模块。

**文件**：
- `backend/capability/__init__.py`
- `backend/capability/registry.py`
- `backend/capability/router.py`
- `backend/capability/health.py`
- `backend/capability/models.py`
- `backend/capability/store.py`
- `backend/capability/deploy/__init__.py`
- `backend/capability/deploy/docker.py`
- `backend/capability/deploy/process.py`
- `backend/capability/deploy/remote.py`
- `backend/api/server.py`（新增 6 个端点）
- `backend/config.yaml`（新增 capability 配置节）

**验收标准**：
1. 能力注册表支持 CRUD
2. 能力路由器支持协议转换和后端调用
3. 健康检查调度器按间隔轮询
4. 6 个 API 端点返回正确数据
5. 现有测试全部通过

---

### T-1904（@Backend）— PaddleOCR 注册到能力中心 + 验证

**背景**：PaddleOCR Serving 已部署在 localhost:9435，需要注册到能力中心并验证调用链路。

**文件**：
- `backend/config.yaml`（capability.capabilities 新增 paddle-ocr 条目）

**操作**：
1. 在 config.yaml 中注册 paddle-ocr 能力
2. 启动后端，验证能力中心自动检测到 PaddleOCR
3. 调用 POST /api/v1/capabilities/paddle-ocr/invoke 验证 OCR 识别

**验收标准**：
1. PaddleOCR 在能力列表中显示为 online
2. OCR 调用返回正确识别结果
3. 调用记录写入 capability_calls 表

---

### T-1905（@Backend）— vacuum-discovery.yaml 模板 + generic-task Skill

**背景**：三层级联架构的真空发现 SOP 模板仍为待建状态，需要创建最小可用版本。

**文件**：
- `backend/sop/templates/vacuum-discovery.yaml`（**新增**）

**模板内容**（5 步）：
1. **analyze-input** — solution-consultant 分析输入，提取领域/目标/约束
2. **generate-hypotheses** — 生成 2-3 个执行假设（含置信度）
3. **propose-to-user** — 提交假设让用户选择确认
4. **execute-confirmed-path** — architect 按确认方向生成正式任务
5. **enrich-catalog** — writing-expert 回填 Dispatch Table 和 Skill Coverage Matrix

**验收标准**：
1. YAML 格式正确，SOPEngine 可加载
2. 5 个步骤定义完整，步骤间依赖关系明确
3. 每个步骤有明确的负责 Agent 和产出物

---

### T-1906（@Writing）— 回填 Dispatch Table + 更新 project_rules.md

**背景**：真空发现 SOP 的回填步骤需要将新发现的请求类型注册到 Dispatch Table。

**文件**：
- `.trae/rules/project_rules.md`（更新 Dispatch Table）

**验收标准**：
1. Dispatch Table 新增真空发现回填的条目
2. 更新 handover.md 记录变更

---

### T-1907（@QA）— Phase 1+2 后端回归验证

**范围**：
- 后端测试：`python -m pytest tests/ -x --tb=no -q`，零 failed
- MCP 工具调用验证
- 能力中心 CRUD + 调用验证
- PaddleOCR 集成验证
- vacuum-discovery.yaml 模板加载验证

**验收标准**：全部子项通过

---

### T-1908（@QA）— 前端构建验证

**范围**：
- 前端构建：`cd frontend && pnpm build`，零 error

**验收标准**：pnpm build 0 error

---

### T-1710（@QA）— Phase 2 前端构建验证

**范围**：
- 前端构建：`cd frontend && pnpm build`，零 error
- 页面路由：`/projects` 和 `/projects/:id` 正常访问
- 三栏布局：阶段导航 + 演变时间线 + 文件全景正确渲染
- 指令展开：点击指令卡片展开/收起正常
- 状态对比：前后状态对比视图展示正确
- 正向/倒叙切换：按钮功能正常

**验收标准**：全部子项通过

---

---

---

## Sprint 18（进行中）— Headroom Token 压缩集成（二期：修复 + 启用）

**规划时间**：2026-06-05
**规划者**：产品经理
**方案来源**：
- Sprint 18 一期完成 Headroom 集成（T-1801~T-1804）
- [docs/headroom-compression-analysis.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/docs/headroom-compression-analysis.md)（完整分析报告）
- [.trae/memory/decisions.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/.trae/memory/decisions.md) §D-REASONING-CENTER-001（推理中枢模式 ADR）
- AI Engineering Consultant 技术推理报告（P11-L13 生产检查清单 + P14-L36 安全边界）

**核心方向**：修复分析发现的 P0 问题 → 启用压缩 → 回归验证 → 生产监控
**调度序列**：
```
Phase 1（P0 修复）
  T-1805 @Backend → T-1806 @Backend（可并行）
       ↓
Phase 2（启用 + 验证）
  T-1807 @Backend → T-1808 @QA
```

### 任务表

| 任务 | 负责人 | 前置 | 预估 | 关键 Skill |
|:----:|:------:|:----:|:----:|:----------:|
| T-1805 | @Backend | — | 小 | `skill-production-checklist` |
| T-1806 | @Backend | — | 小 | — |
| T-1807 | @Backend | T-1805, T-1806 | 小 | `skill-cost-patterns` |
| T-1808 | @QA | T-1807 | 小 | — |

---

### T-1805（@Backend）— 修复 #8: `compress()` 同步调用改为异步（run_in_executor）

**背景**：`HeadroomCompressor._compress_with_headroom()` 中 `_headroom_compress()` 是同步 CPU 密集调用，阻塞事件循环。启用压缩后在高并发场景下会串行化所有请求。

**问题位置**：`backend/headroom/compressor.py` L245 `result = _headroom_compress(messages, config=cfg)`

**修复方法**：
```python
import asyncio
# before: result = _headroom_compress(messages, config=cfg)
# after:
result = await asyncio.to_thread(_headroom_compress, messages, cfg)
```

**Skill 使用**：加载 `skill-production-checklist`，运行"异步安全"检查项，确认所有同步调用都已包装。

**验收标准**：
1. 压缩请求不再阻塞事件循环（并行请求验证）
2. Headroom 单元测试 18 passed
3. 全量回归 503 passed

---

### T-1806（@Backend）— 修复 #11: `is_available()` 参数传递

**背景**：`CompressedProvider.is_available()` 声明了 `model: str = None` 参数但不传递，限制了未来扩展。

**问题位置**：`backend/headroom/compressed_provider.py` L131-L133

**修复方法**：
```python
# before: return await self.inner.is_available()
# after:
return await self.inner.is_available(model=model)
```

**验收标准**：
1. `is_available()` 正确透传 model 参数
2. 现有单元测试全部通过

---

### T-1807（@Backend）— 启用压缩 + 验证效果（config.yaml enabled=true）

**背景**：当前 `headroom.enabled: false`，压缩未生效。需要在修复 P0 问题后启用并验证压缩效果。

**改动文件**：`backend/config.yaml`（设置 `headroom.enabled: true`）

**验证内容**：

| 场景 | 预期 |
|:----:|------|
| 短文本（<500 token） | 不压缩，响应正常 |
| 长文本（>500 token） | 压缩生效，日志输出"压缩完成" |
| 系统 prompt | 不被压缩（安全边界） |
| 工具调用 | 跳过压缩（安全边界） |
| Streaming | 压缩后 stream 正常返回 |
| 多轮对话 | 仅历史轮次被压缩，最新 2 轮保留 |

**Skill 使用**：
- 加载 `skill-cost-patterns`，计算启用压缩后的 Token 节省预估（基于日均 Token 用量）
- 输出压缩 ROI 报告：`压缩比 % / 延迟增加 ms / 日均节省 $`

**验收标准**：
1. 所有验证场景通过
2. 日志正确输出压缩统计（`压缩完成: N 条 | token X→Y (-Z, W%) | Tms`）
3. 全量回归 503 passed

---

### T-1808（@QA）— 回归验证：压缩启用后 autorunning 行为不变

**背景**：启用压缩后必须保证 Trae 通过 autoRunning 调用的所有场景不受影响。

**验证范围**：
- 回归测试全量：`python -m pytest tests/ -x --tb=no -q`
- autorunning 主流程：短文本 / 长文本 / 代码 / 工具调用 / streaming
- 压缩日志验证：每次请求的压缩效果有记录
- 安全边界验证：system/tool_calls 不被压缩
- 无压缩时的 fallback：headroom-ai 不可用时自动降级

**验收标准**：全部子项通过

---

---

## Sprint 19（规划中）— Headroom 稳定性加固 + 意图感知

**规划时间**：2026-06-05
**规划者**：产品经理
**方案来源**：
- [docs/headroom-compression-analysis.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/docs/headroom-compression-analysis.md)（P1 问题清单）
- Sprint 18 交付状态：P0 修复完成 + 压缩已启用

**核心方向**：修复 P1 问题，让压缩功能在边界场景下稳定可靠
**调度序列**：
```
Phase 1（压缩器加固）
  T-1909 @Backend → T-1910 @Backend → T-1911 @Backend（可并行）
       ↓
Phase 2（安全边界增强）
  T-1912 @Backend → T-1913 @Backend（可并行）
       ↓
Phase 3（验证）
  T-1914 @QA
```

### 任务表

| 任务 | 负责人 | 前置 | 预估 | 关键 Skill |
|:----:|:------:|:----:|:----:|:----------:|
| T-1909 | @Backend | — | 中 | `scope-contract` |
| T-1910 | @Backend | — | 小 | — |
| T-1911 | @Backend | — | 中 | — |
| T-1912 | @Backend | — | 中 | `scope-contract` |
| T-1913 | @Backend | — | 小 | — |
| T-1914 | @QA | T-1909~T-1913 | 小 | — |

---

### T-1909（@Backend）— 修复 #1: `_compress_text` 增加 diff/patch 格式保护

**背景**：`_compress_text` 的"保留开头 60% + 结尾 40%"截断策略会破坏 diff/patch 格式完整性。如果消息内容被识别为 diff/patch 格式，应改用保留 diff hunk 结构的压缩方式。

**问题位置**：`backend/headroom/compressor.py` `_compress_text()`

**修复方法**：
1. 添加 diff/patch 格式检测（检测 `---`, `+++`, `@@` 特征）
2. 对 diff 内容：保留每个 hunk 的上下文行和变更行，压缩连续不变的上下文行
3. 对非 diff 内容：保持现有截断策略

**Skill 使用**：加载 `scope-contract`，为 `_compress_text` 定义正式的安全边界契约：
- "文本压缩只适用于纯自然语言文本"
- "代码 diff / 补丁 / 结构化数据走专用压缩策略"

**验收标准**：
1. diff 格式内容被正确识别和保护
2. 非 diff 文本压缩不受影响
3. 单元测试覆盖 diff 和普通文本两个路径

---

### T-1910（@Backend）— 修复 #2: JSON 被 markdown 包裹时正确识别

**背景**：`_compress_local` 检测 JSON 的条件是 `content.strip().startswith("{")`，如果 JSON 被 markdown 代码块包裹（````json...````），会误走 `_compress_text` 截断，产生语法无效的 JSON。

**问题位置**：`backend/headroom/compressor.py` `_compress_local()` L278

**修复方法**：
1. 在判断 JSON 之前，先去除 markdown 代码块标记（````json 和 ````）
2. 支持 ` ```json `、` ``` `、` ```javascript ` 三种包裹格式
3. 如果提取后的内容是有效 JSON，走 `_compress_json` 而非 `_compress_text`

**验收标准**：
1. 被 markdown 包裹的 JSON 被正确识别为 JSON 类型
2. 压缩后生成语法有效的 JSON
3. 单元测试覆盖带包裹和不带包裹两种路径

---

### T-1911（@Backend）— 修复 #3: `_compress_code` 保留 decorator 和类型注解

**背景**：`_compress_code` 压缩后如果行数仍超限，直接截断前 `min_lines` 行，会砍掉文件末尾的函数定义。同时，`@decorator` 和类型注解行应被保留。

**问题位置**：`backend/headroom/compressor.py` `_compress_code()`

**修复方法**：
1. 改为以函数/类为单位的保留策略：保留每个函数的签名和至少第一行实现
2. 保留以 `@` 开头的 decorator 行
3. 保留类型注解行（含 `: ` 和 `->`）
4. 截断时从"尾部函数"开始截，不破坏最前面的 import 和全局定义

**验收标准**：
1. 压缩后的代码保留完整的函数签名和 decorator
2. 类型注解不被删除
3. 单元测试覆盖 Python / JS / Go 三种语言的代码压缩

---

### T-1912（@Backend）— 修复 #6: 轮次保护策略增加内容长度感知

**背景**：当前 `_KEEP_LATEST_ROUNDS = 2` 基于消息位置判断，不感知内容长度。用户在 4+ 轮前粘贴的长代码可能在后续轮次中被压缩破坏。

**问题位置**：`backend/headroom/compressor.py` L182-L185

**修复方法**：
1. 将保护策略从"基于轮次位置"改为"内容重要性感知"
2. 检测消息中含有大段代码（>500 chars 的代码块），标记该消息为"高保护优先级"
3. 高保护优先级的消息不受 `keep_latest_rounds` 限制，始终不被压缩

**Skill 使用**：加载 `scope-contract`，更新压缩安全边界契约：
- "长代码消息（>500 chars 连续代码行）不可被压缩"
- "工具调用返回的 JSON 数据（>1000 chars）不可被本地压缩器压缩"

**验收标准**：
1. 长代码消息在 5+ 轮后仍保持完整
2. 普通文本消息按正常轮次保护逻辑
3. 单元测试覆盖长代码和短文本两个路径

---

### T-1913（@Backend）— 修复 #9: headroom-ai 版本锁定 + API 兼容性适配层

**背景**：headroom-ai 在 0.21.x 中频繁发布，API 可能变化。当前代码直接使用内部 API（`CompressConfig`），升级后可能崩溃。

**修复方法**：
1. `requirements.txt`/`pyproject.toml` 锁定 `headroom-ai>=0.21.0,<0.22.0`
2. 在 `compressor.py` 中添加 `_check_headroom_api()` 兼容性检查函数，启动时验证 API 可用
3. 如果 API 不兼容，自动降级到本地压缩器（`_HEADROOM_AVAILABLE = False`）

**验收标准**：
1. 版本锁定配置正确
2. API 兼容性检查在启动时执行
3. API 不兼容时自动降级（日志记录，不抛异常）

---

### T-1914（@QA）— 压缩模块全量回归验证（含边界场景）

**背景**：P1 修复涉及 5 个文件修改，需全量回归验证。

**验证范围**：

| 维度 | 验证点 |
|:----:|--------|
| 回归 | `python -m pytest tests/ -x --tb=no -q` |
| diff 保护 | diff 格式内容不被截断破坏 |
| JSON 识别 | markdown 包裹的 JSON 走 JSON 压缩路径 |
| 代码压缩 | decorator / 类型注解 / 函数签名正确保留 |
| 轮次保护 | 长代码消息在 5+ 轮后保持完整 |
| 版本兼容 | headroom-ai API 不兼容时自动降级 |

**验收标准**：全部子项通过

---

**设计要点**：
- CompressedProvider 包裹 RouterProvider，与 CachedProvider 使用相同的 Decorator 模式
- 压缩时机：chat()/chat_stream() 调用前压缩 messages
- 压缩范围：仅 user/tool 角色的消息，跳过 system 消息
- 跳过条件：token < 500 或有工具调用
- CompressedProvider 在 CachedProvider 外层（先压缩后缓存）

**验收标准**：
1. 4 个文件创建完毕，导入无错误
2. HeadroomConfig 正确从 config.yaml 加载
3. CompressedProvider 正确包裹 RouterProvider
4. 压缩逻辑正确处理消息角色过滤

---

### T-1802（@Backend）— 修改 config.yaml 和 providers/__init__.py

**背景**：配置层和 Provider 工厂需要适配 Headroom 集成。

**文件**：
- `backend/config.yaml` — 新增 headroom 配置节
- `backend/providers/__init__.py` — 在 create_providers() 中包裹 CompressedProvider

**设计要点**：
- config.yaml 新增 headroom 节（默认 disabled）
- providers/__init__.py 中：`router = CompressedProvider(router, headroom_config)`（条件包裹）
- 不修改 server.py 主流程

**验收标准**：
1. config.yaml 加载后 HeadroomConfig 正确解析
2. headroom.enabled=false 时，CompressedProvider 透传不压缩
3. headroom.enabled=true 时，请求经过压缩后路由
4. 现有测试全部通过

---

### T-1803（@Backend）— 安装依赖 + 测试

**背景**：安装 headroom-ai 库并验证集成正确性。

**操作**：
1. `pip install headroom-ai`
2. 运行后端测试：`python -m pytest tests/ -x --tb=no -q`
3. 手动验证：启动后端，发送请求确认压缩生效

**验收标准**：
1. headroom-ai 安装成功
2. 后端测试 0 failed
3. 压缩功能 enabled/disabled 切换正常

---

### T-1804（@QA）— 回归验证

**范围**：
- 后端测试：`python -m pytest tests/ -x --tb=no -q`，零 failed
- Headroom 默认 disabled：确认 autorunning 行为完全不变
- Headroom enabled：确认压缩生效且响应格式不变
- 工具调用场景：确认有工具调用时跳过压缩
- 短 prompt 场景：确认 token < 500 时跳过压缩

**验收标准**：全部子项通过
