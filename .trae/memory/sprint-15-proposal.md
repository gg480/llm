# Sprint 15 规划建议

## 当前状态
- Sprint 14 已完成（autoRunning 单模型代理全链路就绪）
- 后端 431 测试通过，前端 build 零错误

## 可继续的方向

### 方向 A：交付待建 Skill（补全开发行为单元化）
P0 待建 Skill：
| Skill | @owner | 说明 |
|-------|:------:|------|
| `backend-dev-sop` | backend-developer | 后端实现标准化流程 |
| `architecture-review` | architect | 架构评审与ADR撰写 |

P1 待建 Skill：
| Skill | @owner | 说明 |
|-------|:------:|------|
| `deploy-sop` | devops-engineer | 部署标准化 |
| `requirements-analyst` | pm | 需求分析/PRD |
| `case-verifier` | qa-engineer | 案例质量验证 |
| `review-reporter` | writing-expert | 复盘报告生成 |

### 方向 B：修技术债务
| 债务 | 级别 | 说明 |
|:----:|:----:|------|
| D-002 | 🟡 严重 | 关键词分类器不可靠 |
| D-007 | 🟡 中等 | 503 provider_error 未实现 |
| D-008 | 🟢 低 | /v1/models 端点未实现 |
| D-009 | 🟢 低 | 流式书记员 quality_score=0 |

### 方向 C：继续架构规划（需求锚定管线）
- RequirementContract + ContractExtractor + ConstraintInjector（原计划 Sprint 14，未启动）
- DeviationDetector + ExploratoryValidator（原计划 Sprint 15+）

### 方向 D：拾取 Sprint 13 未完成项
- T-1304 搜索结果二层去重闭环
- T-1305 互联网搜索技术验证 (spike)
- T-1306 互联网搜索 MVP

## 建议
推荐按 **A→B→C** 顺序推进：先交付待建 Skill 固化开发行为，再修债务降低摩擦，最后继续架构管线。具体取决于你当前的优先级。
