"""Spec Kit 集成模块

封装对 GitHub Spec Kit (spec-kit-mcp + specify CLI) 的调用。
支持两种调用方式：
    1. MCP 模式: 通过 spec-kit-mcp 二进制包装为 MCP 工具
    2. CLI 模式: 直接调用 specify 命令

安装要求（已在 Phase 3 完成）：
    - cargo install spec-kit-mcp
    - uv tool install specify-cli
"""

import asyncio
import json
import logging
import os
import subprocess
from pathlib import Path
from typing import Optional

logger = logging.getLogger("llm-router.enhancer.spec_kit")

# 可执行文件路径
SPEC_KIT_MCP_CMD = "spec-kit-mcp"
SPECIFY_CMD = "specify"

# 工作目录：sandbox/spec-kit/
SANDBOX_DIR = Path(__file__).resolve().parents[2] / "sandbox" / "spec-kit"


async def call_spec_kit(action: str, params: dict) -> dict:
    """通过 spec-kit-mcp 二进制调用 Spec Kit 能力

    Args:
        action: 操作类型 (init/specify/plan/tasks/implement/analyze)
        params: 操作参数

    Returns:
        统一格式: {"success": bool, "data": ..., "error": ...}
    """
    try:
        # 构造 MCP 请求
        request = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": f"speckit_{action}",
                "arguments": params,
            },
        }

        # 在子进程中调用 spec-kit-mcp
        proc = await asyncio.create_subprocess_exec(
            SPEC_KIT_MCP_CMD,
            "--action", action,
            "--params", json.dumps(params),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=str(SANDBOX_DIR) if SANDBOX_DIR.exists() else None,
        )

        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)
        except asyncio.TimeoutError:
            proc.kill()
            return {"success": False, "data": None, "error": "spec-kit-mcp 调用超时（60s）"}

        if proc.returncode != 0:
            error_msg = stderr.decode().strip() or f"进程退出码: {proc.returncode}"
            return {"success": False, "data": None, "error": error_msg}

        output = stdout.decode().strip()
        if not output:
            return {"success": True, "data": {"message": f"spec-kit-mcp {action} 执行成功"}}

        try:
            result = json.loads(output)
            return {"success": True, "data": result}
        except json.JSONDecodeError:
            return {"success": True, "data": {"raw_output": output}}

    except FileNotFoundError:
        return {
            "success": False,
            "data": None,
            "error": f"spec-kit-mcp 未安装，请运行: cargo install spec-kit-mcp",
        }
    except Exception as e:
        logger.exception("call_spec_kit 失败: %s", e)
        return {"success": False, "data": None, "error": str(e)}


async def run_specify_command(
    subcommand: str,
    args: Optional[list[str]] = None,
    cwd: Optional[str] = None,
) -> dict:
    """执行 specify CLI 命令

    Args:
        subcommand: specify 子命令 (init/specify/plan/tasks/implement/analyze)
        args: 额外参数列表
        cwd: 工作目录（默认为 sandbox/spec-kit/）

    Returns:
        统一格式: {"success": bool, "data": ..., "error": ...}
    """
    try:
        cmd = [SPECIFY_CMD, subcommand]
        if args:
            cmd.extend(args)

        work_dir = cwd or (str(SANDBOX_DIR) if SANDBOX_DIR.exists() else None)

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=work_dir,
        )

        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=120)
        except asyncio.TimeoutError:
            proc.kill()
            return {"success": False, "data": None, "error": f"specify {subcommand} 调用超时（120s）"}

        output = stdout.decode().strip()
        error_output = stderr.decode().strip()

        if proc.returncode != 0:
            return {
                "success": False,
                "data": {"stdout": output} if output else None,
                "error": error_output or f"进程退出码: {proc.returncode}",
            }

        return {
            "success": True,
            "data": {
                "stdout": output,
                "subcommand": subcommand,
                "work_dir": work_dir,
            },
        }

    except FileNotFoundError:
        return {
            "success": False,
            "data": None,
            "error": "specify CLI 未安装，请运行: uv tool install specify-cli",
        }
    except Exception as e:
        logger.exception("run_specify_command 失败: %s", e)
        return {"success": False, "data": None, "error": str(e)}


def ensure_sandbox():
    """确保 sandbox/spec-kit/ 目录存在"""
    SANDBOX_DIR.mkdir(parents=True, exist_ok=True)
    logger.info("Spec Kit 沙箱目录已就绪: %s", SANDBOX_DIR)
