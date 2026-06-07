# @weight: 3 | @owner: technical-researcher | @ttl: permanent | @monitor_point: none | @load: on_demand

# RouteLLM 源码架构调研报告

> 调研日期: 2026-05-26
> 项目: [lm-sys/RouteLLM](https://github.com/lm-sys/RouteLLM) (Apache-2.0, ⭐3.2K)
> 论文: [RouteLLM: Learning to Route LLMs with Preference Data](https://arxiv.org/abs/2406.18665)

---

## 一、RouteLLM 定位

RouteLLM 是一个 LLM 路由框架，核心思路是：**在强模型（贵）和弱模型（便宜）之间做二选一路由，简单查询走弱模型，复杂查询走强模型**。

关键数据：可节省 **85% 成本**，同时保持 **GPT-4 95% 性能**。

与 LLM-Router 的核心区别：
- RouteLLM：二选一（强/弱），用 ML 模型做路由决策
- LLM-Router：多路选择（5 种任务类型），用规则引擎做路由决策

---

## 二、核心架构

```
用户请求
    │
    ▼
Controller (controller.py)  ← 兼容 OpenAI SDK 接口
    │
    ├─ 解析 model="router-mf-0.11593"
    │   ├─ router = "mf"
    │   └─ threshold = 0.11593
    │
    ├─ Router.calculate_strong_win_rate(prompt)
    │   └─ 返回 [0,1] 的强模型胜率
    │
    └─ 决策:
        ├─ 胜率 >= threshold → 走强模型
        └─ 胜率 <  threshold → 走弱模型
```

### 2.1 Controller（核心入口）

文件: [routellm/controller.py](https://github.com/lm-sys/RouteLLM/blob/main/routellm/controller.py)

- **兼容器**：完全仿照 OpenAI SDK 接口，`chat.completions.create()` 无缝替换
- **解析规则**：`model="router-mf-0.11593"` → 解析出 router 和 threshold
- **支持的调用方式**：
  - 同步 `completion()` → 底层用 `litellm.completion`
  - 异步 `acompletion()` → 底层用 `litellm.acompletion`

### 2.2 抽象 Router 接口

```python
class Router(abc.ABC):
    @abstractmethod
    def calculate_strong_win_rate(self, prompt) -> float:
        """返回 [0,1] 的强模型胜率"""
        pass

    def route(self, prompt, threshold, routed_pair):
        """路由决策"""
        if self.calculate_strong_win_rate(prompt) >= threshold:
            return routed_pair.strong  # 走强模型
        else:
            return routed_pair.weak     # 走弱模型
```

---

## 三、5 种路由器实现

### 3.1 MF 路由器 ★推荐 — 矩阵分解

文件: [routellm/routers/matrix_factorization/](https://github.com/lm-sys/RouteLLM/tree/main/routellm/routers/matrix_factorization)

- **原理**：学习一个评分函数 `score(model, prompt)` 表示模型回答这个 prompt 的能力
- **训练数据**：Chatbot Arena 的偏好数据（用户投票：模型 A vs 模型 B，谁更好）
- **推理**：`score(强模型, prompt) - score(弱模型, prompt)` = 强模型的相对胜率
- **优点**：轻量级（128 维隐向量），速度快，效果好
- **推荐原因**：官方测评中综合表现最佳，模型体积小

### 3.2 SW Ranking 路由器 — 相似度加权排名

- **原理**：用 Arena 历史投票数据，找到与当前 prompt 最相似的 N 个历史投票，加权计算 Elo
- **流程**：
  1. 用 embedding 将当前 prompt 编码
  2. 与 Arena 数据集的所有 prompt embedding 算余弦相似度
  3. 相似度加权 → 计算 Elo 胜率
- **代价**：每次推理都需要全局相似度搜索（O(n)），embedding 调用需要 OpenAI API

### 3.3 BERT 路由器 — 分类器

- **原理**：训练一个 BERT 分类器（3 分类：强模型赢 / 平局 / 弱模型赢）
- **结构**：`AutoModelForSequenceClassification`，33M 参数
- **推理**：取"强模型赢"概率作为胜率

### 3.4 Causal LLM 路由器 — LLM 分类器

- **原理**：用 Llama-3-8B 做分类器，输入 prompt 输出 5 档评分
- **代价**：推理成本最高，效果不一定最好
- **特点**：有系统消息 + 分类器模板拼接

### 3.5 Random 路由器 — 随机

- **原理**：`random.uniform(0, 1)` ，纯基线对比用

---

## 四、Threshold 校准机制

核心概念：**threshold 控制成本-质量平衡点**。

校准流程：
1. 决定目标：想 50% 请求走强模型 → 查对应 threshold
2. 校准命令：
   ```bash
   python -m routellm.calibrate_threshold \
     --routers mf --strong-model-pct 0.5 --config config.example.yaml
   ```
3. 输出：`For 50.0% strong model calls for mf, threshold = 0.11593`
4. 使用：`model="router-mf-0.11593"`

校准基于 Chatbot Arena 的 55K 条偏好数据。数据增量用 GPT-4 Judge 增强。

---

## 五、路线图：如何升级 LLM-Router

```
当前 LLM-Router             升级方向（借鉴 RouteLLM）
─────────────────           ─────────────────────
规则引擎分类                  ML 路由器 + 规则引擎并存
5 种任务类型                  二选一（强/弱）+ 多路自定义
静态 YAML 配置               阈值可校准 + 质量反馈闭环
无训练流程                   偏好数据训练框架
无基准测试                   标准化 Benchmark 评估
```

### 核心借鉴点

1. **接口规范**：兼容 OpenAI SDK 格式（`model="router-mf-0.5"`），让集成更简单
2. **MF 路由模型**：比 BERT/CausalLLM 轻量、效果好，最适合 LLM-Router 引入
3. **Threshold 校准**：从"写死规则" → "基于数据校准阈值"
4. **偏好数据训练**：收集自己的调用质量数据，训练专属路由模型
5. **评估框架**：标准化评估流程，对比不同路由策略

### 推荐的渐进式升级路径

```
Step 1: 收集质量反馈数据
   └─ 利用现有 quality_score + 用户反馈 → 构建偏好数据集

Step 2: 实现 MF 路由模型
   └─ 借鉴 RouteLLM 的矩阵分解实现，训练 prompt↔model 评分函数

Step 3: 双模式路由
   └─ 规则引擎（兜底）+ ML 路由（主决策），threshold 可在线调整

Step 4: Benchmark 评估
   └─ 标准化测试集，对比规则 vs ML 路由的效果
```
