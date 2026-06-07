# 铁锚框架 · 用户测试指南
## 不懂代码也能跑一圈
> 2026-06-01

---

## 先看一句话

这是 AI 开发的管理工具，不是给你直接用的产品。
它管的是"AI 写的代码好不好、偏没偏"，它本身不是一个聊天软件或业务系统。

所以测试方式就是：**让 AI 干活，看它管不管得住。**

---

## 第一步：启动服务

有两种方式，选一种就行：

### 方式 A：一次性启动（推荐临时测试用）

```powershell
cd llm-router

# 终端 1：启动 Ollama（如果要用本地模型）
ollama serve

# 终端 2：启动后端 API
python -m uvicorn backend.api.server:app --host 0.0.0.0 --port 9433
```

看到这行字就说明启动成功了：
```
Uvicorn running on http://localhost:9433
```

### 方式 B：注册为 Windows 服务（推荐长期运行用）

需要管理员权限，开机自动启动，不用每次手动开终端：

```powershell
# 安装服务（只需一次）
powershell -File scripts\install-services.ps1

# 启动服务
net start LLMRouter-Backend

# 想看日志
Get-Content "$env:USERPROFILE\.llm-router\logs\backend.log" -Tail 20

# 哪天不想用了就停
net stop LLMRouter-Backend
```

> 首次部署前，记得先配置环境变量和安装依赖。完整操作指南见 [ops-manual.md](ops-manual.md)。

---

## 第二步：确认活着的

在浏览器打开 http://localhost:9433/api/v2/health

如果看到类似这样的返回，说明所有模块都活着：

```json
{"success":true,"data":{"collector":true,"retriever":true,"miner":true}}
```

---

## 第三步：试核心功能（5分钟测试）

### 测试1：让 AI 聊个天

```bash
curl -X POST http://localhost:9433/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"task_id":"quick-response","message":"用 Python 写一个计算圆的面积的函数"}'
```

你会收到 AI 回复的代码。这说明路由和对话链路通了。

---

### 测试2：记录一条案例

```bash
curl -X POST http://localhost:9433/api/v2/calls/record \
  -H "Content-Type: application/json" \
  -d '{"intent":"code-generation","user_input":"写一个函数","response_content":"def foo(): pass","provider":"test","model":"test-model","cost":0.01,"tags":["test"]}'
```

返回 `{"success":true,"data":{"id":1}}` 说明记录成功。
书记员已记下这笔账。

---

### 测试3：搜一下刚才的记录

```bash
curl "http://localhost:9433/api/v2/cases?q=函数&limit=3"
```

能看到刚才记的那条案例回来了。说明检索链路通了。

---

### 测试4：发一条操作日志（假装是部署后的数据回流）

```bash
curl -X POST http://localhost:9433/api/v2/feedback/ops-logs \
  -H "Content-Type: application/json" \
  -d '{"project_id":"demo","event_type":"operation_chain","user_action_sequence":[{"action":"click_search","ts":100},{"action":"click_result","ts":2500}],"waiting_time_ms":2400,"context":{"page":"/search"}}'
```

返回 `{"status":"received","feedback_id":"fb-..."}` 说明反馈入口通了。

---

### 测试5：打个分试试

```bash
curl -X POST http://localhost:9433/api/v2/feedback/annotations \
  -H "Content-Type: application/json" \
  -d '{"project_id":"demo","target_feature":"搜索功能","rating":"smooth","context":{"page":"/search"}}'
```

返回 `{"status":"received","feedback_id":"ann-..."}` 说明标注入口通了。

---

## 第四步：看看系统状态

打开这些链接（在浏览器或 curl 都行）：

| 链接 | 看什么 |
|------|--------|
| http://localhost:9433/api/v1/stats | 全局统计数据（调用次数/成本/错误率） |
| http://localhost:9433/api/v1/costs | 各模型的成本分布 |
| http://localhost:9433/api/v1/quality | 最近产出的质量评分 |
| http://localhost:9433/api/v1/failures | 出过的错 |
| http://localhost:9433/api/v2/patterns | PatternMiner 挖掘出的路由模式 |
| http://localhost:9433/api/v2/decisions/accuracy | 决策准确率统计 |

---

## 如果报错了怎么办

### 报 500

说明后端有 Bug。看终端里打印的报错信息，复制给我排查。

### 报 Connection refused

说明后端没启动。回到第一步先启动服务。

### 报 422

说明你发的数据格式不对。对照文档检查字段名和类型。

### 什么也不返回

可能是端口错了。确认是 8000 不是别的端口。

---

## 总结

| 测试 | 验证了什么 | 成功了就看 |
|:----:|-----------|:---------:|
| 聊天 | 路由链路通了 | 有代码返回 |
| 记案例 | 书记员在记录 | 返回 id |
| 搜案例 | 检索链路通了 | 搜得到 |
| 发日志 | 反馈入口通了 | 收到 feedback_id |
| 打标注 | 用户反馈链路通了 | 收到 annotation_id |
| 看统计 | 数据聚合正常 | 有数字出来 |

以上 6 步全部走通，说明铁锚框架的骨架在正常运转。
