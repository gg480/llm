# Hermes Agent NAS Docker 安全沙箱方案

> 适用环境：极空间 Z4Pro · ZOS Docker · 中等安全级别
> 目标：防止误操作和简单攻击，不追求军工级安全

---

## 目录

1. [总体架构](#1-总体架构)
2. [Docker 容器隔离](#2-docker-容器隔离)
3. [文件系统访问控制](#3-文件系统访问控制)
4. [网络隔离](#4-网络隔离)
5. [命令执行沙箱](#5-命令执行沙箱)
6. [密钥/凭证管理](#6-密钥凭证管理)
7. [监控与告警](#7-监控与告警)
8. [Docker Compose 配置](#8-docker-compose-配置)
9. [极空间部署注意事项](#9-极空间部署注意事项)
10. [启动与验证流程](#10-启动与验证流程)

---

## 1. 总体架构

```
┌──────────────────────────────────────────────────────────┐
│                    极空间 Z4Pro (ZOS)                      │
│  CPU: Intel N97 · RAM: 16GB · Docker: 26.1.4             │
│                                                           │
│  ┌────────────────────────────────────────────────────┐  │
│  │  Docker 网络: hermes-net (bridge, 内部隔离)         │  │
│  │                                                     │  │
│  │  ┌─────────────────────────────────────────────┐   │  │
│  │  │  hermes-agent 容器                            │   │  │
│  │  │                                               │   │  │
│  │  │  ┌───────────────────┐  ┌─────────────────┐  │   │  │
│  │  │  │  Hermes 主进程     │  │  Playwright      │  │   │  │
│  │  │  │  (非root用户)      │  │  (浏览器沙箱)     │  │   │  │
│  │  │  └───────────────────┘  └─────────────────┘  │   │  │
│  │  │                                               │   │  │
│  │  │  安全层:                                       │   │  │
│  │  │    • read-only rootfs (除 /opt/data, /tmp)     │   │  │
│  │  │    • cap_drop=ALL → cap_add 最小集              │   │  │
│  │  │    • no-new-privileges                         │   │  │
│  │  │    • seccomp 默认 profile                      │   │  │
│  │  │    • pids-limit=256                            │   │  │
│  │  │    • 非root用户运行                             │   │  │
│  │  └─────────────────────────────────────────────┘   │  │
│  │                                                     │  │
│  │  宿主机路径:                                        │  │
│  │  /data_s001/docker/hermes/                          │  │
│  │    ├── data/         → /opt/data (rw, 持久化)       │  │
│  │    ├── workspace/    → /workspace (rw, 工作区)      │  │
│  │    └── logs/         → /var/log/hermes (rw, 日志)   │  │
│  └────────────────────────────────────────────────────┘  │
│                                                           │
│  外部访问:                                                │
│    • Telegram/Discord/Slack → 容器内 Hermes Gateway       │
│    • LLM API (OpenAI/Anthropic/OpenRouter) → 出站网络     │
│    • NAS 管理界面 (192.168.31.8:10000) → 不暴露给容器     │
└──────────────────────────────────────────────────────────┘
```

---

## 2. Docker 容器隔离

### 2.1 权限限制策略

| 策略 | 配置值 | 说明 |
|------|--------|------|
| 特权模式 | `false` | **禁止** — 最基本的安全底线 |
| 用户 | `UID 1001` | 非 root 运行，创建专用 `hermes` 用户 |
| Capabilities | `drop ALL` → `add DAC_OVERRIDE, CHOWN, FOWNER` | 仅保留文件操作必需权限 |
| no-new-privileges | `true` | 阻止通过 `suid` 提权 |
| seccomp | 默认 profile | Docker 默认 seccomp 已拦截 44+ 危险 syscall |
| pids-limit | `256` | 限制进程 fork 炸弹风险 |
| read-only rootfs | `true` | 除挂载卷外所有路径只读 |
| 内存限制 | `4G` | 防止内存耗尽影响 NAS 其他服务 |
| CPU 限制 | `2.0` | 防止 CPU 资源争抢 |

### 2.2 Capabilities 详解

**drop ALL 后仅保留：**

| Capability | 为什么保留 |
|------------|-----------|
| `DAC_OVERIDE` | 允许 Hermes 写入挂载的数据目录（绕过文件权限检查） |
| `CHOWN` | 包管理器（pip/npm）安装时需要修改文件所有者 |
| `FOWNER` | 同上，包管理器需要 |

**明确不添加的能力：**
- `SYS_ADMIN` — 挂载、命名空间操作等逃逸高危
- `SYS_MODULE` — 加载内核模块
- `SYS_PTRACE` — 调试其他进程
- `SYS_RAWIO` — 直接 I/O 操作
- `NET_ADMIN` — 网络配置修改
- `NET_RAW` — 原始套接字

### 2.3 只读文件系统

```
read_only: true
```

容器根文件系统只读，防止 Hermes 或恶意指令修改系统二进制、配置或安装持久后门。

**可写路径（通过卷挂载）：**
- `/opt/data` — Hermes 数据（配置、记忆、技能、会话）
- `/workspace` — 工作区（Hermes 执行命令的目录）
- `/tmp` — 临时文件（挂载 tmpfs，大小限制 512MB）
- `/var/tmp` — 临时文件（挂载 tmpfs，大小限制 256MB）

---

## 3. 文件系统访问控制

### 3.1 目录挂载策略

```
宿主机路径                              容器内路径        权限  用途
/data_s001/docker/hermes/data       → /opt/data        rw    Hermes 持久化数据
/data_s001/docker/hermes/workspace  → /workspace       rw    Hermes 工作区
/data_s001/docker/hermes/logs       → /var/log/hermes   rw    日志输出
```

### 3.2 Hermes 能访问什么

| 路径 | 访问权限 | 说明 |
|------|---------|------|
| `/opt/data/` | 读写 | 配置、记忆、技能、会话 |
| `/workspace/` | 读写 | 命令执行工作区 |
| `/tmp/` | 读写 | 临时文件（tmpfs，512MB 上限） |
| `/var/tmp/` | 读写 | 临时文件（tmpfs，256MB 上限） |
| `/var/log/hermes/` | 读写 | 日志 |
| 其余系统路径 | 只读 | 容器 rootfs |

### 3.3 Hermes 不能访问什么

| 路径 | 原因 |
|------|------|
| NAS 系统管理目录 (e.g. `/etc/zos/`) | 容器隔离，不可见 |
| 其他 Docker 容器数据 | 容器隔离，不可见 |
| NAS 存储池 / 共享文件夹根目录 | 未挂载，不可见 |
| Docker socket (`/var/run/docker.sock`) | **明确不挂载** — 防止容器逃逸 |
| 宿主机 `/proc`、`/sys` | 容器 namespace 隔离 |
| SSH 密钥 (`~/.ssh`) | 未挂载 |
| 其他服务的数据目录 | 未挂载 |

> **关键原则**：只挂载 Hermes 需要的最小目录集。极空间上，在 `/data_s001/docker/hermes/` 下创建专用子目录。

---

## 4. 网络隔离

### 4.1 网络模式

```
network_mode: bridge  (默认桥接网络)
```

使用 Docker 默认 bridge 网络，不共享宿主机网络命名空间。

### 4.2 出站访问策略

| 目标 | 策略 | 说明 |
|------|------|------|
| LLM API (OpenAI/Anthropic/OpenRouter) | ✅ 允许 | Hermes 核心功能必需 |
| Telegram/Discord/Slack API | ✅ 允许 | 消息网关必需 |
| Docker Hub / pip / npm | ✅ 允许 | 包管理 |
| NAS 管理端口 (192.168.31.8:10000) | ❌ 禁止 | 容器不应访问 NAS 管理 |
| 内网其他设备 | ❌ 不建议 | 除非有明确需求 |
| 公网任意地址 | ⚠️ 允许 | 但通过 Hermes 内置审批控制 |

### 4.3 端口映射

```
ports:
  - "8642:8642"   # Hermes Web UI（按需开启）
```

仅暴露 Hermes Web UI 端口。消息网关（Telegram/Discord）通过出站连接工作，不需要入站端口。

### 4.4 网络限制方案

在极空间 Docker 上，原生不支持 `network` 级别的出站规则配置。如需更严格的网络控制，有两种方案：

**方案 A（推荐）：Hermes 内置审批控制**
- 启用 Hermes 的 `approvals.mode: smart` 或 `manual`
- 所有危险命令（包括 curl/wget 等网络操作）需人工审批
- 不需要额外网络配置

**方案 B：额外部署代理容器**
- 部署 `squid` 或 `tinyproxy` 容器作为正向代理
- Hermes 容器仅允许通过代理访问
- 代理配置域名白名单
- 复杂度增加，中等安全级别下不推荐

---

## 5. 命令执行沙箱

### 5.1 Hermes 内置安全机制

Hermes Agent 自身已提供多层安全防护，与 Docker 容器隔离形成互补：

| 机制 | 配置 | 说明 |
|------|------|------|
| 危险命令审批 | `approvals.mode: smart` | LLM 辅助评估风险，低风险自动放行，高风险人工确认 |
| 审批超时 | `approvals.timeout: 60` | 超时默认拒绝 |
| 危险模式列表 | 内置 24+ 种模式 | rm -rf、chmod 777、DROP TABLE 等 |
| 上下文文件扫描 | 默认开启 | 检测 SOUL.md 等文件中的 prompt 注入 |
| 跨会话隔离 | 默认开启 | 会话间数据隔离 |
| 输入净化 | 默认开启 | 工作目录参数白名单验证 |

### 5.2 审批模式推荐

```yaml
# ~/.hermes/config.yaml
approvals:
  mode: smart        # LLM 辅助评估，平衡安全与效率
  timeout: 60        # 60 秒超时拒绝
  cron_mode: deny    # 定时任务触发危险命令时拒绝
```

### 5.3 容器内子进程隔离

Hermes 通过 `execute_code` 和 `terminal` 工具执行的命令，在容器内作为子进程运行。由于容器本身已经是安全边界：

- 容器内危险命令无法影响宿主机
- Hermes 在容器后端运行时**跳过危险命令检查**（因为容器即边界）
- 但建议**仍然启用** `approvals.mode`，防止容器内误操作导致数据丢失

### 5.4 execute_code 安全说明

Hermes 的 `execute_code` 工具会绕过危险命令审批系统。在 Docker 容器中运行时，此工具执行的代码被限制在容器内，但仍可能：
- 删除 `/opt/data` 下的持久化数据
- 耗尽容器资源

**缓解措施：**
- 定期备份 `/data_s001/docker/hermes/data/`
- 设置容器资源限制（CPU/内存/pids）
- 启用 `container_persistent: false` 让工作区临时化（数据不跨会话保留）

---

## 6. 密钥/凭证管理

### 6.1 敏感信息清单

| 密钥 | 用途 | 存储位置 |
|------|------|---------|
| `ANTHROPIC_API_KEY` | Claude 模型调用 | `.env` 文件（挂载卷内） |
| `OPENAI_API_KEY` | OpenAI 模型调用 | `.env` 文件 |
| `OPENROUTER_API_KEY` | OpenRouter 路由 | `.env` 文件 |
| `TELEGRAM_BOT_TOKEN` | Telegram 网关 | `.env` 文件 |
| `DISCORD_BOT_TOKEN` | Discord 网关 | `.env` 文件 |
| `SLACK_BOT_TOKEN` | Slack 网关 | `.env` 文件 |

### 6.2 安全存储方案

**方案：`.env` 文件 + 容器卷挂载**

```bash
# 在宿主机上创建 .env 文件
# 路径: /data_s001/docker/hermes/data/.env

# 权限设置（极空间上通过文件管理器设置权限为仅所有者可读）
# 极空间操作: 右键文件 → 权限设置 → 仅所有者读取
```

**安全要点：**
1. `.env` 文件位于挂载卷中，不打包进镜像
2. 文件权限设为 `600`（仅所有者可读写）
3. 容器内非 root 用户（UID 1001）需能读取此文件
4. Hermes 的 MCP 凭据过滤机制会隔离子进程的环境变量

### 6.3 不做什么

- ❌ 不将密钥硬编码到 Dockerfile 或镜像中
- ❌ 不通过 `-e` 参数在 docker run 命令行中明文传递（会被 `ps` 看到）
- ❌ 不挂载 Docker socket（防止容器获取宿主机所有密钥）
- ❌ 不使用 `--privileged` 模式

---

## 7. 监控与告警

### 7.1 容器级别监控

| 指标 | 命令 | 频率 |
|------|------|------|
| 容器状态 | `docker ps --filter name=hermes` | 每 5 分钟 |
| 资源使用 | `docker stats hermes --no-stream` | 每 5 分钟 |
| 容器日志 | `docker logs --tail 50 hermes` | 异常时 |
| 重启次数 | `docker inspect hermes -f '{{.RestartCount}}'` | 每日 |

### 7.2 行为异常检测

| 异常行为 | 检测方式 | 响应 |
|---------|---------|------|
| 容器频繁重启 | RestartCount > 5 / 小时 | 检查日志，回滚配置 |
| 内存持续飙升 | 接近 4G 限制 | 检查是否有死循环或 fork 炸弹 |
| CPU 持续 100% | 超过 5 分钟 | 重启容器 |
| 磁盘写入暴增 | 日志文件异常增长 | 检查是否有日志轰炸 |
| 大量出站连接 | 网络流量异常 | 检查是否有数据外泄 |

### 7.3 极空间上的监控方式

极空间 Docker 管理界面提供基础的容器状态和资源监控。对于更详细的监控：

```bash
# 通过 nas-connect 执行
# 查看容器资源使用
docker stats hermes --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.NetIO}}"

# 查看容器日志（最近 50 行）
docker logs --tail 50 hermes

# 查看容器重启次数
docker inspect hermes -f '{{.RestartCount}}'
```

### 7.4 备份策略

```bash
# 每日备份 Hermes 数据
# 在 NAS 上设置定时任务
tar -czf /data_s001/docker/hermes/backups/hermes-$(date +%Y%m%d).tar.gz \
  -C /data_s001/docker/hermes data/

# 保留最近 7 天的备份
find /data_s001/docker/hermes/backups/ -name "hermes-*.tar.gz" -mtime +7 -delete
```

---

## 8. Docker Compose 配置

### 8.1 docker-compose.yml

```yaml
version: "3.8"

services:
  hermes:
    # 使用官方镜像，指定版本而非 latest
    image: nousresearch/hermes-agent:0.8.0
    container_name: hermes
    restart: unless-stopped

    # 以非 root 用户运行（容器内创建的用户 UID 1001）
    # 注意：官方镜像默认 root，需在 entrypoint 中切换
    # 如果官方镜像不支持，可在 command 中通过 su-exec 切换
    user: "1001:1001"

    # 网关模式启动
    command: gateway run

    # 安全配置
    security_opt:
      - no-new-privileges:true
      # 使用 Docker 默认 seccomp profile（已拦截 44+ 危险 syscall）
      # 如需自定义 seccomp，取消下面注释并创建 seccomp-profile.json
      # - seccomp=/opt/data/seccomp-profile.json

    # Capabilities 最小权限
    cap_drop:
      - ALL
    cap_add:
      - DAC_OVERRIDE    # 允许写入挂载目录
      - CHOWN           # 包管理器需要
      - FOWNER          # 包管理器需要

    # 只读根文件系统
    read_only: true

    # 资源限制
    deploy:
      resources:
        limits:
          memory: 4G
          cpus: "2.0"

    # 进程限制
    pids_limit: 256

    # 共享内存（Playwright 需要）
    shm_size: 1g

    # 网络配置
    networks:
      - hermes-net
    ports:
      # Web UI（按需开启）
      - "8642:8642"

    # 卷挂载
    volumes:
      # Hermes 数据持久化
      - /data_s001/docker/hermes/data:/opt/data:rw
      # 工作区
      - /data_s001/docker/hermes/workspace:/workspace:rw
      # 日志
      - /data_s001/docker/hermes/logs:/var/log/hermes:rw

    # tmpfs 临时目录
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=512m
      - /var/tmp:rw,noexec,nosuid,size=256m

    # 环境变量（仅传递必要的，其余从 .env 文件读取）
    # 密钥存储在挂载卷的 .env 文件中，不写在 compose 里
    environment:
      - HERMES_DATA_DIR=/opt/data
      - TERM=xterm-256color

    # 健康检查
    healthcheck:
      test: ["CMD", "hermes", "doctor"]
      interval: 60s
      timeout: 10s
      retries: 3
      start_period: 30s

    # 日志配置
    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "3"

networks:
  hermes-net:
    driver: bridge
    name: hermes-net
```

### 8.2 .env 文件模板

创建 `/data_s001/docker/hermes/data/.env`：

```bash
# ============================================
# Hermes Agent 密钥配置
# 路径: /data_s001/docker/hermes/data/.env
# 权限: 600 (仅所有者可读写)
# ============================================

# --- LLM Provider (至少配置一个) ---
# ANTHROPIC_API_KEY=sk-ant-xxxxxxxxxx
# OPENAI_API_KEY=sk-xxxxxxxxxx
# OPENROUTER_API_KEY=sk-or-xxxxxxxxxx

# --- 消息网关 (按需配置) ---
# TELEGRAM_BOT_TOKEN=xxxxxxxxx:xxxxxxxxxx
# DISCORD_BOT_TOKEN=xxxxxxxxxx
# SLACK_BOT_TOKEN=xxxxxxxxxx
# SLACK_APP_TOKEN=xxxxxxxxxx
# WHATSAPP_API_KEY=xxxxxxxxxx

# --- 用户授权 ---
# GATEWAY_ALLOW_ALL_USERS=false
# TELEGRAM_ALLOWED_USERS=123456789
# DISCORD_ALLOWED_USERS=111222333444555666

# --- Hermes 配置 ---
HERMES_DATA_DIR=/opt/data
```

### 8.3 Hermes config.yaml 安全配置

创建 `/data_s001/docker/hermes/data/config.yaml`：

```yaml
# Hermes Agent 安全配置
# 路径: /opt/data/config.yaml

approvals:
  mode: smart              # LLM 辅助风险判断
  timeout: 60              # 超时默认拒绝
  cron_mode: deny          # 定时任务遇到危险命令拒绝
  mcp_reload_confirm: true
  destructive_slash_confirm: true

terminal:
  backend: docker          # 使用 Docker 作为终端后端
  docker_image: "nikolaik/python-nodejs:python3.11-nodejs20"
  docker_forward_env: []   # 不透传环境变量到子容器
  container_cpu: 1         # 子容器 CPU 限制
  container_memory: 2048   # 子容器内存限制 (MB)
  container_disk: 10240    # 子容器磁盘限制 (MB)
  container_persistent: false  # 工作区不跨会话持久化

gateway:
  terminal_backend: docker # 网关会话使用容器隔离
  sandbox_lifetime: 3600   # 沙箱 1 小时无活动自动清理
```

> **注意**：上述 `terminal.backend: docker` 配置意味着 Hermes 会在容器内再创建子容器来执行命令。如果不需要这种双层隔离，或者极空间 Docker 不支持嵌套容器，请将 `terminal.backend` 设为 `local`（此时容器本身就是隔离边界）。

---

## 9. 极空间部署注意事项

### 9.1 极空间 Docker 特性

| 特性 | 说明 |
|------|------|
| 架构 | x86_64 (Z4 Pro 标准版 N97 / 性能版 N305) |
| Docker 版本 | 极空间内置 Docker，通过 ZOS 应用中心安装 |
| 存储位置 | 推荐 `/data_s001/docker/`（7.3T 存储池） |
| 网络 | 支持 bridge/host 模式，不支持 macvlan/ipvlan |
| 权限 | 共享文件夹需手动赋予"最大读写权限" |

### 9.2 部署前准备

```bash
# 1. 创建 Hermes 专用目录
# 路径: /data_s001/docker/hermes/
#   ├── data/
#   ├── workspace/
#   └── logs/

# 2. 设置目录权限
# 在极空间文件管理器中，对每个目录:
# 右键 → 权限设置 → 勾选"最大读写权限"
```

### 9.3 使用 nas-connect 部署

```bash
# 通过 nas-connect 连接到 NAS
# 然后执行:

# 创建目录结构
sudo mkdir -p /data_s001/docker/hermes/{data,workspace,logs}

# 上传 docker-compose.yml 到 NAS
# 将本地的 docker-compose.yml 复制到 NAS
# 路径: /data_s001/docker/hermes/docker-compose.yml

# 创建 .env 文件
touch /data_s001/docker/hermes/data/.env
chmod 600 /data_s001/docker/hermes/data/.env
# 编辑 .env 填入 API 密钥

# 启动容器
cd /data_s001/docker/hermes
sudo docker compose up -d

# 查看日志
sudo docker compose logs -f hermes
```

### 9.4 首次启动流程

```bash
# 步骤 1: 先以交互模式运行设置向导
sudo docker run -it --rm \
  -v /data_s001/docker/hermes/data:/opt/data \
  nousresearch/hermes-agent:0.8.0 setup

# 步骤 2: 验证配置
sudo docker run -it --rm \
  -v /data_s001/docker/hermes/data:/opt/data \
  nousresearch/hermes-agent:0.8.0 doctor

# 步骤 3: 测试聊天
sudo docker run -it --rm \
  -v /data_s001/docker/hermes/data:/opt/data \
  nousresearch/hermes-agent:0.8.0 chat -q "Hello, what model are you using?"

# 步骤 4: 启动网关（后台运行）
docker compose up -d
```

---

## 10. 启动与验证流程

### 10.1 快速启动

```bash
# 1. 确保目录和权限已设置
# 2. 确保 .env 已配置
# 3. 启动
cd /data_s001/docker/hermes
sudo docker compose up -d

# 4. 验证
sudo docker compose ps
sudo docker compose logs -f hermes
```

### 10.2 健康检查

```bash
# 容器状态
docker ps --filter name=hermes --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"

# 内部健康检查
docker exec hermes hermes doctor

# 验证配置
docker exec hermes hermes config path
docker exec hermes hermes config env-path

# 测试聊天
docker exec hermes hermes chat -q "Reply with the active provider name and one sentence."
```

### 10.3 安全验证清单

- [ ] 容器以非 root 用户运行（`docker exec hermes whoami`）
- [ ] 容器 rootfs 只读（尝试 `docker exec hermes touch /test.txt` 应失败）
- [ ] 危险 capabilities 已删除（`docker exec hermes capsh --print` 检查）
- [ ] no-new-privileges 已启用
- [ ] Docker socket 未挂载
- [ ] `.env` 文件权限为 600
- [ ] 资源限制已生效（`docker stats hermes` 检查）
- [ ] 网络隔离正常（容器无法访问 NAS 管理端口）

---

## 附录：安全风险矩阵

| 风险 | 可能性 | 影响 | 缓解措施 |
|------|:------:|:----:|---------|
| Prompt 注入导致误操作 | 中 | 中 | Docker 隔离 + 危险命令审批 + 只读 rootfs |
| API 密钥泄露 | 低 | 高 | `.env` 文件权限 600 + 不挂载 docker.sock |
| 容器逃逸 | 极低 | 高 | cap_drop ALL + no-new-privileges + seccomp |
| 资源耗尽 DoS | 低 | 中 | CPU/内存/pids 限制 |
| 数据持久化丢失 | 低 | 中 | 定期备份 `/data_s001/docker/hermes/data/` |
| 网络数据外泄 | 低 | 中 | Hermes 审批控制出站命令 |
| 浏览器工具滥用 | 中 | 低 | Playwright 运行在容器内，无法访问内网 |
