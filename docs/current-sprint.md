# Sprint 13 -- 铁锚框架"灌入式植入"

> 周期: 2026-06-01 起 | 主题: 在现有代码缝隙灌入 5 根钢筋，为 Sprint 14-15 大梁提供承力点
> 原则: 零破坏性改动 -- 不新建模块、不改变现有接口签名、所有修改在现有代码上"灌入"

---

## 背景

铁锚框架设计已于 2026-06-01 完成（详见 `docs/iron-anchor-framework.md`）。Sprint 13 是第一阶段的"灌入式植入" --
在 LLM-Router 项目现有代码中做最小改动，打下后续需求锚定管线的数据基础和流程基础。

## Sprint 目标

完成 5 个微改动，形成"需求契约 -> 约束注入 -> 中程验证 -> 偏离检测"的 **Sprint 14 就绪状态**。

---

## 任务表

| 编号 | 任务名称 | 负责 Agent | 归属仓库 | 依赖 | 预估工时 | 验收标准 | 产出物路径 |
|:----:|---------|:---------:|:-------:|:----:|:------:|---------|----------|
| F-1301 | error-guard 扩展：requirement_fidelity 字段 + 案例状态 | @Architect | 中枢仓库 | 无 | 1.5h | ① error-guard 输出新增 `requirement_fidelity: 0.0~1.0` 字段；② case-collector 新增 `draft`/`verified` 状态枚举；③ cases 表新增 `anchor_id` 和 `deviation_flag` 字段；④ 不改变现有 error-guard 接口签名 | `.trae/skills/error-guard/SKILL.md`（更新）<br>`.trae/skills/case-collector/SKILL.md`（更新） |
| F-1305a | case-retriever 检索开关：search_mode 参数 | @Architect | 中枢仓库 | 无 | 0.5h | ① `search_mode` 参数支持 `full`(全开)/`none`(关闭)/`reference_only`(仅参考) 三种模式；② `none` 模式下返回空结果不报错；③ 不改变现有 `search()` 接口签名；④ 默认 `full` 保持向后兼容 | `.trae/skills/case-retriever/SKILL.md`（更新） |
| F-1302 | agent-os REFLECTION 需求吻合度自评 | @Architect | 中枢仓库 | F-1301 | 1h | ① REFLECTION checkpoint 新增"需求吻合度"评估项；② 读取 error-guard 的 `requirement_fidelity` 字段做交叉验证；③ 吻合度 < 0.6 时触发 HUMAN-REVIEW 暂停；④ 不改变 REFLECTION 现有调用链 | `.trae/skills/agent-os/SKILL.md`（更新） |
| F-1303 | SOP 状态机新增 REQUIREMENT_VERIFY 状态 | @backend-developer | LLM-Router | F-1301, F-1302 | 1h | ① `sop/schema.py` 的 `StepStatus` 枚举新增 `REQUIREMENT_VERIFY`；② `sop/engine.py` 状态转换支持 `IN_PROGRESS -> REQUIREMENT_VERIFY -> COMPLETED` 路径；③ 不改变现有状态转换逻辑（向后兼容）；④ 全量测试回归 ≥ 418 passed | `backend/sop/schema.py`（修改）<br>`backend/sop/engine.py`（修改） |
| F-1304 | 探索型开发 SOP 模板：exploratory-dev.yaml | @backend-developer | LLM-Router | F-1303 | 0.5h | ① 新建模板含 8 个步骤：需求锚定→关闭先例→用户旅程→痛点-功能映射→开启先例→约束受限开发→探索型验证→偏离检测；② YAML 格式与现有模板一致；③ `SOPEngine.load()` 可正确加载 | `backend/sop/templates/exploratory-dev.yaml`（新建） |
| F-1305b | 反馈数据入口：POST /api/v2/feedback | @backend-developer | LLM-Router | F-1301, F-1305a | 1h | ① 接收 `{ source, event_type, payload, anchor_id? }` 结构；② 支持操作日志（`event_type: user_action`）和体验标记（`event_type: experience_flag`）两种类型；③ 数据写入 scribe.db 新表 `feedback`；④ 不修改现有 V1/V2 端点接口 | `backend/api/server.py`（修改）<br>`backend/scribe/`（新增 feedback 处理方法） |

> **工时合计**: 约 5.5h（中枢仓库 3h + LLM-Router 2.5h）

---

## 依赖关系图

```
                    Sprint 13 依赖图
                    ═══════════════

    前置任务（并行）               依赖任务（串行）
    ┌──────────────┐          ┌──────────────────────┐
    │ F-1301       │─────────▶│ F-1302 (agent-os)    │
    │ error-guard  │          │                      │
    │ (中枢仓库)    │          │ 依赖 F-1301 的       │
    └──────────────┘          │ requirement_fidelity │
                  │           └──────────┬───────────┘
                  │                      │
                  │           ┌──────────▼───────────┐
                  │           │ F-1303 (SOP状态机)    │
                  │           │                      │
                  │           │ 依赖 F-1301+F-1302    │
                  │           │ 的需求验证概念        │
                  │           └──────────┬───────────┘
                  │                      │
    ┌──────────────┐          ┌──────────▼───────────┐
    │ F-1305a      │──┐       │ F-1304 (SOP模板)     │
    │ retriever开关 │  │       │                      │
    │ (中枢仓库)    │  │       │ 依赖 F-1303 的       │
    └──────────────┘  │       │ REQUIREMENT_VERIFY   │
                      │       └──────────┬───────────┘
                      │                  │
                      │       ┌──────────▼───────────┐
                      └──────▶│ F-1305b (反馈入口)    │
                              │                      │
                              │ 依赖 F-1301 的 anchor │
                              │ 依赖 F-1305a 的开关   │
                              └──────────────────────┘
```

---

## 调度序列

```
阶段 1（并行启动）:
  ├─ @Architect → F-1301（error-guard 扩展，中枢仓库）
  └─ @Architect → F-1305a（case-retriever 开关，中枢仓库）

阶段 2（F-1301 完成后启动）:
  └─ @Architect → F-1302（agent-os 反思增强，中枢仓库）

阶段 3（F-1302 完成后启动）:
  ├─ @backend-developer → F-1303（SOP 状态机，LLM-Router）
  └─ [F-1303 完成后] @backend-developer → F-1304（SOP 模板，LLM-Router）

阶段 4（F-1301 + F-1305a 完成后启动）:
  └─ @backend-developer → F-1305b（反馈入口，LLM-Router）
```

---

## 完成标准（Sprint 13 Definition of Done）

- [ ] F-1301: error-guard 的 `requirement_fidelity` 字段可被 agent-os 读取
- [ ] F-1302: agent-os REFLECTION 新增需求吻合度自评，< 0.6 暂停
- [ ] F-1303: SOP 状态机支持 `REQUIREMENT_VERIFY` 状态，全量测试回归通过
- [ ] F-1304: exploratory-dev.yaml 模板 8 步骤完整，SOPEngine 可加载
- [ ] F-1305a: case-retriever `search_mode` 三种模式可用，`none` 返回空
- [ ] F-1305b: `POST /api/v2/feedback` 端点可用，数据写入 scribe.db
- [ ] 零破坏性：现有 418 测试全部通过，无新增跳过
- [ ] 所有修改均在现有文件上"灌入"，无新建模块目录

---

## Sprint 14 就绪检查清单

Sprint 13 完成后，以下条件必须满足才能启动 Sprint 14（RequirementContract + ContractExtractor + ConstraintInjector）：

- [ ] error-guard 能输出 requirement_fidelity 分数
- [ ] agent-os 能在 REFLECTION 时读取该分数并决策暂停/继续
- [ ] SOP 引擎能识别 REQUIREMENT_VERIFY 状态
- [ ] 反馈数据能写入 scribe.db
- [ ] case-retriever 能按需关闭案例检索
