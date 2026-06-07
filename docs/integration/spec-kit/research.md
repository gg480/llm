# Spec Kit 集成调研报告

> 2026-06-07 | 调研: technical-researcher | 架构: architect

## 项目概览

| 维度 | 数据 |
|------|------|
| 全称 | **GitHub Spec Kit**（spec-driven development toolkit） |
| 仓库 | [github/github/spec-kit](https://github.com/github/spec-kit) |
| Stars | ~99,500 ⭐ |
| 许可证 | MIT |
| 技术栈 | Python 3.11+（typer + rich + pyyaml） |
| 本质 | 规范驱动开发脚手架 + CLI，非独立服务 |

## 集成路径

### 路径 1: MCP Server（已完成）
- 通过 `cargo install spec-kit-mcp` 安装 v0.1.0
- 注册为 MCP 工具 `speckit_call`
- Agent 系统可直接调用 `speckit_call(action, params_json)`

### 路径 2: CLI 安装（已完成）
- 通过 `uv tool install specify-cli` 安装 v0.9.6.dev0
- 沙箱目录: `sandbox/spec-kit/`
- 可在 sandbox 中用 `specify init` 创建 SDD 项目

### 路径 3: 方法论借鉴（待实施）
- Constitution 机制 → 约束 Agent 行为边界
- Analyze 跨制品检查 → Sprint 复盘增强
- 社区扩展体系 → 未来扩展市场

## 后端集成模块

- 文件: `backend/enhancer/spec_kit.py`
- 提供 `call_spec_kit()` 和 `run_specify_command()` 两个异步函数
- 自动超时处理（60s MCP / 120s CLI）
- 统一返回格式 `{"success": bool, "data": ..., "error": ...}`

## 验证结果

- `spec-kit-mcp --version` → `spec-kit-mcp 0.1.0` ✅
- `specify --version` → `specify-cli 0.9.6.dev0` ✅
- 194/195 测试通过 ✅
