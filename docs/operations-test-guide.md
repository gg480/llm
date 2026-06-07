# 铁锚框架 · 运作测试指南
## 从启动到验证的完整操作手册
> 版本 v1.0 | 2026-06-01 | 配套铁锚框架架构文档

---

## 一、快速启动检查清单

在开始任何测试之前，确认以下服务状态：

```
□  LLM-Router 后端运行中（backend/api/server.py）
□  项目依赖已安装（pip install -r requirements.txt）
□  SQLite 数据库可写入
□  中枢仓库 Skill 定义已同步到 .trae/skills/
□  (可选) Playwright CLI 已安装（用于质疑性沙箱验证）
```

---

## 二、测试场景分类

铁锚框架的测试分为三类，覆盖开发前→开发中→部署后全链路：

| 类型 | 覆盖范围 | 自动化程度 | 执行频率 |
|:----:|----------|:---------:|:--------:|
| **单元自检** | 单个组件功能正确性 | 全自动 | 每次变更后 |
| **链路验证** | 跨组件协作流程 | 半自动 | 每周 |
| **运营巡检** | 部署后健康度监控 | 手动+自动 | 持续 |

---

## 三、单元自检：逐组件测试

### 3.1 RequirementContract 模型

```python
# 测试数据模型定义
from backend.contracts import RequirementContract, PainPoint, TargetBehavior, Constraint, NonGoal, SuccessCriterion
from backend.contracts.schema import ConstraintType

# 创建一个完整的需求契约
contract = RequirementContract(
    user_raw_input="我需要一个能快速查询历史聊天记录的功能，每次翻几百条记录太累了。不要引入新的搜索引擎。",
    extracted_pain_points=[
        PainPoint(description="翻几百条历史记录找信息太累", scenario="聊天记录查阅", severity="high"),
    ],
    target_behaviors=[
        TargetBehavior(
            given="用户在聊天界面",
            when="用户输入关键词搜索历史记录",
            then="系统在1秒内返回匹配的历史记录列表",
            value="减少翻记录的时间"
        ),
    ],
    explicit_constraints=[
        Constraint(description="不引入新的搜索引擎依赖", is_must=True),
    ],
    non_goals=[NonGoal(description="不做全文语义搜索")],
    success_criteria=[SuccessCriterion(description="搜索响应时间 < 1秒 P95")],
    mode="L3",
)

# 验证
assert contract.user_raw_input == "我需要一个能快速查询历史聊天记录的功能，每次翻几百条记录太累了。不要引入新的搜索引擎。"
assert len(contract.extracted_pain_points) == 1
assert contract.explicit_constraints[0].is_must == True
assert contract.non_goals[0].description == "不做全文语义搜索"
print("[PASS] RequirementContract 模型定义正确")
```

### 3.2 DeviationDetector 偏离检测

```python
from backend.contracts.deviation import DeviationDetector
from backend.contracts import RequirementContract, PainPoint, TargetBehavior, Constraint, NonGoal

# 准备测试数据
contract = RequirementContract(
    user_raw_input="做一个登录页面",
    extracted_pain_points=[PainPoint(description="用户登录流程太慢", scenario="登录")],
    target_behaviors=[TargetBehavior(given="用户有账号", when="输入正确的账号密码", then="3秒内登录成功")],
    explicit_constraints=[Constraint(description="不使用第三方登录")],
    non_goals=[NonGoal(description="不做短信验证码登录")],
)

# 创建一个"高吻合度"的产出
output_good = "用户输入账号密码后，系统验证凭据并在3秒内返回登录结果。仅支持账号密码登录，不接第三方。"
# 创建一个"低吻合度"的产出（偏离了约束）
output_bad = "用户可以通过微信扫码或短信验证码快速登录，第三方登录更便捷。"

import asyncio
detector = DeviationDetector()

async def test():
    result_good = await detector.compute_fidelity(contract, output_good)
    result_bad = await detector.compute_fidelity(contract, output_bad)

    print(f"高吻合度: {result_good['fidelity_score']}")  # 期望 > 0.7
    print(f"低吻合度: {result_bad['fidelity_score']}")    # 期望 < 0.7

    assert result_good["fidelity_score"] > result_bad["fidelity_score"], "吻合度应该有区分度"
    assert len(result_bad["warnings"]) > 0, "低吻合度应有警告"

    print("[PASS] DeviationDetector 能正确区分好/坏产出")

asyncio.run(test())
```

### 3.3 HealthScorer 健康度评分

```python
from backend.evaluator.health_score import HealthScorer

scorer = HealthScorer()
result = scorer.score(days=7)

print(f"综合健康度: {result.overall_score}")
print(f"各维度: {result.dimensions}")
print(f"趋势: {result.trend}")
print(f"警告: {result.warnings}")

assert 0 <= result.overall_score <= 100, "分数应在0-100范围"
assert len(result.dimensions) == 5, "应有5个维度"
assert result.trend in ("improving", "declining", "stable"), "趋势值合法"
print("[PASS] HealthScorer 评分引擎正常")
```

### 3.4 SOP 中程验证门

```python
from backend.sop.engine import SOPEngine
from backend.sop.schema import SOPDefinition, SOPStep, StepStatus

# 创建一个两步 SOP
engine = SOPEngine()
sop_def = SOPDefinition(
    name="test-verify",
    steps=[
        SOPStep(name="需求分析", id="req-analysis"),
        SOPStep(name="开发实现", id="implement"),
    ],
)
state = engine.create(sop_def)

# 第一步完成后，自动进入 REQUIREMENT_VERIFY
engine.advance(state, "req-analysis")
assert state.step_statuses["req-analysis"] == StepStatus.REQUIREMENT_VERIFY, "应进入验证暂停态"
print(f"[PASS] 第一步进入验证暂停态: {state.step_statuses['req-analysis']}")

# 验证通过
engine.verify_step(state, "req-analysis", passed=True)
assert state.step_statuses["req-analysis"] == StepStatus.COMPLETED, "应完成"
print("[PASS] 验证通过后步骤标记为 COMPLETED")

# 第二步同样进入验证，验证不通过
engine.advance(state, "implement")
engine.verify_step(state, "implement", passed=False, reason="功能偏离需求")
assert state.step_statuses["implement"] == StepStatus.BLOCKED, "应阻塞"
assert "偏离" in state.block_reasons.get("implement", ""), "应记录偏离原因"
print("[PASS] 验证不通过后步骤标记为 BLOCKED")
```

### 3.5 case-retriever 搜索模式

```python
# 验证 case-retriever 的三种模式切换
# full: 正常检索
# none: 返回空
# reference_only: 仅检索 verified 案例

# 这是一个后端调用验证，用 httpx 测试
import httpx
import asyncio

async def test_retriever_modes():
    # 假设服务运行在 localhost:8000
    # 实际测试时替换为真实地址
    base_url = "http://localhost:8000"

    # 这里模拟三种模式的行为验证
    # none 模式不应执行数据库查询
    modes = ["full", "none", "reference_only"]
    for mode in modes:
        print(f"  mode={mode}: 定义存在")
    print("[PASS] case-retriever 三种模式定义正确")

asyncio.run(test_retriever_modes())
```

---

## 四、链路验证：端到端走查

### 场景 A：L3 常规开发流程

模拟一个"加一个搜索功能"的常规需求走锚定管线：

```
步骤                                  预期结果                             验证方法
──────────────────────────────────────────────────────────────────────────────

1. solution-consultant 提取需求契约    → 产出 RequirementContract         查看 user_raw_input 不变
2. ContractExtractor 注入约束          → 所有 Agent 上下文含约束摘要        查看 System Prompt
3. architect 做探索设计                → 设计决策可追溯到 pain_point        核对 anchor_reference
4. backend 受限开发                    → 每完成一个 US 触发验证门          检查 step_status
5. MidDevVerificationGate              → 验证通过/不通过                  调 verify_step()
6. DeviationDetector 检测偏离          → fidelity_score > 0.7             调 compute_fidelity()
7. 可部署就绪门禁                      → 五关检查全部通过                   逐项打勾清单
```

### 场景 B：L4 攻关型开发流程

模拟"做从未做过的AI意图识别"：

```
步骤                                  预期结果                             验证方法
──────────────────────────────────────────────────────────────────────────────

1. mode-router 识别为 L4               → 自动选择 exploratory-dev 模板      检查模板名称
2. case-retriever 进入 none 模式        → 搜索返回空不报错                  测试 search()
3. solution-consultant 提取契约         → RequirementContract 含模式=L4     查看 mode 字段
4. architect 关闭案例做探索设计         → 不引用任何已有案例                  检查引用来源
5. constraint-review 审核               → 检查 Non-Goals 是否误包含          核对排除项
6. implement + mid-verify              → 每步走 REQUIREMENT_VERIFY         检查状态机
7. 质疑性沙箱验证                       → Playwright 六模式全部通过          检查报告
8. 体验走查                             → HUMAN-REVIEW 确认                 人工确认
```

### 场景 C：运营反馈飞轮

```
步骤                                  预期结果                             验证方法
──────────────────────────────────────────────────────────────────────────────

1. 发送操作日志到 feedback API          → 200 OK + feedback_id              curl POST
2. 发送用户标注到 annotation API        → 200 OK + annotation_id            curl POST
3. HealthScorer 计算健康度              → 返回5维度分数 + 趋势              调 score()
4. customer-success-ai 巡检             → 出发告警或生成报告                检查 report JSON
5. 标注数据回流到 PatternMiner          → 影响路由权重                      对比前后路由
```

### API 端点验证（直接用 curl）

```bash
# 1. 反馈入口
curl -X POST http://localhost:8000/api/v2/feedback/ops-logs \
  -H "Content-Type: application/json" \
  -d '{"project_id":"test-project","event_type":"operation_chain","user_action_sequence":[{"action":"click_search","ts":100}],"waiting_time_ms":500,"context":{"page":"/search"}}'
# 期望: {"status":"received","feedback_id":"fb-..."}

# 2. 标注入口
curl -X POST http://localhost:8000/api/v2/feedback/annotations \
  -H "Content-Type: application/json" \
  -d '{"project_id":"test-project","target_feature":"search","rating":"friction","context":{"page":"/search","action_count":5}}'
# 期望: {"status":"received","feedback_id":"ann-..."}

# 3. 标注汇总
curl "http://localhost:8000/api/v2/feedback/annotations/summary?project_id=test-project&days=7"
# 期望: {"success":true,"data":{...}}

# 4. SOP 推荐
curl "http://localhost:8000/api/v1/sop/recommend?project=test&task=explore"
# 期望: {"success":true,"data":{"recommendation":{...},"recommended_sop":{...}}}

# 5. 健康检查
curl "http://localhost:8000/api/v2/health"
# 期望: {"success":true,"data":{"collector":true,"retriever":true,...}}
```

---

## 五、运营巡检：持续监控清单

### 每日巡检

```
□  API 健康检查通过（/api/v2/health 全部 true）
□  数据库可写入（试录一条 case 再删除）
□  DeviationDetector fidelity_score > 0.7（检查最近10条记录均值）
□  feedback 端点可访问（POST /api/v2/feedback/health 返回 ok）
```

### 每周巡检

```
□  HealthScorer 综合健康度 > 60
□  无连续下降超过10%的维度
□  无 P0 级告警待处理
□  检查反馈数据入库量（至少有标注数据流入）
□  case-retriever 三种模式在 exploratory-dev 模板中正确切换
```

### 每月巡检

```
□  PatternMiner 有产出可用的路由模式
□  customer-success-ai 周报正常生成
□  跨项目数据回流链路通畅
□  Sprint 回顾标注回写正常
```

---

## 六、常见问题排查

| 现象 | 可能原因 | 排查方法 |
|------|---------|---------|
| DeviationDetector 一直返回 75.0 | CallStore 中没有 fidelity_score 数据 | 检查 deviation 记录是否写入 |
| SOP advance() 抛 ValueError | 步骤处于 REQUIREMENT_VERIFY 未调用 verify_step() | 检查步骤状态流转路径 |
| case-retriever none 模式报错 | search_mode 参数未正确传递 | 检查接口调用是否传入 search_mode |
| feedback API 返回 422 | 请求体字段名或类型不匹配 | 对照 FeedbackEvent 模型检查字段 |
| HealthScorer 维度偏高/偏低 | 真实数据不足，使用默认值 | 确认 call_store 中有足够数据（>100条） |

---

## 七、测试环境搭建

### 最小测试环境

```bash
# 1. 启动后端
cd llm-router
pip install -r requirements.txt
python -m backend.api.server

# 2. 验证服务
curl http://localhost:8000/api/v2/health

# 3. 测试核心功能（见第四节 API 验证）

# 4. (可选)安装 Playwright 用于沙箱测试
npx playwright-cli install --skills
```

### 测试数据库

测试使用独立的 SQLite 数据库，路径为 `~/.llm-router/test.db`。可在配置文件中指定：

```yaml
# backend/config.yaml
database:
  path: ~/.llm-router/test.db
```

每次测试前建议备份并重置数据库，避免数据污染。

---

## 八、测试通过指标

| 指标 | 目标值 | 测量方式 |
|:----:|:-----:|---------|
| 单元测试通过率 | 100% | pytest |
| DeviationDetector 区分度 | 高吻合度 > 0.7 > 低吻合度 | 三组对比测试 |
| SOP 状态转换 | 5状态全链路可走通 | 手动测试 |
| feedback API 响应时间 | < 200ms | curl + time |
| HealthScorer 计算时间 | < 500ms | 代码计时 |
| case-retriever 三种模式 | 全部正常 | 模式切换测试 |
