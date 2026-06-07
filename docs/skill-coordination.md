# Skill 项目配合指南

> 本文档面向 **llm 项目** 的开发智能体，说明如何与 **skill 项目**（`d:\02工作\skill`）配合开发。
> 你可以将本文档作为开发视角的"对方项目 API 参考"，随时查阅。

---

## 一、Skill 项目是谁

Skill 项目是**知识提供层 + 自动迭代开发引擎**，运行在两个端口：

| 服务 | 端口 | 定位 | 技术栈 |
|:----|:----:|:------|:------:|
| **Knowledge Service** | `:18787` | 知识检索 / 经验记录 / 决策矩阵 | Node.js + Express |
| **Auto-Dev Engine** | 无独立端口 | LangGraph 状态机，通过 LiteLLM 与你交互 | Python + LangGraph |

你可以把它理解为：
- **知识库**——存了 vendor 仓库（61 Skill + 147 Agent）+ 经验记录 + 用户画像
- **自动编码器**——能自动规划→写代码→测试→修正，但不自带 LLM，**需要你的 LiteLLM 来干活**

---

## 二、Skill 依赖你什么

当前只有 **1 个依赖**，但这是关键依赖：

### LiteLLM (`localhost:4000`)

auto_dev 模块的 PLAN 和 CODE 节点直接调用你的 LiteLLM：

```
auto_dev plan_node ──→ POST /v1/chat/completions ──→ 生成开发计划（JSON）
auto_dev code_node ──→ POST /v1/chat/completions ──→ 生成代码文件（##FILE: 标记）
```

**要求你的 LiteLLM 必须**：
- 注册了 `deepseek-v4-flash` 模型（或 skill 端 `config.yaml` 中配置的其他模型）
- 支持 `qwen2.5:7b` 作为降级模型
- 返回标准 OpenAI 格式的 `choices[0].message.content`

> ⚠️ 如果你的 LiteLLM 不可用，auto_dev 会自动降级到占位模板（不报错，但生成的代码是模板），所以 **最好保证 LiteLLM 常开**。

---

## 三、你依赖 Skill 什么

### 3.1 现有依赖

| 端点 | 用途 | 调用方 |
|:----|:----|:-------|
| `GET :18787/api/v2/knowledge/search?q=xxx` | 知识检索 | llm enhancer 模块 |
| `POST :18787/api/v2/knowledge/record` | 记录经验 | llm 完成回调 |
| `GET :18787/api/v2/decision-matrix` | 查询阶段映射 | llm 决策 |

### 3.2 Sprint 9 新增依赖（T-S1-001 完成前不可用）

auto_dev 完成后会向你推送数据：

```
auto_dev complete_node ──→ POST :9433/api/v2/calls/record    (迭代记录)
auto_dev degrade_node  ──→ POST :9433/api/v2/cases           (完整案例)
```

同时 auto_dev 也会从你这里拉取历史经验：

```
auto_dev plan_node ──→ GET :9433/api/v2/patterns?q=xxx    (成功模式)
auto_dev plan_node ──→ GET :9433/api/v2/cases?q=xxx       (相似案例)
```

**对你来说**：你只需要保证 `:9433` 的 API 稳定即可。auto_dev 端会做静默降级，你的服务挂了也不影响它运行。

---

## 四、两项目配合原则

### 4.1 接口契约优先

**任何时候**，如果一个改动会改变两项目之间的接口（URL、请求格式、响应格式、端口号），必须先更新接口契约再改代码。

当前已知接口契约：

| 接口方向 | 方法 | 路径 | 状态 |
|:-------|:----:|:----|:----:|
| skill → llm | POST | `:4000/v1/chat/completions` | ✅ 稳定（OpenAI 标准） |
| skill → llm | POST | `:9433/api/v2/calls/record` | 🔧 即将打通（T-S1-001） |
| skill → llm | POST | `:9433/api/v2/cases` | 🔧 即将打通（T-S1-001） |
| skill → llm | GET | `:9433/api/v2/patterns` | 🔧 即将打通（T-S2-001） |
| skill → llm | GET | `:9433/api/v2/cases` | 🔧 即将打通（T-S2-001） |
| llm → skill | GET | `:18787/api/v2/knowledge/search` | ✅ 稳定 |
| llm → skill | POST | `:18787/api/v2/knowledge/record` | ✅ 稳定 |

### 4.2 降级优先于阻塞

所有跨项目调用都必须遵循 **"降级优先"** 原则：

```
调用对方 API → 成功 → 继续
             → 失败（超时/拒绝/404） → 静默降级 → 继续不中断
```

**绝不**因为对方服务没启动就让自己的流程卡住。如果你发现 skill 的 API 返回异常，不要改自己的代码——先检查 skill 服务是否在 `:18787` 运行。

### 4.3 配置优于硬编码

两项目之间所有的 URL、端口、模型名，都应该可配置：

- **skill 端**：`server/config.yaml` → `auto_dev.llm_url` / `auto_dev.plan_model`
- **llm 端**：`backend/config.yaml` → 已定义，新增缓存相关配置

不要在任何代码中硬编码 `localhost:4000` 或 `localhost:18787` 这种地址。

### 4.4 改动通知

如果你需要改动以下内容，**请在改动前知会 skill 项目**：

- [ ] 修改 LiteLLM 的 API 响应格式（非标准 OpenAI 格式）
- [ ] 修改 `:9433` 的 API 端点签名
- [ ] 修改 LiteLLM 的端口号
- [ ] 修改 Ollama 的默认模型名
- [ ] 停用或替换某个模型

如果你只是新增功能（如 Prompt 缓存、SOP 引擎），**不需要通知**，独立开发即可。

---

## 五、Sprint 9 协作节奏

```
Day 1-2       Day 2-3        Day 3-4        Day 4-5
───────       ───────       ────────       ────────
skill端:      skill端:      skill端:      集成验证
  scribe集成   配置化        Mem0部署
  (T-S1-001)  (T-S1-002)   (T-S3-002)
                                          
llm端:        llm端:        llm端:
  省钱落地     SOP引擎      独立测试
  (T-LLM-001) (T-LLM-002)
                           
                           skill端:
                             scribe数据回流
                             (T-S2-001)
```

**关键检查点**：
- Day 2 末：双向接口联调（auto_dev → scribe）
- Day 4 末：全链路集成验证（auto_dev → LiteLLM → scribe → auto_dev 参考）

---

## 六、常用排查命令

```powershell
# 检查 skill 知识服务
curl http://localhost:18787/health

# 检查 auto_dev 能否调用你的 LiteLLM
curl http://localhost:4000/v1/chat/completions `
  -H "Content-Type: application/json" `
  -d '{"model":"deepseek-v4-flash","messages":[{"role":"user","content":"hello"}]}'

# 检查你的书记员 API
curl http://localhost:9433/api/v2/health

# 查看 auto_dev 完整测试
cd D:\02工作\skill
python -m pytest server/auto_dev/tests/ -v
```
