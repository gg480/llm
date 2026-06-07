---
name: "cost-tracker"
description: "成本追踪器。记录每次 LLM 调用的 Token 消耗和费用，支持多维度聚合、预算告警和本地替代节省金额对比。当需要分析和控制 LLM API 调用成本时调用。"
---

# 成本追踪器（cost-tracker）

## 定位

LLM API 成本的精细化追踪系统。记录每次调用的 Token 消耗 + 实际费用，支持：
- 按 Provider / 模型 / 任务类型 / 时间 多维度聚合
- 预算告警（黄色 80%、红色 95%）
- 本地替代省钱金额对比（"用 Ollama 帮你省了多少钱"）

## 触发条件

- 每次调用记录入库时自动计算成本
- 预算阈值达到 80% 时主动告警
- 用户查询 Dashboard 成本页面
- 每日复盘报告中包含成本段

## 数据模型

```
cases 表中的成本字段:
├─ input_tokens       INTEGER   输入 Token 数
├─ output_tokens      INTEGER   输出 Token 数
├─ cost               REAL      实际费用（本地模型 = 0）
├─ equivalent_cost    REAL      等效云端费用（本地模型记录如果不免费需要多少钱）
├─ provider           TEXT      Provider 名称
└─ model              TEXT      模型 ID
```

## 成本计算

```python
# 云端 API：按实际价格计算
cost = (input_tokens / 1_000_000) * input_price + (output_tokens / 1_000_000) * output_price

# 本地 Ollama：实际免费，计算等效费用用于对比
cost = 0.0
equivalent_cost = tokens * REFERENCE_CLOUD_PRICE  # 对比参照 DeepSeek 定价

# 节省金额
saved = equivalent_cost - cost  # 即等效云费用（本地免费时就是等效费用本身）
```

## 预算告警

```
设定月度预算（默认 $20）
   ├─ 当前费用 < 80% → 正常（绿色）
   ├─ 当前费用 80-95% → 告警（黄色）→ Dashboard 提醒
   └─ 当前费用 > 95%  → 严重告警（红色）→ 建议切换全本地模式
```

## 聚合查询

```sql
-- 按模型分组
SELECT model, SUM(cost), COUNT(*) FROM cases
WHERE date(created_at) = date('now') GROUP BY model;

-- 按天趋势
SELECT date(created_at), SUM(cost) FROM cases
GROUP BY date(created_at) ORDER BY date(created_at) DESC LIMIT 30;

-- 本地节省金额
SELECT SUM(equivalent_cost - cost) AS total_saved FROM cases WHERE provider = 'ollama';
```

## 验收标准

- [ ] 每次调用记录后 cost 字段自动计算
- [ ] Dashboard 成本页面展示 3 张图：饼图（按模型）、折线图（趋势）、节省金额
- [ ] 预算告警：80% 黄色提示、95% 红色提示
- [ ] 月度预算可配置
- [ ] 本地模型等效费用对比准确
