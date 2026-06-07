import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))


def pytest_configure(config):
    """注册自定义标记"""
    config.addinivalue_line("markers", "integration: 需要外部服务（如决策网关 :8765）的集成测试")

SAMPLE_CONFIG = """
providers:
  deepseek:
    enabled: true
    api_key_env: DEEPSEEK_API_KEY
    base_url: "https://api.deepseek.com"
    models:
      - id: deepseek-chat
        tier: budget
        cost_per_mtok_input: 0.30
        cost_per_mtok_output: 0.50

  ollama:
    enabled: true
    base_url: "http://localhost:11434"
    models:
      - id: qwen2.5
        tier: local
        cost_per_mtok_input: 0
        cost_per_mtok_output: 0
      - id: qwen2.5-coder
        tier: local
        cost_per_mtok_input: 0
        cost_per_mtok_output: 0

storage:
  db_path: ":memory:"

log:
  level: INFO
  file: ""
"""

SAMPLE_RULES = """
tasks:
  - name: 深度推理
    id: deep-thinking
    description: 架构设计、代码审查、复杂 Debug
    routing:
      primary:
        provider: deepseek
        model: deepseek-chat
      fallback:
        provider: ollama
        model: qwen2.5
      timeout_seconds: 120

  - name: 代码生成
    id: code-generation
    description: 写函数、生成测试、CRUD
    routing:
      primary:
        provider: deepseek
        model: deepseek-chat
      fallback:
        provider: ollama
        model: qwen2.5-coder
      timeout_seconds: 60

  - name: 快速响应
    id: quick-response
    description: 代码补全、文案、简单问答
    routing:
      primary:
        provider: ollama
        model: qwen2.5
      fallback:
        provider: deepseek
        model: deepseek-chat
      timeout_seconds: 30

  - name: 本地执行
    id: local-only
    description: 敏感数据处理、离线任务
    routing:
      primary:
        provider: ollama
        model: qwen2.5
      fallback:
        provider: ollama
        model: qwen2.5-coder
      timeout_seconds: 120

  - name: 兜底路由
    id: fallback
    description: 无匹配规则时走此默认路由
    routing:
      primary:
        provider: deepseek
        model: deepseek-chat
      timeout_seconds: 60
"""


@pytest.fixture
def config_file():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False, encoding="utf-8") as f:
        f.write(SAMPLE_CONFIG)
        path = f.name
    yield path
    os.unlink(path)


@pytest.fixture
def rules_file():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False, encoding="utf-8") as f:
        f.write(SAMPLE_RULES)
        path = f.name
    yield path
    os.unlink(path)


@pytest.fixture
def temp_db_path():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        path = f.name
    yield path
    try:
        if os.path.exists(path):
            os.unlink(path)
    except PermissionError:
        pass


@pytest.fixture
def scribe_db(monkeypatch, tmp_path):
    db_path = tmp_path / "scribe.db"
    monkeypatch.setattr("backend.scribe.collector.DB_PATH", db_path)
    monkeypatch.setattr("backend.scribe.collector.DB_DIR", tmp_path)
    return db_path
