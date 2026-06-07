---
name: deploy-sop
description: |
  部署标准化流程。确保每次部署前经过完整的检查清单验证，
  包括环境配置一致性、依赖完整性、健康检查通过。
  支持自动回滚和部署日志追溯。
  @owner: devops-engineer
  @monitor_point: build_integrity, cost_anomaly
dependencies:
  skills:
    - deploy-check
  memory:
    - current-sprint.md
  config:
    - backend/deploy-log.json
---

# 部署标准化流程 — Deploy SOP

## 任务目标

- 确保每次部署前经过完整的检查清单验证
- 环境配置一致性、依赖完整性、健康检查通过
- 部署失败自动回滚到上一个稳定版本
- 部署日志可追溯（时间戳 + commit hash）

与 `deploy-check` 的关系：`deploy-check` 是部署**前的检查**（静态检查清单），`deploy-sop` 是**全流程 SOP**（从触发到验证再到回滚）。`deploy-sop` 的 Step 4 中调用 `deploy-check` 进行前置检查，不重复定义检查项。

## 触发条件

| 场景 | 调用 | 说明 |
|------|:----:|------|
| 首次部署到新环境 | 是 | 全流程执行 |
| 版本发布（生产环境） | 是 | 全流程执行 |
| 配置变更后重新部署 | 是 | 跳过 Step 1/3 |
| 开发环境日常更新 | 否 | 直接 git pull + 重启 |
| 仅前端变更 | 否 | 跳过后端检查项 |

## ⚠️ SOP 步骤（不可跳过）

```
Step 1: 部署前准备
    ├─ 确认当前分支已合并到目标分支（main / release）
    ├─ 确认版本号已更新（backend/__init__.py 或 package.json）
    └─ 读取 deployment target 配置（dev / staging / prod）

    [HUMAN-REVIEW 点说明]:
    - 生产环境部署前 → 输出完整变更日志供人工审批
    - dev / staging → 自动执行，无需审批
    ↓

Step 2: 构建验证
    ├─ 后端：`python -m pytest tests/ -x --tb=no -q`（必须全通过）
    ├─ 前端：`cd frontend && pnpm build`（零 error）
    └─ 构建产物完整性检查（文件存在 + 非空）
    ↓

Step 3: 依赖检查
    ├─ Python 依赖：`pip list --format=freeze` 对比 requirements.txt
    ├─ Node 依赖：`cd frontend && pnpm audit` 检查安全漏洞
    └─ 新依赖引入确认：对比上次部署的依赖清单
    ↓

Step 4: 前置检查（调用 deploy-check）
    ├─ 环境变量检查（config.yaml / .env 必需的键是否存在）
    ├─ 端口可用性检查（9433 / 5173 / 5000）
    ├─ 磁盘空间检查（>= 500MB 可用）
    └─ 汇总检查结果 → FAIL 时阻断部署
    ↓

Step 5: 部署执行
    ├─ 停止旧服务 → 拉取最新代码 → 安装依赖 → 启动新服务
    ├─ 健康检查：GET /health 返回 200
    ├─ 如果健康检查失败 → 自动回滚到上一个稳定版本
    └─ 记录部署时间戳 + git commit hash 到 deploy-log
    ↓

Step 6: 部署后验证
    ├─ API 烟雾测试：调用关键端点确认正常
    ├─ 前端烟雾测试：访问主页确认加载
    ├─ 比较部署前后 metrics（响应时间 / 错误率）
    └─ [HUMAN-REVIEW] 烟雾测试失败 > 2 项时标记 [DEPLOY_FAIL]，触发人工回滚决策

    [HUMAN-REVIEW 点说明]:
    - 部署后烟雾测试失败超过 2 项 → 输出详细报告供人工决策是否回滚
    - 1-2 项失败 → 记录到 tech-debt，继续运行
```

## 输入输出规范

```typescript
// 输入
interface DeploySopInput {
  environment: 'dev' | 'staging' | 'production';
  targetBranch: string;                // 部署分支
  versionTag: string;                  // 版本标签
  skipSteps?: ('prep' | 'build' | 'deps')[];  // 可跳过的步骤
  autoRollback: boolean;               // 是否自动回滚（默认 true）
}

// 输出
interface DeploySopOutput {
  preChecksPassed: boolean;
  buildPassed: boolean;
  dependencyCheckPassed: boolean;
  deployCheckResults: DeployCheckResult;  // from deploy-check
  deployTimestamp: string;
  commitHash: string;
  healthCheckPassed: boolean;
  smokeTestResults: {
    apis: { name: string; passed: boolean }[];
    frontend: { passed: boolean; error?: string };
  };
  deployed: boolean;
  rolledBack: boolean;                // 是否触发了回滚
  metricsBefore: Metrics;
  metricsAfter: Metrics;
}
```

## 与 team-sop 调度序列的衔接点

| 调度阶段 | 衔接方式 |
|---------|---------|
| devops-engineer 的 Layer-2 Skill 链 | `deploy-sop` 作为主 Skill，内嵌调用 `deploy-check` |
| 版本发布触发 | Git tag push 或 GitHub Release 创建时自动触发 |
| Sprint 结束 | QA 验证通过后，自动进入部署流程 |
| 部署日志 | 每次部署结果记录到 `backend/deploy-log.json` |

## 验收标准

- [ ] 部署前强制运行测试 + 构建
- [ ] 生产环境部署需人工审批
- [ ] 健康检查失败自动回滚
- [ ] 烟雾测试覆盖关键 API 和首页
- [ ] 部署日志可追溯（时间戳 + commit hash）
- [ ] 环境变量缺失时 100% 阻断
