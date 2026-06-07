# LLM-Router 重规划 V2 — 基于修正认知的全新路线图

> 版本: v2.0 | 日期: 2026-05-28 | 受众: PM / Architect / 全团队
> 来源: ai-engineering-consultant 专项整治诊断报告

---

## 一、认知修正

### 1.1 旧认知（被推翻）

```
Trae 是哑客户端 → 需要 LLM-Router 做中间件 → 拦截请求 → 分类 → 路由
```

### 1.2 新认知（已验证）

```
Trae 是完整 Agentic IDE → 原生支持本地模型直连 → LLM-Router 不应做拦截中间件
                          → 正确的定位是"Sidecar": 旁路分析 + 增强建议 + 可选代理
```

### 1.3 这个修正不影响什么

| 原需求 | 影响 | 说明 |
|--------|:----:|------|
| **成本优化** (省 40-60%) | ❌不改变 | 省钱的需求不变，实现方式改变 |
| **质量保证** | ❌不改变 | 质量评估闭环不变 |
| **透明可查** | ❌不改变 | 调用记录追踪不变 |
| **持续改进** | ❌不改变 | 复盘 + 自动调优的方向不变 |
| **Layer 2 信息补全** | ⚠️部分影响 | 补全对象从"路由前"变为"分析时" |
| **Layer 3 书记员** | ❌不改变 | 案例库设计不变 |
| **Layer 4 流程控制** | ❌不改变 | SOP 执行引擎不变 |
| **Layer 5 项目管理** | ❌不改变 | 多项目决策不变 |
| **Layer 6 复盘** | ❌不改变 | 自动复盘不变 |

### 1.4 只有一件事要改

```diff
- Trae → LLM-Router(proxy) → local/cloud LLM
+ Trae → 直连 Ollama/DeepSeek（主通路，零中间件）
+ LLM-Router → Sidecar 旁路分析+增强（次通路，不拦截）
```

---

## 二、新架构设计

### 2.1 双通路架构

```
                        ┌──────────────────────────────┐
                        │        用户日常开发流程          │
                        └──────────┬───────────────────┘
                                   │
                    ┌──────────────┴──────────────┐
                    │                              │
                    ▼                              ▼
         ┌──────────────────┐          ┌──────────────────────┐
         │  通路 A（主）      │          │  通路 B（旁路分析）   │
         │  Trae 直连模型     │          │  LLM-Router Sidecar  │
         │                   │          │                      │
         │  Trae             │          │  LiteLLM 代理（可选） │
         │   ├─ Ollama(免费) │          │  tracker/ 调用追踪    │
         │   ├─ DeepSeek API │          │  evaluator/ 质量评估  │
         │   └─ 手动切换     │          │  frontend/ Dashboard  │
         │                   │          │  Layer 2/3/4/5/6     │
         └──────────────────┘          └──────────────────────┘
```

### 2.2 两条通路的关系

| 维度 | 通路 A（主） | 通路 B（Sidecar） |
|------|-------------|------------------|
| 角色 | 日常开发主力通路 | 智能副驾/辅助决策 |
| 数据流 | Trae ↔ LLM（直连） | LLM-Router 从 Provider 拉取数据 |
| 延迟 | 零额外延迟 | 无介入延迟 |
| 宕机影响 | 不可用 | 不影响开发 |
| 路由方式 | 用户手动在 Trae 切换 | LiteLLM 自动路由（可选代理模式） |
| 核心价值 | 用上本地模型，先省了再说 | 分析怎么省的更多、质量如何 |

### 2.3 LiteLLM 代理模式（可选，不是必须）

当你需要**自动路由**时，可以开启 LiteLLM 代理模式——这是通路 A 和 B 的融合形态：

```
Trae → LiteLLM Proxy（localhost:4000）→ 自动路由到 Ollama/DeepSeek
                                          ↑
                                    LLM-Router 监控面板从这里采集数据
```

**什么时候开启**：
- 你懒得手动在 Trae 切换模型
- 想按任务复杂度自动选择模型
- 可接受一层极轻量的代理（LiteLLM 延迟 < 10ms）

**什么时候不开启**：
- 你习惯且满意手动切换
- 对零额外延迟有强迫症
- 只想用监控分析功能

---

## 三、分阶段实施路线图

### Phase 0：止血（今天做）⚡

**目标**：验证 Trae 直连模型可用，确认新架构方案可行

| 任务 | 角色 | 内容 | 预估 |
|:----:|:----:|------|:----:|
| T-R00 | 用户 | 在 Trae 配置 Ollama 直连，验证对话可用 | 30min |
| T-R01 | writing-expert | 输出 Trae 本地模型接入操作手册 | 1h |

**验收**：用户能在 Trae 中通过本地模型正常对话

---

### Phase 1：轻量化 Sidecar（1-2 天）🏗️

**目标**：保留所有有价值模块，切除多余模块，让 Sidecar 跑起来

#### 保留

```
✅ tracker/            - 调用追踪（改造成从 LiteLLM 或直接采集）
✅ evaluator/          - 质量评估
✅ frontend/           - 管理 Dashboard（保留，改数据源）
✅ providers/          - Provider 适配层（保留，供 LiteLLM 模式用）
✅ api/server.py       - 保留 /v1/* 自有 API、保留 /v1/chat/completions
✅ cli.py              - 保留 CLI 入口
```

#### 改造

| 模块 | 改造内容 |
|------|---------|
| `api/server.py` | `/v1/chat/completions` 改为**可选代理模式**：默认直透到 LiteLLM/Ollama，不做分类 |
| `providers/ollama_provider.py` | 修复流式 Token 转发，确保 SSE 格式完全兼容 |
| `tracker/store.py` | 改成分离式采集：用户可以手动上报调用记录，也可以从 LiteLLM 日志自动拉取 |

#### 切除

```
❌ router/prompt_classifier.py   - 关键词分类器不可靠，切除
❌ router/classifier.py          - 任务分类器不再需要（路由逻辑由 LiteLLM 接管）
❌ router/engine.py              - 自研路由引擎（用 LiteLLM 替代）
❌ router/mf_router.py           - MF 路由（路由层的 MF 不再需要）
❌ preprocessor/intent_classifier.py - 这层是为路由前准备的，Sidecar 模式不需要
❌ preprocessor/context_completer.py - 同上
❌ preprocessor/prompt_optimizer.py   - 同上
❌ enhancer/                     - 同上
❌ rules.yaml                    - 规则路由不再需要
❌ check_sse.py                  - 验证脚本不再需要
```

#### 调度序列

```
1. api/server.py 改造：/v1/chat/completions 直透模式
2. provider 修复：Ollama 流式转发确认可用
3. tracker 改造：分离式采集（手动上报 + LiteLLM 日志）
4. 切除多余模块（先注释掉 import，确认无依赖后删除）
5. frontend 适配：Dashboard 数据源从 tracker 获取
6. 启动 Sidecar 模式验证：python -m backend.cli server --sidecar
```

**验收**：
- `llm-router.bat` 启动后，前端 Dashboard 正常显示数据
- 用户手动在 Trae 中直连模型，同时在 LLM-Router 面板看到调用分析

---

### Phase 2：真正的省钱措施落地（2-3 天）💰

**目标**：实现至少 3 项省 Token 手段，让用户感知到"真的省钱了"

| 任务 | 内容 | 预估 |
|:----:|------|:----:|
| T-R03 | Prompt 缓存策略（DeepSeek cache hit 降价） | 0.5d |
| T-R04 | Ollama 模型量化（Q4_K_M 省一半显存） | 0.5d |
| T-R05 | LiteLLM 自动路由配置（内置复杂度路由器） | 0.5d |
| T-R06 | 成本对比报告：直连 vs 路由 省钱对比 | 0.5d |

#### T-R03：Prompt 缓存

不需要改代码，只需要在 system prompt 最前面加上固定前缀：

```python
# DeepSeek 自动缓存：system prompt 前 1024 个相同 token 自动命中
system_prompt = (
    "You are Trae AI coding assistant.\n"
    "你是一个专业的软件开发助手。\n"  # 这部分被缓存
    # ... 后面跟实际变化的上下文
)
```

DeepSeek 定价：Cache Hit $0.03/M vs 正常 $0.30/M → **省 90% 输入成本**

#### T-R04：Ollama 模型量化

```powershell
# 默认 Q8 → 7B 模型约 7GB VRAM
ollama pull qwen2.5:7b

# Q4_K_M → 7B 模型约 4-5GB VRAM（省 30-40%）
ollama pull qwen2.5:7b-q4_K_M

# 拉取后直接使用模型名即可
# 在 Trae 配置模型 ID 为 qwen2.5:7b-q4_K_M
```

#### T-R05：LiteLLM 自动路由

创建 LiteLLM 配置文件，替代自研路由：

```yaml
# backend/litellm_config.yaml
model_list:
  - model_name: local-fast
    litellm_params:
      model: ollama_chat/qwen2.5:3b
      api_base: http://localhost:11434
      rpm: 100
  - model_name: local-standard
    litellm_params:
      model: ollama_chat/qwen2.5:7b-q4_K_M
      api_base: http://localhost:11434
  - model_name: local-strong
    litellm_params:
      model: ollama_chat/qwen2.5:14b
      api_base: http://localhost:11434
  - model_name: cloud-flash
    litellm_params:
      model: deepseek/deepseek-chat
      api_key: ${DEEPSEEK_API_KEY}
  - model_name: cloud-pro
    litellm_params:
      model: deepseek/deepseek-reasoner
      api_key: ${DEEPSEEK_API_KEY}

router_settings:
  routing_strategy: "usage-based"
  model_group_alias:
    quick: local-fast
    standard: local-standard
    complex: local-strong
    deep: cloud-pro
```

#### T-R06：成本对比报告

| 模式 | 月均费用（估算） | 适合人群 |
|------|:--------------:|:--------:|
| 全走 DeepSeek API | ~$15-30/月 | 无本地 GPU |
| Trae 直连 Ollama(7B) + 手动切云端 | ~$3-8/月 | 有 8GB+ VRAM |
| LiteLLM 自动路由（本地+云端） | ~$2-5/月 | 追求自动化 |
| 全本地小模型（3B-7B） | 电费 | 对质量不敏感 |

---

### Phase 3：启动 Layer 2-6 核心能力（3-5 天）🧠

#### 重新理解 Layer 2 信息补全

**旧（错）**：拦截 Trae 请求，做意图识别 + 上下文补全 + Prompt 优化 → 再发给模型

**新（对）**：信息补全是 Sidecar 能力——为用户（人）和 Trae（IDE）提供辅助信息，不是改写请求

| 子模块 | 旧定位 | 新定位 |
|--------|-------|-------|
| 意图识别 | 拦截请求→分类→路由 | 作为独立 API 供用户查询"这个问题应该用什么模型" |
| 上下文补全 | 自动注入项目上下文 | 独立知识检索工具，用户/Agent 按需调用 |
| Prompt 优化 | 改写用户 Prompt | 输出 Prompt 优化建议，供用户参考 |
| 模糊意图检测 | 路由前追问 | 独立服务，用户手动调用 |

#### Layer 3 书记员层——按原计划推进

T-001~T-004 基本不变，但采集来源改为：
- 用户手动上报（POST /api/v2/cases）
- 从 Trae 导出对话记录（可选，需要 Trae 开放 API）
- 从 LiteLLM 日志自动采集

#### Layer 4 流程控制 + Layer 5 项目决策 + Layer 6 复盘

保持 V2 架构原设计，不受认知修正影响。

---

### Phase 4：闭环进化（持续）🔄

- 复盘 → 自动更新 LiteLLM 路由配置
- 质量信号 → 自动调整路由参数
- 书记员 → 自动提炼新 Pattern

---

## 四、新旧对比总图

```
旧架构（v1 - 错误）                     新架构（v2 - 修正）
                                                                    
Trae ──→ LLM-Router ──→ LLM            Trae ──→ Ollama（直连，主通路）
         (中间件)               │                │
         ├ router/               │                └──→ DeepSeek API（手动切换）
         ├ preprocessor/         │                
         ├ enhancer/             │                LLM-Router（Sidecar，旁路）
         ├ providers/            │                ├ api/server.py（可选 LiteLLM 代理）
         ├ tracker/              │                ├ tracker/（调用追踪）
         ├ evaluator/            │                ├ evaluator/（质量评估）
         └ frontend/             │                ├ frontend/（Dashboard）
                                 │                ├ Layer 2（信息补全，独立服务）
                                 │                ├ Layer 3（书记员）
                          （所有层                 ├ Layer 4（流程控制）
                           都依赖拦截）              ├ Layer 5（项目管理）
                                                   └ Layer 6（复盘进化）
                                              （大部分层不依赖路由）
```

---

## 五、风险与缓解

| 风险 | 等级 | 缓解 |
|------|:----:|------|
| 用户习惯手动切换后"懒得用" Sidecar | 🟡中 | LiteLLM 代理模式作为中间选项 |
| LiteLLM 代理增加调试复杂度 | 🟢低 | LiteLLM 稳定版，40000+ Stars |
| 切除模块后有依赖未清理 | 🟢低 | 先在 git 分支上操作，逐一验证 |
| Sidecar 数据源不好采集 | 🟡中 | 先支持手动上报，再对接 LiteLLM 日志 |

---

## 六、涉及角色

| Phase | 角色 | 任务 |
|:-----:|:----:|------|
| P0 | 用户 | 验证 Trae 直连 |
| P0 | writing-expert | 输出操作手册 |
| P1 | backend-developer | 切除多余模块、改造 api/tracker |
| P1 | frontend-developer | 适配 Dashboard 数据源 |
| P1 | qa-engineer | 回归测试 |
| P2 | backend-developer | 量化/Prompt 缓存/LiteLLM 配置 |
| P2 | writing-expert | 省钱报告输出 |
| P3 | backend-developer + frontend-developer | Layer 2-6 按原计划推进 |
