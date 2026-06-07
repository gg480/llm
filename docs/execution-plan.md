# 会议决议执行方案 — 全量实施

> 日期: 2026-05-28 | 来源: 全智能体专题会议决议 + 互联网调研
> 状态: 执行中

---

## Phase 1: 技能获取策略 — 调研结论

### 1.1 调研范围与方法

| 数据源 | 方法 | 发现数量 |
|--------|------|:-------:|
| Python 生态（PyPI） | pip search + 官网 | 3 个候选 |
| 开源社区（GitHub） | 关键词搜索 | 5 个候选 |
| Trae 生态 | 官方文档 + 社区 | Claude Code 插件体系 |
| Claude Code 社区 | claudecodeplugins.dev | 1 个大型插件库 |

### 1.2 6 个核心 Skill 的外部可用性评估

| # | Skill | 外部方案 | 评级 | 决策 |
|:-:|-------|---------|:----:|:----:|
| 1 | `dev-scribe` | Worktale（开源，npm）提供跨 Agent 会话追踪 + 每日摘要 | ⭐⭐⭐ | **参考架构，自建入口** |
| 2 | `case-collector` | `llm-accounting`（PyPI, MIT）提供 SQLite 日志 + 项目/用户追踪 | ⭐⭐⭐⭐ | **集成 llm-accounting，减少 60% 开发量** |
| 3 | `case-retriever` | 无直接方案。SQLite FTS5 是标准方案 | ⭐ | **自建，使用 SQLite FTS5** |
| 4 | `cost-tracker` | **LiteLLM 已内置**（38.9K Stars）完整的成本追踪 + 预算告警 | ⭐⭐⭐⭐⭐ | **放弃自建，直接用 LiteLLM 成本管理** |
| 5 | `pattern-miner` | 无直接方案。SQL 聚合 + LLM 分析 | ⭐ | **自建，参考 Langfuse 分析模式** |
| 6 | `review-reporter` | Worktale digest 模式 | ⭐⭐ | **自建，参考 Worktale 摘要格式** |

### 1.3 Skill 清单最终版（精简后的决策）

```
                      原有 6 个 Skill 计划            调研后精简
                      ──────────────              ────────────
dev-scribe           自建主入口            →       保留自建（无外部替代）
case-collector       自建采集器            →       集成 llm-accounting 库
case-retriever       自建检索器            →       保留自建（无外部替代）
cost-tracker         自建成本追踪          →       ✂️ 删除！使用 LiteLLM 内置
pattern-miner        自建模式挖掘          →       保留自建（无外部替代）
review-reporter      自建复盘报告          →       保留自建（参考 Worktale）
```

**关键变化**：`cost-tracker` 取消自建。LiteLLM 已提供完整的成本追踪 + 预算告警 + 多 Provider 管理，我们只需要在 Dashboard 展示 LiteLLM 已有的数据。

### 1.4 新增依赖

```python
# requirements.txt 新增
llm-accounting>=0.1.34    # 案例采集 SQLite 后端（MIT 协议）
litellm>=1.60.0           # 已有，成本追踪由它负责
```

---

## Phase 2: 技能整合与兼容性保障 — 接口标准

### 2.1 Skill 接口标准

所有 Skill 必须遵循统一的 Python 接口：

```python
# backend/scribe/interfaces.py

from abc import ABC, abstractmethod
from typing import Optional

class ScribeSkill(ABC):
    """书记员 Skill 统一接口"""

    name: str           # Skill 名称
    version: str        # 版本号
    description: str    # 功能描述

    @abstractmethod
    async def health_check(self) -> bool:
        """可用性检查"""
        ...

    @abstractmethod
    def get_metrics(self) -> dict:
        """获取运行指标"""
        ...
```

### 2.2 Skill 兼容性矩阵

| 上游 Skill | 下游 Skill | 依赖关系 | 接口协定 |
|-----------|-----------|---------|---------|
| `case-collector` | `case-retriever` | 数据写入 → 数据读取 | cases 表 Schema |
| `case-collector` | `pattern-miner` | 数据写入 → 聚合查询 | cases 表 Schema |
| `pattern-miner` | `review-reporter` | 模式数据 → 报告生成 | patterns 表 Schema |
| `cost-tracker`(LiteLLM) | `review-reporter` | LiteLLM API → 报告成本段 | `/spend/tags` 端点 |

### 2.3 与中枢 Skill 的调用约定

```python
# 调用中枢 experience-to-skill 的方式（只读引用）
# 不 import，而是在 SKILL.md 中声明引用关系

# backend/scribe/collector.py
"""
参考: experience-to-skill 的 5 步提炼流程
  1. 检测信号 → 2. 提取原始数据 → 3. 结构化 → 4. 去重校验 → 5. 入库
来源: skills-source: d:\02工作\skill\.trae\skills\experience-to-skill\SKILL.md
"""
```

### 2.4 兼容性验证清单

| 检查项 | 方法 | 通过标准 |
|--------|------|---------|
| Skill 间数据流 | 集成测试 `test_scribe_integration.py` | 采集→检索→挖掘→报告 全链路 |
| 与 LiteLLM 兼容 | Mock LiteLLM /spend/logs 端点 | case-collector 正确解析 LiteLLM 日志 |
| 与现有 tracker/ 兼容 | 迁移测试 | 旧 `calls` 表数据可导入 `cases` 表 |
| 与中枢 Skill 不冲突 | 静态分析 | 无同名函数/类冲突 |

---

## Phase 3: 任务派发系统 — V3 Skill 路由

### 3.1 派发逻辑

```
用户请求到达 LLM-Router
        │
        ▼
┌──────────────────────┐
│  SkillRouter（派发器） │
├──────────────────────┤
│ 规则 1: 手动上报     │ → case-collector  → cases 表
│        POST /api/v2/ │
│        calls/record  │
│                      │
│ 规则 2: 案例搜索     │ → case-retriever  → 返回 Top-5
│        GET /api/v2/  │
│        cases?q=xxx   │
│                      │
│ 规则 3: 定时任务     │ → pattern-miner   → patterns 表
│        cron: 2:00 AM │
│                      │
│ 规则 4: 定时任务     │ → review-reporter → 报告文件
│        cron: 3:00 AM │
└──────────────────────┘
```

### 3.2 Skill 与 API 端点映射

| API 端点 | 方法 | Skill | 规格 |
|---------|:----:|-------|------|
| `/api/v2/calls/record` | POST | case-collector | body: `{provider, model, prompt, response, tokens, cost}` |
| `/api/v2/cases` | GET | case-retriever | query: `?q=关键词&tags=标签1,标签2&limit=5` |
| `/api/v2/cases` | POST | case-collector | body: `{user_input, response_content, quality_score}` |
| `/api/v2/cases/{id}` | DELETE | case-collector | 删除低质量案例 |
| `/api/v2/patterns` | GET | pattern-miner | 返回发现的模式列表 |
| `/api/v2/review/daily` | GET | review-reporter | 今日复盘报告 |

### 3.3 派发器实现

```python
# backend/scribe/router.py

class SkillRouter:
    def __init__(self):
        self.collector = CaseCollector()
        self.retriever = CaseRetriever()
        self.miner = PatternMiner()
        self.reporter = ReviewReporter()

    async def dispatch(self, action: str, params: dict) -> dict:
        match action:
            case "record_call":
                return await self.collector.record(params)
            case "search_cases":
                return await self.retriever.search(params["q"], params.get("tags"))
            case "mine_patterns":
                return await self.miner.mine()
            case "generate_review":
                return await self.reporter.generate()
            case _:
                raise ValueError(f"Unknown action: {action}")
```

---

## Phase 4: 错误处理与预防 — 幻觉预警系统

### 4.1 问题回顾

前两轮专项整治发现的核心问题：

| 问题编号 | 描述 | 根本原因 |
|:-------:|------|---------|
| E-001 | LLM-Router 设计为 Trae 中间件 | **未研读 Trae 官方文档就做假设性设计** |
| E-002 | 关键词分类器不可靠 | **未验证实际请求体大小（644KB）就选方案** |
| E-003 | model_mapping 覆盖用户选择 | **未理解 Trae 用户交互模型** |
| E-004 | tool_calls 被丢弃 | **未完整理解 Agentic IDE 协议** |
| E-005 | 连续 6 个 Sprint 花在错误方向上 | **缺少"先验证假设再投入"的流程** |

### 4.2 根因归类：结构性失真模式

```
假设性设计（未验证就实施）
    │
    ▼
代码实现（基于错误假设）
    │
    ▼
集成测试（只测试代码逻辑，不测试假设）
    │
    ▼
部署 → 失败 → 打补丁 → 再失败 → 循环
    ↑                                    │
    └────────── 幻觉层级传递 ─────────────┘
```

### 4.3 新建 Skill: `error-guard`（错误预防卫士）

| 属性 | 内容 |
|------|------|
| **功能定义** | 开发过程中的决策追踪与假设验证机制。在重大设计决策前强制进行"假设检查"，记录决策依据和验证结果，防止基于错误假设的代码投入。 |
| **应用场景** | 1. Sprint 启动前：检查本次任务的假设是否经过验证 2. 重大技术决策前：弹窗提醒"这个假设验证了吗？" 3. 发现错误后：自动追溯到是在哪个假设上出的问题 4. Sprint 复盘：统计假设→验证→实现的吻合率 |
| **实施标准** | 假设登记：每个决策记录 `假设+验证方法+验证结果`。吻合率统计：假设正确率 < 80% 的 Sprint 触发预警。追溯延迟：从错误发生到追溯到根因 < 5 分钟。 |

### 4.4 幻觉层级传递预警规则

| 预警级别 | 触发条件 | 动作 |
|:-------:|---------|------|
| 🟢 绿色 | 假设已验证 + 吻合率 > 90% | 正常推进 |
| 🟡 黄色 | 假设已验证 + 吻合率 70-90% | 记录风险，持续观察 |
| 🟠 橙色 | 假设未验证就实施 | **暂停开发，先验证假设** |
| 🔴 红色 | 连续 2 个 Sprint 吻合率 < 70% | **触发专项整治** |

### 4.5 error-guard 数据模型

```sql
CREATE TABLE decision_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sprint TEXT NOT NULL,
    decision TEXT NOT NULL,           -- 决策描述
    assumption TEXT NOT NULL,         -- 核心假设
    verification_method TEXT,         -- 验证方法
    verification_result TEXT,         -- 验证结果（null = 未验证）
    was_correct BOOLEAN,             -- 事后验证是否正确
    effort_wasted_hours REAL DEFAULT 0, -- 因错误假设浪费的工时
    created_at TEXT DEFAULT (datetime('now','localtime'))
);
```

---

## 五、完整实施路线图（总控）

```
Phase 1: Skill 获取（本文件 §1）
  ├─ ✅ 调研完成
  ├─ ✅ 精简为 5 个 Skill（cost-tracker 由 LiteLLM 替代）
  └─ ✅ 选定外部依赖：llm-accounting

Phase 2: 接口标准 + 兼容（本文件 §2）         ← 当前
  ├─ [ ] 创建 backend/scribe/interfaces.py（统一接口）
  ├─ [ ] 创建 backend/scribe/router.py（派发器）
  ├─ [ ] 创建 backend/scribe/collector.py（集成 llm-accounting）
  ├─ [ ] 创建 backend/scribe/retriever.py（FTS5 检索）
  ├─ [ ] 创建 backend/scribe/miner.py（模式挖掘）
  ├─ [ ] 创建 backend/scribe/reporter.py（复盘报告）
  └─ [ ] 兼容性测试 test_scribe_integration.py

Phase 3: 任务派发（本文件 §3）
  ├─ [ ] api/server.py 新增 /api/v2/* 端点
  ├─ [ ] frontend 新增 Cases/Patterns/Review 页面
  └─ [ ] 派发器集成测试

Phase 4: 错误预防（本文件 §4）
  ├─ [ ] 创建 .trae/skills/error-guard/SKILL.md
  ├─ [ ] 创建 backend/scribe/error_guard.py
  ├─ [ ] Sprint 启动前假设检查流程
  └─ [ ] 历史错误追溯 → decision_log 表
```

---

## 六、阶段性验证报告（模板）

每个 Phase 完成后填写：

| Phase | 日期 | 完成度 | 测试通过 | 假设验证 | 备注 |
|:-----:|:----:|:-----:|:-------:|:-------:|------|
| 1 | 2026-05-28 | 100% | — | ✅ 调研 4 个数据源 | 精简 6→5 Skill |
| 2 | | | | | |
| 3 | | | | | |
| 4 | | | | | |
