---
name: "project-enhancer"
description: "LLM 项目能力增强器。将 GitHub 等外部项目集成到本地的全流程自动化。Invoke when user says '把 XX 项目集成进来'、'接入 GitHub 上的 XX'、'本地化部署 XX 项目' 或任何外部项目集成需求。"
---

# Project Enhancer — LLM 项目能力增强器

## 定位

将外部开源/商业项目集成到本地的全自动流水线。遵循 Obsidian **四角赋能体系**（llm 中枢网关 → skill 知识中枢 → test-exper 关门测试 → Obsidian 记忆持久层），一次调度完成从调研到上线的端到端闭环。

## 触发条件

**立即调用** 以下场景（无需反问确认）：
- "把 GitHub 上的 XX 项目集成到本地"
- "接入 XX 项目的能力"
- "本地化部署 XX"
- "给 LLM 增加 XX 能力，参考 GitHub 上的 XX"
- "能不能把 XX 项目跑起来"

**不触发**（走 generic-task 兜底）：
- 纯技术咨询（"XX 项目是什么"）
- 纯代码修改（已有项目的 Bug 修复）

## 四阶段调度序列

```
用户: "把 GitHub 上的 XX 项目集成到本地"
  │
  ▼
┌─ Phase 1: 调研 ──────────────────────────────────────────┐
│  @technical-researcher                                     │
│  1. Fork/Clone 项目到 sandbox/ 目录                        │
│  2. 分析技术栈（语言/框架/数据库/API）                     │
│  3. 识别能力边界（项目提供了什么能力）                      │
│  4. 分析依赖树（Python/npm/Docker/系统级）                  │
│  5. 输出: 项目调研报告 → docs/integration/<project>/research.md │
│     [HUMAN-REVIEW: 调研报告确认]                           │
└───────────────────────────────────────────────────────────┘
  │
  ▼
┌─ Phase 2: 架构 ──────────────────────────────────────────┐
│  @architect                                                │
│  1. 遵循四角赋能体系设计集成方案：                          │
│     a. **MCP 注册**: 项目作为 MCP Server 注册到 llm 中枢   │
│     b. **能力声明**: 项目暴露的能力/API → capability registry│
│     c. **探活机制**: health check 端点对接 llm 服务探活    │
│     d. **链路追踪**: 集成调用追踪到 llm 的 tracker 层      │
│  2. 决定集成模式（MCP Server / 直接 API 调用 / 嵌入代码）    │
│  3. 设计数据流（外部 API → llm 路由 → 用户）              │
│  4. 输出: 集成方案 ADR → .trae/memory/decisions.md         │
│     [HUMAN-REVIEW: 集成方案评审]                           │
└───────────────────────────────────────────────────────────┘
  │
  ▼
┌─ Phase 3: 实现 ──────────────────────────────────────────┐
│  并行执行:                                                │
│                                                           │
│  @backend-developer (主)                                   │
│  1. 创建后端集成模块 backend/enhancer/                    │
│     - models.py: 数据模型（对接项目的数据结构）            │
│     - provider.py: Provider 适配（调用项目 API/SDK）       │
│     - router.py: 路由注册（项目能力端点）                  │
│     - health.py: 健康检查对接                             │
│  2. 注册能力到 capability/registry.py                    │
│  3. 配置流程: 新增能力路由到 config.yaml                   │
│  4. 自动执行: python -m pytest tests/ -x --tb=no -q       │
│                                                           │
│  @backend-developer (MCP)                                  │
│  1. 在 mcp/ 下注册新 MCP Server 端点                     │
│  2. 实现 tool/resource 声明                               │
│  3. mcp/registry.py 更新注册表                            │
│                                                           │
│  @frontend-developer (如有前端变更)                        │
│  1. 新增/修改管理页面                                     │
│  2. 自动执行: cd frontend && pnpm build                   │
│                                                           │
│  [HUMAN-REVIEW: 代码实现审核]                              │
└───────────────────────────────────────────────────────────┘
  │
  ▼
┌─ Phase 4: 测试 → 归档 ──────────────────────────────────┐
│  @qa-engineer                                              │
│  1. E2E 测试: 模拟用户调用新集成能力                       │
│  2. 健康检查: /health 端点验证                             │
│  3. 错误注入: 模拟项目不可用 → llm 降级/告警验证           │
│  4. 输出: 测试报告 → docs/integration/<project>/test.md    │
│                                                           │
│  @writing-expert                                           │
│  1. 更新 capability 能力矩阵文档                           │
│  2. 写入 handover.md 交接记录                              │
│                                                           │
│  @obsidian-knowledge-manager                               │
│  1. 归档集成经验到 Obsidian:                               │
│     - 1-项目/<project>/ 项目笔记                          │
│     - 3-资源/集成经验/ 可复用集成模式                      │
│  2. 标记四角赋能体系中的新增角色                           │
│                                                           │
│  == ✅ 集成完成 ==                                         │
└───────────────────────────────────────────────────────────┘
```

## 集成模式决策树

当 Phase 2 需要决定用哪种方式集成时：

```
项目提供什么？
├─ MCP/SSE 协议 → MCP Server 注册（最轻量）
├─ REST API → 创建 Provider 适配器
├─ Python SDK → pip install + wrapper 封装
├─ CLI 工具 → subprocess 包装成能力
├─ 需要容器化 → docker-compose 编排
└─ 需要嵌入代码 → 复制关键模块 + 适配接口
```

## 四角赋能体系对接规范

### 1. llm 中枢网关侧
- 新项目必须在 `mcp/tools.py` 注册 tool 定义
- 新能力必须在 `capability/registry.py` 注册能力元数据
- 健康检查必须在 `routes/health.py` 添加端点
- 调用链路必须在 `tracker/request_log.py` 接入

### 2. skill 知识中枢侧
- 新项目若涉及可复用能力，提炼为 Skill 放到 `.trae/skills/`
- Skill 必须遵循 skill-creator 模板格式
- 在 project_rules.md 技能体系中注册新 Skill

### 3. test-exper 关门测试侧
- 新集成必须通过 E2E 测试
- 测试用例写入 `tests/` 目录
- 失败案例自动进入 case-collector

### 4. Obsidian 记忆持久层
- 集成经验必须归档到 Obsidian
- 归档路径: `1-项目/<project>/` + `3-资源/集成经验/`
- 四角赋能体系中的能力矩阵需更新

## 关键检查点

| 阶段 | 检查项 | 阻断条件 |
|:----:|--------|---------|
| P1 | 项目技术栈清晰 | 无法识别技术栈 → 手动确认 |
| P2 | 集成方案已评审 | 架构合理性 < 7/10 → 返回 P1 |
| P3 | 测试通过 | pytest failed > 0 → 阻塞 |
| P3 | 构建通过 | pnpm build error → 阻塞 |
| P4 | 能力矩阵已更新 | 未更新 → 阻塞 |
| P4 | Obsidian 已归档 | 未归档 → 告警不阻塞 |

## 失败处理

| 场景 | 处理方式 |
|------|---------|
| 项目无 API/SDK | 提示用户，建议走 subprocess 包装 |
| 项目需要付费 API Key | 记录到 config.yaml，提示用户手动填写 |
| 项目依赖冲突 | 隔离到独立虚拟环境 / Docker |
| 项目已废弃/不维护 | 搜索替代项目，报告给用户决策 |
| MCP 注册冲突 | 检查端口占用，自动分配新端口 |
