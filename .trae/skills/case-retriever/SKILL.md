---
name: "case-retriever"
description: "案例检索器。基于 SQLite FTS5 全文索引 + 标签匹配实现相似案例搜索，Top-5 排序返回。当开发者需要查询历史类似案例时调用。"
---

# 案例检索器（case-retriever）

## 定位

书记员的"记忆提取层"。当开发者遇到问题或开始新任务时，快速从案例库中检索最相关的历史案例。

## 触发条件

- 用户搜索框输入关键词
- 新任务开始，自动推荐历史类似案例
- Dashboard 案例浏览

## 参数说明

### `search_mode`（搜索模式）

控制案例检索的行为模式。在调用检索接口时通过此参数切换。

| 模式 | 值 | 行为 | 适用场景 |
|------|----|------|---------|
| 全量检索 | `full`（默认） | 正常执行 FTS5 全文检索 + 标签匹配，返回 Top-K 匹配案例 | 常规开发流程中的案例参考 |
| 关闭检索 | `none` | 不执行任何数据库查询，直接返回空列表（不报错） | L4 攻关型开发的 Phase 2 探索设计阶段，防止设计锚定效应 |
| 仅参考已验 | `reference_only` | 仅检索状态为 `verified` 的案例，返回时附带警告标记 | 探索设计完成后参考实现方式，不可决定设计方案 |

**默认值**: `full`，向后兼容所有现有调用。

**none 模式说明**：在探索型开发 SOP 的 Phase 2（关闭先例参考）阶段使用。此模式下不执行任何 SQL 查询，直接返回空结果。这是故意为之——避免 AI 在设计阶段看到相似案例后产生"设计锚定效应"。

**reference_only 模式说明**：在 Phase 5（开启先例参考）阶段使用。每条返回案例附带以下警告标记：

```json
{
  "warning": "仅供参考实现方式，不可决定设计方案",
  "warning_level": "reference_only"
}
```

## 检索算法

### 排序公式

```
score = tag_match × 0.4 + fts_relevance × 0.3 + quality_score/100 × 0.2 + usage_count/100 × 0.1
```

- **tag_match**（40%）：输入关键词与案例标签的精确匹配率
- **fts_relevance**（30%）：SQLite FTS5 BM25 算法的文本相关性得分
- **quality_score**（20%）：案例的质量评分越高越靠前
- **usage_count**（10%）：被检索/引用次数越多越靠前

### 搜索步骤

```
Step 1: 输入解析
   ├─ 输入关键词 → 标签精确匹配
   └─ 输入长文本 → 标签匹配 + FTS5 全文搜索
   ↓
Step 2: 标签匹配
   └─ SELECT * FROM cases WHERE tags LIKE '%{keyword}%'
   ↓
Step 3: FTS5 全文搜索
   └─ SELECT * FROM cases_fts WHERE cases_fts MATCH '{query}'
   ↓
Step 4: 合并排序（去重 + 加权）
   ↓
Step 5: Top-5 返回
```

## 技术方案

- **存储引擎**: SQLite 3
- **全文索引**: FTS5 虚拟表（BM25 排序）
- **同步**: 触发器保持 cases ↔ cases_fts 同步

```sql
-- FTS5 虚拟表
CREATE VIRTUAL TABLE cases_fts USING fts5(
    user_input, response_content, tags,
    content='cases', content_rowid='id'
);

-- 增量同步触发器
CREATE TRIGGER cases_ai AFTER INSERT ON cases BEGIN
    INSERT INTO cases_fts(rowid, user_input, response_content, tags)
    VALUES (new.id, new.user_input, new.response_content, new.tags);
END;
```

## 验收标准

- [ ] 单词搜索 < 200ms
- [ ] 长文本搜索（200 字）< 500ms
- [ ] Top-5 排序合理：标签匹配 > 文本相关 > 质量 > 热度
- [ ] 空结果时返回友好提示"暂无相似案例"
- [ ] 更新 usage_count：每次被检索后 +1
