---
name: "case-collector"
description: "案例采集器。从手动上报、LiteLLM 日志、Trae 导出等数据源采集 LLM 调用记录，经去重+质量筛选后入库到 SQLite cases 表。当需要记录开发过程中的 LLM 调用时调用。"
---

# 案例采集器（case-collector）

## 定位

书记员的"数据入口"。负责从多种来源采集 LLM 调用记录，经质量筛选后沉淀到案例库。

## 触发条件

- 开发者手动上报：Dashboard 点击"记录这次调用"
- 定时自动采集：LiteLLM 代理模式下每小时拉取日志
- 批量导入：从 Trae JSON 导出文件批量入库

## 案例状态

案例在生命周期中追踪以下状态：

| 状态 | 标识 | 含义 |
|------|:----:|------|
| 草稿 | `draft` | 案例已采集入库，但尚未经过验证（默认状态） |
| 已验证 | `verified` | 案例经过实施顾问或人类标注确认，内容可信 |

默认采集状态为 `draft`。状态变更由实施顾问或 QA 在复审时手动确认。

## 数据采集流程（参考 experience-to-skill 的 5 步提炼）

```
Step 1: 接收数据（手动/自动/导入）
   ↓
Step 2: 去重检查
   ├─ 相同 prompt + model + response（similarity > 0.95）→ 跳过
   └─ 新案例 → 继续
   ↓
Step 3: 质量预评分
   ├─ 自动采集渠道：quality_score < 60 → 跳过（低质量不存）
   └─ 手动上报：用户自己评分
   ↓
Step 4: 标签提取
   └─ 用 LLM 分析 user_input + response，生成 3-5 个标签
   ↓
Step 5: 入库
   └─ 写入 cases 表
```

## 数据源支持

| 来源 | mode | 触发方式 | 实现 |
|------|------|---------|------|
| 手动上报 | `manual` | POST /api/v2/cases | 用户在 Dashboard 填写表单 |
| LiteLLM 日志 | `litellm` | 定时任务（每小时） | 读取 `~/.litellm/logs/` 目录 |
| Trae 导出 | `import` | POST /api/v2/cases/import | 用户上传 JSON 文件 |

## cases 数据模型扩展（铁锚框架）

以下字段需在 `cases` 表中新增（实际迁移由 db-migration skill 执行）：

| 字段 | 类型 | 说明 |
|------|------|------|
| `anchor_id` | TEXT | 关联的 RequirementContract 的 UUID，允许 NULL |
| `deviation_flag` | BOOLEAN | 是否标记为偏离需求，默认 FALSE |

- `anchor_id` 为该案例关联的需求契约标识，用于 Phase 4 偏离检测时追溯
- `deviation_flag` 由 DeviationDetector 在检测到语义偏离时置为 TRUE

## 验收标准

- [ ] 手动上报成功写入 cases 表
- [ ] 同内容去重：重复提交不产生新记录
- [ ] 自动采集的 quality_score < 60 不入库
- [ ] 标签提取：每条记录至少 3 个标签
- [ ] 手动上报延迟 < 100ms
