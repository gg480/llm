"""项目自动发现 — 扫描 d:/02工作 目录，识别项目信息"""

import json
import os
import re
from pathlib import Path
from typing import Optional

from .models import MIPProjectCreate

# 扫描根目录
WORKSPACE_ROOT = Path("d:/02工作")

# 跳过目录
SKIP_DIRS = {
    "node_modules", ".git", "__pycache__", ".venv", "venv",
    ".trae", "paddleocr-env", ".mypy_cache", ".pytest_cache",
    "vendor", "deploy",
}


def _should_skip(name: str) -> bool:
    return name.startswith(".") or name in SKIP_DIRS or name.endswith("-env")


def scan_workspace() -> list[MIPProjectCreate]:
    """扫描工作目录，返回所有检测到的项目列表"""
    projects: list[MIPProjectCreate] = []
    try:
        for entry in sorted(WORKSPACE_ROOT.iterdir()):
            if not entry.is_dir() or _should_skip(entry.name):
                continue
            info = detect_project_info(entry)
            if info:
                projects.append(info)
    except FileNotFoundError:
        pass  # 目录不存在时静默处理
    return projects


def detect_project_info(path: Path) -> Optional[MIPProjectCreate]:
    """检测单个目录是否是项目，返回项目信息"""
    # 只检测有明确项目标志的目录
    has_package_json = (path / "package.json").exists()
    has_pyproject = (path / "pyproject.toml").exists()
    has_requirements = (path / "requirements.txt").exists()
    has_docker = (path / "docker-compose.yml").exists()
    has_trae_rules = (path / ".trae" / "rules").exists()
    has_git = (path / ".git").exists()

    # 至少需要一个标志才认为是项目
    if not any([has_package_json, has_pyproject, has_requirements,
                 has_docker, has_trae_rules, has_git]):
        return None

    # 提取项目描述
    description = _read_description(path)
    # 检测启动命令
    start_command, port = detect_start_command(path, has_package_json,
                                                has_pyproject)

    return MIPProjectCreate(
        name=path.name,
        project_path=str(path),
        description=description,
        start_command=start_command,
        port=port,
    )


def _read_description(path: Path) -> str:
    """从常见位置读取项目描述"""
    # 先看 package.json
    pkg = path / "package.json"
    if pkg.exists():
        try:
            data = json.loads(pkg.read_text(encoding="utf-8"))
            return data.get("description", "") or ""
        except (json.JSONDecodeError, OSError):
            pass

    # 再看 pyproject.toml
    pyproj = path / "pyproject.toml"
    if pyproj.exists():
        try:
            text = pyproj.read_text(encoding="utf-8")
            m = re.search(r'description\s*=\s*["\'](.+?)["\']', text)
            if m:
                return m.group(1)
        except OSError:
            pass

    return ""


def detect_start_command(path: Path, has_package_json: bool = False,
                          has_pyproject: bool = False) -> tuple[str, Optional[int]]:
    """检测启动命令和主端口"""
    # Node.js 项目
    if has_package_json:
        return _detect_node_command(path)

    # Python 项目
    if has_pyproject or (path / "requirements.txt").exists():
        return _detect_python_command(path)

    # Docker 项目
    if (path / "docker-compose.yml").exists():
        return _detect_docker_command(path)

    return "", None


def _detect_node_command(path: Path) -> tuple[str, Optional[int]]:
    """检测 Node.js 项目启动命令"""
    pkg = path / "package.json"
    port = None
    try:
        data = json.loads(pkg.read_text(encoding="utf-8"))
        scripts = data.get("scripts", {})

        # 取最合适的启动脚本
        for key in ("dev", "start", "serve", "preview"):
            if key in scripts:
                cmd = scripts[key]
                break
        else:
            cmd = "npm start" if "start" in data.get("scripts", {}) else "npm run dev"

        # 尝试提取端口
        port_match = re.search(r"--port\s+(\d+)", cmd)
        if port_match:
            port = int(port_match.group(1))
        elif path.name == "frontend":
            port = 5173  # Vite 默认
    except (json.JSONDecodeError, OSError):
        cmd = "npm start"
        port = None

    return f"cd {path.name} && {cmd}", port


def _detect_python_command(path: Path) -> tuple[str, Optional[int]]:
    """检测 Python 项目启动命令"""
    # 查找常见的入口文件
    for entry_point in ("server.py", "main.py", "app.py", "run.py", "cli.py"):
        if (path / "backend" / entry_point).exists():
            return f"cd {path.name} && python -m backend.api.server", 9433
        if (path / "api" / entry_point).exists():
            return f"cd {path.name} && python -m api.server", 8000
        if (path / entry_point).exists():
            return f"cd {path.name} && python {entry_point}", None

    # FastAPI 模式检测
    if (path / "backend" / "api").is_dir() or (path / "backend" / "main.py").exists():
        return f"cd {path.name} && python -m backend.api.server", 9433

    return f"cd {path.name} && python main.py", None


def _detect_docker_command(path: Path) -> tuple[str, Optional[int]]:
    """检测 Docker 项目启动命令"""
    return f"cd {path.name} && docker compose up", None
