# LLM-Router 配置与操作标准

> 适用版本: Sprint 13 | 最后更新: 2026-06-01

---

## 一、前置依赖

| 组件 | 版本要求 | 验证命令 |
|:----|:--------:|:--------|
| Python | >= 3.10 | `python --version` |
| Node.js | >= 18 | `node --version` |
| pnpm | >= 8 | `pnpm --version` |
| Ollama | >= 0.3 | `ollama --version` |
| Git | 任意 | `git --version` |

### 1.1 Python 依赖安装

```powershell
cd llm-router
pip install -r backend\requirements.txt
```

### 1.2 前端依赖安装（仅开发时需要）

```powershell
cd llm-router/frontend
pnpm install
```

> 生产环境不需要：`frontend/dist/` 已构建好，由 FastAPI 直接托管。

### 1.3 Ollama 模型拉取

```powershell
ollama pull qwen2.5:7b
ollama pull qwen2.5:7b-q4_k_m   # 可选，省显存版
```

---

## 二、环境变量配置（必做）

复制 `.env.example` 为 `.env`（仅用于参考），实际通过系统环境变量设置：

```powershell
# 设置 DeepSeek API Key（云端路由使用）
[Environment]::SetEnvironmentVariable("DEEPSEEK_API_KEY", "sk-你的key", "User")

# LiteLLM 代理（如果开启）
[Environment]::SetEnvironmentVariable("LITELLM_API_KEY", "sk-任意值", "User")
```

验证环境变量：

```powershell
echo $env:DEEPSEEK_API_KEY
```

> 环境变量设置后需要**重新打开终端**才生效。

---

## 三、配置清单（3 个文件）

### 文件 1: `backend/config.yaml` — 主配置

已经配好，一般不需要改。你可能关心的节：

```yaml
# 切换云端模型（如果 DeepSeek API Key 配了，默认可用）
# 想换模型？改这里的 model id 即可
providers:
  deepseek:
    enabled: true        # 设 false 禁用云端路由，只用本地

# SOP 自动触发（默认关闭）
sop:
  auto_trigger:
    enabled: false       # 设 true 开启自动创建 SOP
```

### 文件 2: `backend/litellm_config.yaml` — LiteLLM 代理配置

已经配好，指定了 3 个模型，回调也已指向正确的后端端口 9433。

### 文件 3: `backend/routes/feedback.py` — 反馈路由（已就绪）

无需配置，已注册到 server.py。

---

## 四、启动操作（选一种模式）

### 模式 1: 全量模式（Ollama + LiteLLM + Backend）

```powershell
# 终端 1: 确保 Ollama 运行
ollama serve

# 终端 2: LiteLLM 代理
litellm --config backend\litellm_config.yaml --port 4000 --num_workers 1

# 终端 3: 后端 API（托管前端面板）
python -m uvicorn backend.api.server:app --host 0.0.0.0 --port 9433
```

### 模式 2: Web 模式（Ollama + Backend，无 LiteLLM）——推荐日常用

```powershell
# 终端 1: Ollama
ollama serve

# 终端 2: 后端 API
python -m uvicorn backend.api.server:app --host 0.0.0.0 --port 9433
```

### 模式 3: 一键启动脚本

```powershell
# 全量
.\llm-router.bat

# 仅 Backend
.\llm-router.bat lite

# Ollama + Backend
.\llm-router.bat web
```

---

## 五、启动后验证

### 5.1 检查后端 API

```powershell
# 健康检查
curl http://localhost:9433/api/v2/health
# → {"success":true,"data":{"collector":true,"retriever":true,...}}

# 总览统计
curl http://localhost:9433/api/v1/stats
```

### 5.2 检查 LiteLLM（如果启动了）

```powershell
# 列出注册的模型
curl http://localhost:4000/v1/models | ConvertFrom-Json | Select-Object -ExpandProperty data
```

### 5.3 检查前端面板

浏览器打开 `http://localhost:9433`，应该看到 LLM-Router Dashboard。

页面导航：
| 页面 | 路径 | 说明 |
|:----|:----|:------|
| 总览 | `/` | 系统概览 + 成本/质量 + 缓存 + Skill连接 |
| 调用记录 | `/calls` | 所有 LLM 调用历史 |
| 成本分析 | `/costs` | 按 Provider/日期 的成本分布 |
| 质量评估 | `/quality` | 响应质量评分与优化建议 |
| 路由详情 | `/routing` | 路由决策链路 + 模式数据 |
| 案例库 | `/cases` | 书记员案例库（搜索/过滤/手动上报）|
| 模式发现 | `/patterns` | 自动挖掘的成功模式 |
| 每日复盘 | `/review` | 质量分布 + 优化建议 |
| 反馈日志 | — | 后续 Sprint 上线 |

---

## 六、两种使用方式

### 方式 A：Trae 直连 Ollama（主通路，推荐）

在 Trae IDE 中设置：
1. 打开 Trae 设置 → 模型配置
2. 自定义 API Provider
3. 填入：
   - **URL**: `http://localhost:11434/v1`
   - **Key**: 任意值
   - **模型 ID**: `qwen2.5:7b`
4. 保存，开始对话

> 切换模型：在 Trae 中手动选，不需要经过 LLM-Router。
> LLM-Router 会通过 LiteLLM 回调自动记录你的调用。

### 方式 B：通过 LiteLLM 代理（需要自动路由时）

在 Trae IDE 中设置：
1. 自定义 API Provider
2. 填入：
   - **URL**: `http://localhost:4000/v1`
   - **Key**: 任意值
   - **模型 ID**: 可选 `qwen2.5:7b` / `deepseek-v4-flash` / `deepseek-v4-pro`

> 代理模式下，LiteLLM 会自动记录每次调用并通过 webhook 推送到书记员数据库。

---

## 七、日常操作标准

### 7.1 每日启动流程

```powershell
# 1. 启动 Ollama
ollama serve

# 2. 启动后端
python -m uvicorn backend.api.server:app --host 0.0.0.0 --port 9433

# 3. 打开面板
start http://localhost:9433
```

### 7.2 查看运行状态

```powershell
# 所有相关进程
Get-Process | Where-Object { $_.ProcessName -match 'ollama|litellm|python|node' }

# 后端日志
Get-Content "$env:USERPROFILE\.llm-router\logs\backend.log" -Tail 20

# LiteLLM 日志
Get-Content "$env:USERPROFILE\.llm-router\logs\litellm.log" -Tail 20
```

### 7.3 停止服务

```powershell
# 停止所有
Stop-Process -Name ollama,litellm,python -Force
```

### 7.4 数据维护

```powershell
# 清空缓存（不丢案例数据）
curl -X POST http://localhost:9433/api/v1/cache/clear

# 查看案例库
curl http://localhost:9433/api/v2/cases?limit=10

# 查看调用统计
curl http://localhost:9433/api/v2/stats
```

---

## 八、配置变更流程

### 8.1 添加新模型

1. 先在 Ollama 拉模型：`ollama pull <模型名>`
2. 编辑 `backend/config.yaml`，在 `ollama.models` 下新增条目
3. 编辑 `backend/litellm_config.yaml`，在 `model_list` 下新增条目
4. 重启后端和 LiteLLM

### 8.2 修改后端端口

1. 改启动命令中的 `--port` 参数
2. 改 `backend/litellm_config.yaml` 中 `success_callback` 的端口
3. 改 `frontend/vite.config.ts` 中 proxy target（开发时）
4. 改 `scripts/install-services.ps1` 中的端口参数（Windows 服务时）

### 8.3 切换数据库路径

编辑 `backend/config.yaml` 中的 `storage.db_path`，然后重启。

---

## 九、故障排查

### 问题: 打开 http://localhost:9433 白屏

```powershell
# 确认后端是否在运行
curl http://localhost:9433/api/v1/stats

# 确认前端 dist 是否存在
ls frontend\dist\index.html
```

### 问题: API 返回空数据

```powershell
# 检查 SQLite 数据库
python -c "
from pathlib import Path
import sqlite3
home = str(Path.home())
print(f'检查默认路径: {home}\\.llm-router\\calls.db')
print(f'检查 scribe 路径: {home}\\.llm-router\\scribe.db')
"
```

### 问题: LiteLLM 启动失败

```powershell
# 检查端口占用
netstat -ano | findstr :4000

# 检查配置语法
python -c "import yaml; yaml.safe_load(open('backend/litellm_config.yaml'))"
```

---

## 十、Windows 服务安装（可选）

需要管理员权限，开机自动启动：

```powershell
# 安装服务
powershell -File scripts\install-services.ps1

# 启动服务
net start LLMRouter-LiteLLM
net start LLMRouter-Backend

# 停止服务
net stop LLMRouter-Backend
net stop LLMRouter-LiteLLM

# 卸载服务
powershell -File scripts\install-services.ps1 -Uninstall
```

> 需要 `nssm.exe` 已内置在 `scripts/nssm.exe`。

---

## 附录：端口号总表

| 端口 | 服务 | 用途 |
|:----:|:----|:------|
| 11434 | Ollama | 本地大模型推理 |
| 4000 | LiteLLM Proxy | 统一模型路由代理 |
| 9433 | Backend API | 后端 API + Web UI |
| 5173 | Vite Dev Server | 前端开发服务器 |
| 18787 | Skill Knowledge | 中枢仓库知识服务 |
| 8765 | Decision Gateway | 决策网关 |
