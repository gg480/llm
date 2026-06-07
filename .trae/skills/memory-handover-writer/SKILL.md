---
name: memory-handover-writer
description: |
  交接记录生成器。当 Sprint 完成或 Agent 需要写交接记录时调用。
  严格按模板格式生成 handover.md 条目，控制行数不超阈值。
  @owner: writing-expert
  @monitor_point: handover_growth
dependency:
  skills:
    - dev-scribe
---

# 交接记录生成器 — Memory Handover Writer

## 任务目标

- 将 Agent 完成的工作写入 `.trae/memory/handover.md`
- **写入前自动检查行数**，>= 400 行时先归档再写入
- 控制条目行数（每条目 5-10 行），防止 handover.md 膨胀

## ⚠️ 强制执行流程（写入前必做，不可跳过）

```
Step 1: 检查 handover.md 当前行数
        ↓
Step 2: 行数 >= 400 ?
        ├─ 是 → 归档: 将非最近 3 个 Sprint 条目移入 handover-archive/sprint-X-Y.md
        │       → 更新 handover.md 顶部的「最后归档」日期
        └─ 否 → 跳过归档
        ↓
Step 3: 写入新条目（5-10 行，不超过 15 行）
        ↓
Step 4: [自动] 更新 handover.md 顶部 @monitor_point: handover_growth 当前状态
```

## 生成模板

每个交接条目的格式必须严格遵循：

```markdown
## YYYY-MM-DD {agent} — {任务简述}

状态：{✅/🔄/❌} {状态说明}
变更：{1-2句话描述做了什么}
产出/验证：{关键产出或验证结果}
```

## 归档规则（程序化操作，Agent 自行执行）

当 handover.md 行数 >= 400 时（预警阈值，非 500）：
1. 读取 handover.md 全部内容
2. 按 `---` 分隔符切分条目
3. 识别每个条目所属 Sprint（从日期推断）
4. 当前 Sprint 和最近 2 个 Sprint 保留；其余移入 `handover-archive/sprint-X-Y.md`
5. 在 handover.md 顶部更新 `最后归档` 日期
6. **Agent 必须自行执行这些文件操作，不得向用户展示脚本**

## 条目大小控制

- 每个条目 5-10 行，不超过 15 行
- 产出部分只列文件名和关键数字（如 "3个文件，4个新测试"）
- 代码示例不得超过 5 行
- 禁止在交接记录中贴完整的决策表格（应引用 decisions.md）
- 禁止重复 architecture.md / decisions.md 中已有的内容

## 与书记员的协同

- 交接记录的原始数据来源于书记员记录的案例
- 每次写交接时，对应用例标记为 `handover_written` 状态
- 使用 dev-scribe 的复盘功能获取 Sprint 级别的统计

## 示例

```markdown
## 2026-06-02 backend-developer — A-003 流式响应实现完成

状态：✅ 已完成
变更：实现 SSE 流式端点，支持 stream=true 参数
产出：server.py `_handle_streaming_chat()` (42行)，6个新测试
验证：425 passed, 0 failed
```
