# 交接记录 — LLM-Router
# @weight: 5 (context-weights.yaml)
# @owner: writing-expert
# @ttl: 3_sprints
# @monitor_point: handover_growth
# @max_lines: 500
# 归档策略：超过 500 行自动归档旧 Sprint 到 handover-archive/
# 最后归档：2026-06-04（Sprint 0-11 → sprint-0-11.md，Sprint 12-14 → sprint-12-14.md）

## 2026-06-05 backend-developer — Sprint 18 Headroom 集成

状态：已完成 | 变更：新增 backend/headroom/ 模块（config + compressor + compressed_provider），修改 config.yaml 和 providers/__init__.py | 产出：headroom-ai v0.23.0 已安装，config.yaml 新增 headroom 节（默认 disabled），CompressedProvider Decorator 模式包裹 RouterProvider | 验证：Headroom 单元测试 18 passed，相关模块测试全部通过，回归无新增失败 | 备注：默认 disabled，按需开启；有工具调用时跳过压缩

## 2026-06-05 多角色协作 — Headroom 压缩分析 + 推理中枢设计

状态：已完成
变更：完成 Headroom 压缩功能的全面分析，发现 12 个问题，设计推理中枢模式但评估后决定不实施
产出：
- [docs/headroom-compression-analysis.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/docs/headroom-compression-analysis.md) — 完整分析报告（问题清单 + 架构方案 + 路线图）
- [.trae/memory/decisions.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/.trae/memory/decisions.md) §D-REASONING-CENTER-001 — 推理中枢模式 ADR

## 2026-06-07 project-enhancer + backend-developer — Spec Kit 集成

状态：已完成 | 变更：新建 `.trae/skills/project-enhancer/`（Skill）、`backend/enhancer/spec_kit.py`（集成模块）、`docs/integration/spec-kit/research.md`（调研报告）；安装 spec-kit-mcp + specify-cli；注册 MCP 工具 speckit_call；更新 `decisions.md` D-SPECKIT-001 ADR | 产出：[.trae/skills/project-enhancer/SKILL.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/.trae/skills/project-enhancer/SKILL.md) [docs/integration/spec-kit/research.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/docs/integration/spec-kit/research.md) | 验证：spec-kit-mcp 0.1.0 + specify-cli 0.9.6 已安装，194/195 测试通过 | 备注：方法论借鉴（Constitution + Analyze）暂未实施，列为 P1 待办
- 问题矩阵：P0(2) + P1(5) + P2(4)
- 路线图：Phase 1（当前 Sprint 修复 P0 + 启用压缩）→ Phase 2（下个 Sprint 修复 P1）
- 关键结论：推理中枢模式是过度设计，保持 Decorator 链架构
验证：503 passed, 9 skipped（全量回归通过）
备注：当前 Sprint 需完成 T-1805~T-1808（修复 #8 #11 + 启用压缩 + 回归验证）

## 待接手（按优先级排序）

| 任务 | 负责人 | 文件 | Skill |
|:----:|:------:|------|:-----:|
| T-1805 | @Backend | `backend/headroom/compressor.py` — `compress()` 同步改异步 | `skill-production-checklist` |
| T-1806 | @Backend | `backend/headroom/compressed_provider.py` — `is_available()` 参数传递 | — |
| T-1807 | @Backend | `backend/config.yaml` — 启用压缩 + 验证 | `skill-cost-patterns` |
| T-1808 | @QA | 全量回归验证 | — |

## 2026-06-05 backend-developer — 能力中心（Capability Hub）后端实现 T-1903

状态：已完成 | 变更：新增 backend/capability/ 模块（10 个文件） | 产出：CapabilityRegistry（CRUD+配置加载）、CapabilityRouter（统一调用+协议转换+scribe联动）、HealthScheduler（后台健康检查轮询）、CapabilityStore（SQLite 持久化+3 张表）、deploy/（Docker/Process/Remote 适配器）、config.yaml 新增 capability 节、server.py 新增 6 个 API 端点 + lifespan 初始化 | 验证：模块导入通过，CRUD 测试通过，router 调用验证通过（能力不存在/离线/在线三种场景），stats 查询通过 | 备注：现有测试因 litellm 依赖缺失无法运行（已有问题，非本模块引入）；server.py 的 capability 初始化在 lifespan 中，config.yaml 中 capability.enabled=true 时自动加载 | 通知：@Frontend 前端可对接 6 个新 API 端点（GET /api/v1/capabilities, GET /api/v1/capabilities/{name}, POST /api/v1/capabilities/{name}/invoke, GET /api/v1/capabilities/{name}/health, GET /api/v1/capabilities/calls, GET /api/v1/capabilities/stats）

## 2026-06-05 backend-developer — PaddleOCR 服务化部署
状态：已完成
变更：在 PC 上部署 PaddleOCR Serving 服务，端口 9435
产出：
- `paddleocr-env/` — 独立 Python 虚拟环境（PaddlePaddle 3.2.0 CPU + PaddleOCR 3.6.0 + PaddleX 3.6.1）
- `start_paddleocr.bat` — 开机自启启动脚本
- Windows 任务计划程序 `PaddleOCR-Serving`（用户登录后 30s 自动启动）
验证：健康检查通过，OCR 识别测试通过（登机牌 33 个文本块，含中英文混排）
调用方式：`POST http://localhost:9435/ocr`，`file` 字段传图片 URL 或 base64
备注：能力中心（capability/ 模块）待 Sprint 18 实现后注册此能力

## 2026-06-01 产品经理 — Sprint 15 开工交底

状态：📋 任务已分配
Sprint 15 范围：方向A（6个待建 Skill）+ 方向B（D-007/D-008/D-009 债务修复）
调度序列：Phase 1 @Architect → Phase 2 并行（@skill-creator + @Backend）→ Phase 3 @QA
文件：[current-sprint.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/.trae/memory/current-sprint.md) §Sprint 15

---

## 2026-06-01 系统架构师 — T-1501 6个待建 Skill 内容框架设计完成

状态：✅ 设计完成
变更：
  - 新建 `docs/skill-designs.md`（855 行），涵盖 6 个 Skill 的完整框架设计
  - 每个 Skill 包含：定位/触发条件/5-6 步 SOP（含 [HUMAN-REVIEW] 标注）/TypeScript 输入输出/team-sop 衔接点/验收标准
  - 附录包含 Skill 间依赖关系图 + 文件创建清单
  - decisions.md 新增 ADR D-SKILL-DESIGN-001
设计产出：每个 Skill 的 SOP 步骤数 4-6 步，验收标准 5-6 条，输入输出接口类型完整定义
交接：@skill-creator 可开始并行 T-1502~T-1507；@Backend 可开始 T-1509~T-1511（无前置依赖）

---

## 2026-06-01 backend-developer — Sprint 15 债务修复 (T-1509/T-1510/T-1511)

状态：✅ 已完成
变更：
  - T-1509 D-007: 新增 `_is_all_providers_unavailable()` 和 `PROVIDER_UNAVAILABLE_RESPONSE`；非流式检测 response.error 和异常中的"所有 provider 不可用"返回 503；流式在调用前先检查 `router.is_available()`，不可用时直接 503
  - T-1510 D-008: 新增 `GET /v1/models`，返回 autoRunning + 3 个实际模型（OpenAI 兼容格式）
  - T-1511 D-009: `event_stream_with_scribe` 的 quality_score 从硬编码 0.0 改为调用 evaluator.score 函数根据 latency/token 估算
  - 新增 12 个单元测试覆盖 503/模型列表/评分函数
文件：[server.py](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/backend/api/server.py) [test_api_server.py](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/tests/test_api_server.py)
验证：382 passed, 0 failed（零回归）

### 待接手

| 任务ID | 负责人 | 任务名 | 前置依赖 |
|:------:|:------:|--------|:--------:|
| ✅ T-1501 | @Architect | 6个待建 Skill 内容框架设计 | — 已完成 — |
| ✅ T-1509 | @Backend | 修复 D-007: 503 provider_error | — 已完成 — |
| ✅ T-1510 | @Backend | 修复 D-008: /v1/models 端点 | — 已完成 — |
| ✅ T-1511 | @Backend | 修复 D-009: 流式 quality_score=0 | — 已完成 — |
| T-1502 | @skill-creator | 创建 architecture-review Skill | T-1501 |
| T-1503 | @skill-creator | 创建 backend-dev-sop Skill | T-1501 |
| T-1504 | @skill-creator | 创建 deploy-sop Skill | T-1501 |
| T-1505 | @skill-creator | 创建 requirements-analyst Skill | T-1501 |
| T-1506 | @skill-creator | 创建 case-verifier Skill | T-1501 |
| T-1507 | @skill-creator | 创建 review-reporter Skill | T-1501 |
| T-1508 | @writing-expert | 注册技能体系表+映射表 | T-1502~T-1507 |
| T-1512 | @QA | 全链路回归验证 | T-1508, ✅ T-1509, ✅ T-1510, ✅ T-1511 |

---

## 2026-06-01 qa-engineer — Sprint 15 T-1512 全链路回归验证

状态：✅ 全部通过
验证结果：5/5 全通过
  - ✅ 后端测试：443 passed, 9 skipped（超目标 61）
  - ✅ 债务修复：D-007（503）/ D-008（/v1/models）/ D-009（流式 quality）全部修复
  - ✅ Skill 文件：6 个 SKILL.md 存在且格式正确
  - ✅ 前端构建：pnpm build 0 error（635 modules）
  - ✅ 注册表：6 个 Skill 已全部注册到 project_rules.md
文件：[tech-debt.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/.trae/memory/tech-debt.md)（D-007/D-008/D-009 已标记已解决）

---

## 2026-06-02 backend-developer — 项目管理和基线管理模块

状态：✅ 已完成
变更：
  - 新建 `backend/project_manager/` 模块（__init__.py/models.py/store.py）
  - store.py 复用 scribe/collector 的 _get_db，在 scribe.db 中新增 projects/baselines/project_events 三张表
  - server.py 新增 9 个 /api/v1/projects 端点（CRUD + events + baselines）
  - 项目 ID 格式 proj-{uuid[:8]}，基线 ID 格式 bl-{uuid[:8]}
验证：store 层 CRUD 全部通过 ✅，135 passed, 9 skipped（零回归）
交接：@Frontend 可开始对接 /api/v1/projects 端点的前端页面

---

## 2026-06-02 frontend-developer — 项目管理改造为"开发生命线"视图

状态：✅ 已完成
变更：
  - api.ts 新增 SessionInfo/PromptInfo/FileChangeInfo/LifelineEvent 接口 + 5 个生命线 API 方法（getProjectLifeline/listSessions/getSessionPrompts/getPromptFileChanges/endSession）
  - Projects.tsx 保留列表页；ProjectDetail 从"事件时间线+基线管理" Tab 改为"生命线"视图：顶部项目信息卡片、左侧会话列表（时间倒序/状态/提示词数）、右侧生命线时间轴（选中会话过滤；事件类型彩色色带+图标；点击展开完整提示词和关联文件变更；active 会话可结束）
文件：[api.ts](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/frontend/src/lib/api.ts) [Projects.tsx](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/frontend/src/pages/Projects.tsx)
验证：pnpm build 通过（636 modules, 0 error）

## 2026-06-02 PM — Sprint 16 规划（省成本 + 数据价值兑现）

状态：📋 任务已分配
Sprint 16 范围：方向A（省成本可视化）+ 方向B（数据价值挖掘）+ 方向C（本地模型优化）
核心发现：CachedProvider 已默认启用，无需额外开发
调度序列：Phase 1 @Backend → Phase 2 并行（@Frontend + @Backend + @DevOps）→ Phase 3 @QA
文件：[current-sprint.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/.trae/memory/current-sprint.md) [optimization-discussion-2026-06-02.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/.trae/memory/optimization-discussion-2026-06-02.md)

## 2026-06-02 PM — Sprint 16 关闭（7/7 全部完成）

状态：✅ 已关闭
验证结果：382 passed, 0 failed，前端 build 0 error
变更：
  - T-1601: scripts/batch-import-trae-logs.ps1（批量导入脚本，支持 DryRun/去重/进度保存）
  - T-1602: GET /api/v1/cache/stats + POST /api/v1/cache/clear（缓存统计 API）
  - T-1603: Dashboard 新增缓存命中率卡片（颜色区分高/中/低）
  - T-1604: CaseCollector.count() + _build_pattern_hints 共享函数 + 数据量阈值
  - T-1605: 确认 Q4_K_M 量化版，8 个文件模型名统一为 qwen2.5:7b-q4_K_M
  - T-1606: AlertChecker + GET /api/v1/alerts + POST /api/v1/alerts/thresholds
  - T-1607: 全链路回归验证通过
文件：[current-sprint.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/.trae/memory/current-sprint.md)

---

## 2026-06-03 PM — Sprint 17 规划：项目管理"状态演变视图"改造

状态：📋 任务已分配
Sprint 17 范围：将项目管理页面从"事件流驱动"改造为"状态演变视图"，共 10 个任务（全 P0）
核心设计：新增 Instruction（指令）聚合层 + Phase（阶段）划分 + 状态快照链 + 三栏布局
Phase 1 @Architect → @Backend → Phase 2 @Frontend → Phase 3 @QA
方案来源：[docs/project-page-redesign.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/docs/project-page-redesign.md)
文件：[current-sprint.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/.trae/memory/current-sprint.md)

### 待接手

| 任务ID | 负责人 | 任务名 | 前置依赖 |
|:------:|:------:|--------|:--------:|
| **T-1701** | **@Architect** | **Instructions+Phases数据模型设计+ADR更新** | **—** |
| T-1702 | @Backend | [DB-MIGRATION] 新增 instructions/phases 表 | T-1701 |
| T-1703 | @Backend | 实现指令聚合+状态快照函数 | T-1702 |
| T-1704 | @Backend | 新增 5 个聚合层 API 端点 | T-1702 |
| T-1705 | @Backend | 旧数据迁移脚本 | T-1702 |
| T-1706 | @Frontend | 目录化拆分 + 5 个 hooks | — |
| T-1707 | @Frontend | 三栏布局 + 演变时间线 | T-1704, T-1706 |
| T-1708 | @Frontend | 状态对比视图 + 指令展开 | T-1707 |
| T-1709 | @QA | Phase 1 后端回归验证 | T-1703~T-1705 |
| T-1710 | @QA | Phase 2 前端构建验证 | T-1708 |

## 2026-06-03 backend-developer — T-1702~T-1705 后端改造完成
状态：✅ 已完成 | 变更：
  - T-1702: store.py 新增 instructions/phases 表 + lifeline_events 扩展字段
  - T-1703: aggregator.py 新增指令聚合+状态快照+diff 函数（18 测试）
  - T-1704: server.py 新增 5 个聚合层 API 端点（timeline/phases/file-changes/state/instructions，31 测试）
  - T-1705: scripts/migrate-instructions.py 旧数据迁移脚本（3 项目 2 session 已迁移）
验证：75 passed, 0 failed（新增测试）

## 2026-06-03 frontend-developer — T-1706~T-1708 前端改造完成
状态：✅ 已完成 | 变更：
  - T-1706: Projects.tsx 拆为目录（9 文件）+ 5 个 hooks + api.ts 新增 6 类型+5 方法
  - T-1707: 三栏布局（PhaseNav + TimelineView + FileChangePanel）+ InstructionCard
  - T-1708: StateDiffView 前后状态对比 + InstructionExpand 指令展开详情
验证：pnpm build 0 error（636 modules）

---

## 2026-06-03 系统架构师 — T-1701 Instructions+Phases 数据模型设计 + ADR + API 契约

状态：✅ 设计完成
变更：
  - decisions.md 新增 ADR D-INSTRUCTION-PHASE-001（数据模型设计/指令聚合规则/状态快照/旧数据兼容）
  - api-contracts.md §13 新增 5 个端点契约（timeline/phases/file-changes/state/instructions）
  - project-page-redesign.md §3.4.5 补充索引策略 + 最终版标注
文件：[decisions.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/.trae/memory/decisions.md) [api-contracts.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/docs/api-contracts.md) [project-page-redesign.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/docs/project-page-redesign.md)
交接：@Backend T-1702~T-1705 可开始（数据模型和接口契约已就绪）；@Frontend T-1706 可独立开始（不依赖后端 API）

---

## 2026-06-03 backend-developer — T-1703 指令聚合 + 状态快照函数

状态：✅ 已完成
变更：
  - 新建 `backend/project_manager/aggregator.py`：5 个函数（aggregate_instructions, compute_project_state, compute_state_diff, record_instruction, get_instructions）
  - store.py 新增聚合函数导出（委托到 aggregator）
  - aggregate_instructions：按 session 聚合 prompts 为 instruction，支持幂等性（session_id 去重）
  - compute_project_state：返回 total_files/module_distribution/change_stats/feature_inventory/phase_status
  - compute_state_diff：对比 before/after 状态生成 added/modified/deleted 文件列表
文件：[aggregator.py](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/backend/project_manager/aggregator.py) [store.py](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/backend/project_manager/store.py) [test_aggregator.py](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/tests/test_aggregator.py)
验证：18 个新测试全部通过，358 passed, 0 failed（零回归）
交接：@Frontend T-1707/T-1708 可开始（聚合层 API 数据已就绪）；@QA T-1709 可开始后端回归验证

---

## 2026-06-03 backend-developer — T-1704 新增 5 个聚合层 API 端点

状态：✅ 已完成
变更：
  - server.py 新增 5 个端点：timeline/phases/file-changes/state/instructions
  - timeline 支持 `?direction=forward|reverse` 参数，关联 phases 表获取 phase_name
  - phases 关联 lifeline_events 获取 milestone_description，统计 total_instructions
  - file-changes 按 file_path GROUP BY 聚合，支持 sort_by=count|path，关联 instructions
  - state 调用 aggregator.compute_project_state() 获取快照
  - instructions 调用 aggregator.get_instructions() 获取列表
  - 新增 31 个测试覆盖正常路径/空数据/不存在项目/参数校验/分页
文件：[server.py](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/backend/api/server.py) [test_api_server.py](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/tests/test_api_server.py)
验证：57 passed（test_api_server.py），471 passed, 9 skipped（全量零回归）
交接：@Frontend T-1707/T-1708 可开始对接 5 个新端点；@QA T-1709 可开始后端回归验证

---

## 2026-06-03 backend-developer — T-1705 旧数据迁移脚本

状态：✅ 已完成
变更：
  - 新建 `scripts/migrate-instructions.py`：扫描所有项目 → 调用 aggregate_instructions() 生成 instruction → 按 milestone 事件划分 phase → 回填 phase_id → 更新 instruction_count
  - 幂等设计：已有 instruction 的 session 跳过，phases 表先清空再重建
  - 迁移结果：3 个项目，2 个有 session 的项目生成 2 条 instruction + 2 个 phase（无 milestone 事件，均为"进行中"阶段）
  - 状态快照完整：before_state/after_state/state_diff 均有数据
文件：[migrate-instructions.py](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/scripts/migrate-instructions.py)
验证：幂等性通过（第二次运行生成 0 条新 instruction）
交接：@QA T-1709 可开始后端回归验证（T-1705 已完成，含幂等性验证）

---

## 2026-06-03 frontend-developer — T-1706 目录化拆分 + 5 个 hooks

状态：✅ 已完成
变更：
  - 新建 `frontend/src/pages/Projects/` 目录，从原 Projects.tsx 拆分为 9 个文件：index.tsx/Projects.tsx/ProjectDetail.tsx/types.ts + components/ProjectHeader.tsx + hooks/(useProject|usePhases|useInstructions|useTimeline|useFileChanges|useProjectState)
  - api.ts 新增 6 个接口类型（TimelineResponse/Phase/FileChangesResponse/ProjectState/InstructionsResponse 等）+ 5 个新 API 方法
  - ProjectDetail 使用 useProject + useProjectState hooks；路由导入路径不变（index.tsx 导出）
文件：[Projects/](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/frontend/src/pages/Projects/) [api.ts](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/frontend/src/lib/api.ts)
验证：pnpm build 通过（636 modules, 0 error）
交接：@Frontend T-1707 三栏布局可开始

---

## 2026-06-03 frontend-developer — T-1707 三栏布局 + 演变时间线

状态：✅ 已完成
变更：
  - 新建 4 个组件：PhaseNav（左侧阶段导航，含进度条/状态图标/阶段筛选）、InstructionCard（指令卡片，含时间线指示器/状态变迁摘要/展开文件变更详情）、TimelineView（中间演变时间线，含正向/倒序切换/空状态/加载态）、FileChangePanel（右侧文件变更全景面板，含 Tab 切换/变更频率条/变更类型分布）
  - types.ts 新增 5 个组件 Props 类型（PhaseNavProps/InstructionCardProps/TimelineViewProps/FileChangePanelProps）
  - ProjectDetail.tsx 从两栏（会话列表+事件时间线）改造为三栏布局（PhaseNav + TimelineView + FileChangePanel），使用 useTimeline/usePhases/useFileChanges hooks，支持阶段筛选过滤时间线
文件：[PhaseNav.tsx](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/frontend/src/pages/Projects/components/PhaseNav.tsx) [InstructionCard.tsx](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/frontend/src/pages/Projects/components/InstructionCard.tsx) [TimelineView.tsx](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/frontend/src/pages/Projects/components/TimelineView.tsx) [FileChangePanel.tsx](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/frontend/src/pages/Projects/components/FileChangePanel.tsx) [ProjectDetail.tsx](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/frontend/src/pages/Projects/ProjectDetail.tsx) [types.ts](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/frontend/src/pages/Projects/types.ts)
验证：pnpm build 通过（636 modules, 0 error）
交接：@Frontend T-1708 状态对比视图 + 指令展开可开始

---

## 2026-06-03 frontend-developer — T-1708 状态对比视图 + 指令展开

状态：✅ 已完成
变更：
  - 新建 StateDiffView.tsx：grid-cols-2 左右对比（指令前灰色背景/指令后绿色边框），展示文件数/模块数/累计变更/阶段变化，数字变化用颜色区分（+绿色/-红色），下方变更明细含新增/修改/删除/功能变更四类
  - 新建 InstructionExpand.tsx：展开时调用 GET /api/v1/projects/{id}/instructions?limit=1&offset={id-1} 加载 before_state/after_state，含 loading spinner / error 提示 / 无数据 fallback；加载成功后展示 StateDiffView + 用户指令原文
  - 修改 InstructionCard.tsx：展开区域从内联文件列表改为使用 InstructionExpand 组件
  - types.ts 新增 StateDiffViewProps / InstructionExpandProps 类型；InstructionCardProps/TimelineViewProps 新增 projectId 字段
  - ProjectDetail.tsx/TimelineView.tsx 透传 projectId 到子组件
文件：[StateDiffView.tsx](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/frontend/src/pages/Projects/components/StateDiffView.tsx) [InstructionExpand.tsx](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/frontend/src/pages/Projects/components/InstructionExpand.tsx) [InstructionCard.tsx](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/frontend/src/pages/Projects/components/InstructionCard.tsx) [types.ts](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/frontend/src/pages/Projects/types.ts)
验证：pnpm build 通过（636 modules, 0 error）
交接：@QA T-1710 前端构建验证可开始

---

## 2026-06-04 backend-developer — start.bat/llm-router.bat UTF-8 BOM 编码修复
状态：✅ 已完成 | 变更：
  - 根因：.bat 文件保存为 UTF-8 BOM（EF BB BF），CMD 用 GBK 解析时 BOM 字节变成乱码 `锘?`，导致 `@echo off` 变成 `锘緻echo off`
  - 修复：将 .bat 中所有中文字符替换为纯英文（`title LLM-Router 启动器` → `title LLM-Router Launcher`），保存为 ANSI 编码
  - 验证：`start.bat lite` 无编码错误，Backend API HTTP 200 正常启动
归档：Sprint 14 及更早条目已移至 `handover-archive/sprint-12-14.md`

---

## 2026-06-05 系统架构师 — 能力中心（Capability Hub）架构设计完成

状态：✅ 设计完成
变更：
  - decisions.md 新增 ADR D-CAPABILITY-HUB-001（部署拓扑/数据模型/API设计/scribe复用/健康管理/配置）
  - architecture.md 新增 capability/ 模块描述 + 目录结构 + 部署拓扑图 + API 端点汇总
  - docs/api-contracts.md 新增 §14 能力中心接口契约（7 个端点 + 数据模型 + 错误码）
  - 核心决策：同进程插件式扩展、静态配置+动态心跳、复用 scribe 记录能力调用
文件：[decisions.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/.trae/memory/decisions.md) [architecture.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/.trae/memory/architecture.md) [api-contracts.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/docs/api-contracts.md)
交接：设计完成，@Backend 和 @Frontend 可开始 Sprint 18 并行开发

---

## 2026-06-05 系统架构师 — T-1901 MCP 工具层架构设计完成

状态：✅ 设计完成
变更：
  - decisions.md 新增 ADR D-MCP-TOOL-LAYER-001（同进程插件模式/SSE 传输/静态注册+懒加载/7 个核心工具/备选方案评估）
  - architecture.md 新增 mcp/ 模块描述（目录结构/部署拓扑图/7 个核心工具表/API 端点）
  - docs/api-contracts.md 新增 §15 MCP 工具接口契约（协议端点/工具列表/7 个工具调用契约/错误码/Trae IDE 配置）
  - 核心决策：同进程插件模式（复用 FastAPI），SSE 传输，7 个核心工具，与 Decorator 模式一致
文件：[decisions.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/.trae/memory/decisions.md) [architecture.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/.trae/memory/architecture.md) [api-contracts.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/docs/api-contracts.md)
交接：设计完成，@Backend T-1902 可开始实现 MCP Server 核心框架

---

## 2026-06-05 backend-developer — T-1902 MCP Server 核心框架实现

状态：✅ 已完成 | 变更：
  - 新建 backend/mcp/ 模块（5 个文件：__init__.py/models.py/registry.py/tools.py/server.py）
  - models.py: MCP 协议 Pydantic 模型（MCPRequest/Response/Error/Tool/Content）
  - registry.py: ToolRegistry 类（静态注册+懒加载，支持 register/get_tool/list_tools/call_tool）
  - tools.py: 7 个核心工具（scribe_search/sop_status/cost_stats/cache_stats/capability_invoke/project_state/pattern_hints），统一返回 {"success": bool, "data": ..., "error": ...}
  - server.py: MCPServer 类（SSE 连接管理+JSON-RPC 2.0 协议处理，支持 tools/list 和 tools/call）
  - server.py lifespan 中初始化 MCPServer，注册 GET /mcp/sse 和 POST /mcp/messages 路由
  - config.yaml 新增 mcp 节（enabled: true, transport: sse）
文件：[mcp/](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/backend/mcp/) [server.py](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/backend/api/server.py) [config.yaml](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/backend/config.yaml)
验证：442 passed, 0 failed（零回归，安装 pytest-asyncio 后）
交接：@Frontend 可在 Trae IDE 中配置 MCP Server（url: http://localhost:9433/mcp, transport: sse），自动发现 7 个工具

---

## 2026-06-05 系统架构师 — T-1901 MCP 工具层架构设计 + ADR

状态：完成 | 变更：decisions.md 新增 ADR D-MCP-TOOL-LAYER-001（同进程插件模式/SSE 传输/7 个核心工具），architecture.md 新增 mcp/ 模块描述，api-contracts.md 新增 §15 MCP 工具接口契约 | 文件：[decisions.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/.trae/memory/decisions.md) [architecture.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/.trae/memory/architecture.md) [api-contracts.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/docs/api-contracts.md) | 交接：@Backend T-1902 可开始实现 MCP Server 核心框架

## 2026-06-05 backend-developer — T-1902 MCP Server 核心框架实现

状态：完成 | 变更：新建 backend/mcp/ 模块（5 个文件：models.py/registry.py/tools.py/server.py/__init__.py），7 个核心工具（scribe_search/sop_status/cost_stats/cache_stats/capability_invoke/project_state/pattern_hints），SSE 传输 + JSON-RPC 2.0 协议 | 文件：[mcp/](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/backend/mcp/) | 验证：442 passed, 0 failed | 交接：@Frontend 可在 Trae IDE 配置 MCP Server（url: http://localhost:9433/mcp）

## 2026-06-05 backend-developer — T-1903 能力中心后端实现

状态：完成 | 变更：新建 backend/capability/ 模块（10 个文件），CapabilityRegistry（CRUD+配置加载）、CapabilityRouter（统一调用+协议转换+scribe联动）、HealthScheduler（后台健康检查轮询）、CapabilityStore（SQLite 持久化+3 张表）、server.py 新增 6 个 API 端点 | 验证：模块导入通过，CRUD 测试通过，router 调用验证通过 | 交接：@Frontend 可对接 6 个新 API 端点

## 2026-06-05 backend-developer — T-1904 PaddleOCR 注册到能力中心

状态：完成 | 变更：config.yaml 新增 paddle-ocr 能力注册 | 验证：能力中心自动检测 PaddleOCR 状态为 online，OCR 调用返回正确识别结果 | 备注：调用记录写入 capability_calls 表

## 2026-06-05 backend-developer — T-1905 vacuum-discovery.yaml 模板

状态：完成 | 变更：新建 backend/sop/templates/vacuum-discovery.yaml（5 步流程：analyze-input → generate-hypotheses → propose-to-user → execute-confirmed-path → enrich-catalog） | 验证：YAML 格式正确，SOPEngine 可加载 | 文件：[vacuum-discovery.yaml](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/backend/sop/templates/vacuum-discovery.yaml)

## 2026-06-05 writing-expert — T-1906 回填 Dispatch Table + 更新 project_rules.md

状态：完成 | 变更：project_rules.md 新增 Dispatch Table（含 mcp-tool-call/capability-invoke/vacuum-discovery 3 个条目），Agent→Skill 映射速查表新增 backend-developer 的 mcp-tool-call/capability-invoke，solution-consultant 的 vacuum-discovery 已在表内 | 验证：格式与中枢仓库 team-sop Dispatch Table 一致 | 文件：[project_rules.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/.trae/rules/project_rules.md) [handover.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/.trae/memory/handover.md)

## 2026-06-07 backend-developer — D-RTK-001 RTK 集成

状态：完成 | 变更：(1) 调研报告 docs/integration/rtk/research.md (2) ADR D-RTK-001 写入 decisions.md (3) compressor.py 新增 5 个 RTK 增强函数（_strip_ansi/_deduplicate_lines/_compact_jsonlines/_extract_test_summary/_rtk_preprocess）集成到 _compress_local() (4) 创建 scripts/install-rtk.ps1 配套安装脚本 (5) cargo install rtk v0.42.2 (6) 创建 scripts/enable-rtk-trae.ps1 配置 PowerShell proxy 函数启用 Trae 终端自动压缩 | 验证：18 项 headroom 测试全部通过，RTK 已安装并验证可运行 | 文件：[compressor.py](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/backend/headroom/compressor.py) [install-rtk.ps1](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/scripts/install-rtk.ps1) [enable-rtk-trae.ps1](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/scripts/enable-rtk-trae.ps1)
