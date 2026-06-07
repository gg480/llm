# Headroom 压缩分析报告

**日期**: 2026-06-05
**状态**: 定稿
**作者**: 调研员 + 架构师 + 顾问

---

## 1. 执行摘要

对 LLM-Router 项目的 Headroom 压缩功能进行了全面分析，发现 **12 个问题**（P0: 2, P1: 5, P2: 4），设计了 **推理中枢模式** 作为架构升级方案，但经评估决定 **当前阶段不实施 ReasoningCenter**，而是保持现有 Decorator 链架构，按 2 Phase 路线图修复问题。

---

## 2. 问题清单

### P0（必须立即修复）

| ID | 问题 | 文件 | 影响 |
|:--:|------|------|:----:|
| #8 | `compress()` 同步调用阻塞事件循环 | [compressor.py](../backend/headroom/compressor.py) | 启用压缩后吞吐量骤降 |
| #11 | `is_available()` 参数不传递 | [compressed_provider.py](../backend/headroom/compressed_provider.py) | 未来扩展受限 |

### P1（下个 Sprint 修复）

| ID | 问题 | 文件 | 影响 |
|:--:|------|------|:----:|
| #1 | `_compress_text` 截断破坏 diff 格式 | [compressor.py](../backend/headroom/compressor.py) | 代码审查场景失效 |
| #2 | JSON 被 markdown 包裹时误走文本截断 | [compressor.py](../backend/headroom/compressor.py) | JSON 解析失败 |
| #3 | `_compress_code` 删除类型注解和 decorator | [compressor.py](../backend/headroom/compressor.py) | 代码结构被破坏 |
| #6 | 轮次保护策略对长代码粘贴场景失效 | [compressor.py](../backend/headroom/compressor.py) | 4+ 轮后代码上下文丢失 |
| #9 | headroom-ai 升级后 API 不兼容 | [compressor.py](../backend/headroom/compressor.py) | 运行时崩溃 |

### P2（可接受不修）

| ID | 问题 | 理由 |
|:--:|------|:----:|
| #4 | JSON 压缩仅去除空格，收益低 | JSON 来自工具调用，已跳过压缩 |
| #5 | 代码检测正则误判普通文本 | 误判后果轻（走代码压缩策略） |
| #7 | `skip_roles` 跳过 tool 角色浪费最大压缩机会 | tool 调用场景已跳过压缩 |
| #10 | 模型加载延迟和推理超时 | 有异常保护（降级为原始消息） |

---

## 3. 架构方案

### 3.1 当前架构（Decorator 链）

```
FastAPI → CompressedProvider → RouterProvider → LiteLLMProvider
              ↑                     ↑
         压缩消息               路由决策（基于压缩后消息）
```

### 3.2 推理中枢模式（提案，暂不实施）

```
FastAPI → ReasoningCenter
              ├─ 1. IntentAnalysis（原始消息）
              ├─ 2. CompressionDecision
              ├─ 3. RoutingDecision（原始消息）
              └─ 4. Execute（压缩 → 调用 Provider）
```

### 3.3 决策理由

推理中枢模式是**过度设计**。理由：
1. 当前只有 1 条主线（autoRunning），不需要独立编排层
2. FastAPI 的 `openai_chat_completions` 函数本身就是中枢
3. 迁移成本 > 收益，且当前 Sprint 还有高优先级任务

---

## 4. 路线图

### Phase 1（当前 Sprint）

| 任务 | 负责人 | 预估 | 描述 |
|:----:|:------:|:----:|------|
| T-1805 | @Backend | 小 | 修复 #8: `run_in_executor` 包装同步调用 |
| T-1806 | @Backend | 小 | 修复 #11: `is_available()` 参数传递 |
| T-1807 | @Backend | 小 | 启用压缩 + 验证（config.yaml enabled=true） |
| T-1808 | @QA | 小 | 回归验证：压缩启用后 autorunning 行为不变 |

### Phase 2（下个 Sprint）

| 任务 | 负责人 | 预估 | 描述 |
|:----:|:------:|:----:|------|
| T-1909 | @Backend | 中 | 修复 #1: diff 格式保护 |
| T-1910 | @Backend | 小 | 修复 #2: JSON 被 markdown 包裹时正确识别 |
| T-1911 | @Backend | 中 | 修复 #3: 保留 decorator 和类型注解 |
| T-1912 | @Backend | 中 | 修复 #6: 轮次保护增加内容长度感知 |
| T-1913 | @Backend | 小 | 修复 #9: 版本锁定 + API 兼容性检查 |
| T-1914 | @QA | 小 | 压缩模块全量回归验证 |

---

## 5. 相关文档

- [架构决策记录: 推理中枢模式](../.trae/memory/decisions.md) (D-REASONING-CENTER-001)
- [Headroom 配置](../backend/config.yaml) (headroom 节)
- [压缩核心逻辑](../backend/headroom/compressor.py)
- [压缩 Provider](../backend/headroom/compressed_provider.py)
