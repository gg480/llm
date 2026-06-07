"""设置管理路由 — API Key 存储 + 模型选择"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

logger = logging.getLogger("llm-router.settings")

SETTINGS_DIR = Path(os.path.expanduser("~/.llm-router"))
SETTINGS_FILE = SETTINGS_DIR / "settings.json"

router = APIRouter(prefix="/api/v1/settings", tags=["settings"])


class SettingsData(BaseModel):
    deepseek_api_key: str = ""
    selected_model: str = "local-qwen:latest"
    use_local: bool = True
    lite_available_models: list[dict] = Field(default_factory=list)


class UpdateApiKeyRequest(BaseModel):
    key: str = Field(..., description="DeepSeek API Key")


class SelectModelRequest(BaseModel):
    model_id: str = Field(..., description="模型 ID")
    use_local: bool = True


def _load_settings() -> dict:
    SETTINGS_DIR.mkdir(parents=True, exist_ok=True)
    if SETTINGS_FILE.exists():
        try:
            return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        except Exception as e:
            logger.warning("读取设置文件失败: %s", e)
    return {"deepseek_api_key": "", "selected_model": "local-qwen:latest", "use_local": True}


def _save_settings(data: dict):
    SETTINGS_DIR.mkdir(parents=True, exist_ok=True)
    SETTINGS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


@router.get("")
async def get_settings():
    """获取当前设置"""
    settings = _load_settings()
    return {
        "success": True,
        "data": settings,
    }


@router.post("/api-key")
async def update_api_key(req: UpdateApiKeyRequest):
    """保存 API Key 并设置到环境变量"""
    settings = _load_settings()
    settings["deepseek_api_key"] = req.key
    _save_settings(settings)

    os.environ["DEEPSEEK_API_KEY"] = req.key
    logger.info("API Key 已更新")
    return {"success": True, "message": "API Key 已保存"}


@router.post("/model")
async def select_model(req: SelectModelRequest):
    """选择默认模型"""
    settings = _load_settings()
    settings["selected_model"] = req.model_id
    settings["use_local"] = req.use_local
    _save_settings(settings)
    logger.info("默认模型已切换: %s (local=%s)", req.model_id, req.use_local)
    return {"success": True, "message": f"模型已切换至 {req.model_id}"}


@router.get("/available-models")
async def available_models():
    """从 LiteLLM 获取可用模型列表"""
    import httpx

    models = []

    # 本地 Ollama 模型（硬编码）
    models.append({"id": "local-coder", "name": "Local Coder (本地)", "provider": "ollama", "local": True})
    models.append({"id": "local-qwen", "name": "Local Qwen (本地)", "provider": "ollama", "local": True})
    models.append({"id": "tinyllama", "name": "TinyLlama (本地)", "provider": "ollama", "local": True})

    # 从 LiteLLM 获取可用模型
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get("http://localhost:4000/v1/models")
            if resp.status_code == 200:
                data = resp.json()
                for m in data.get("data", []):
                    mid = m.get("id", "")
                    if mid not in [x["id"] for x in models]:
                        models.append({
                            "id": mid,
                            "name": mid,
                            "provider": "litellm",
                            "local": False,
                        })
    except Exception as e:
        logger.warning("LiteLLM 不可用: %s", e)

    # 云端 DeepSeek 模型
    models.append({"id": "deepseek-v4-flash", "name": "DeepSeek V4 Flash (云端)", "provider": "deepseek", "local": False})
    models.append({"id": "deepseek-v4-pro", "name": "DeepSeek V4 Pro (云端)", "provider": "deepseek", "local": False})

    return {"success": True, "data": models}


@router.get("/status")
async def settings_status():
    """检查各服务连接状态"""
    import httpx

    status = {"ollama": False, "litellm": False, "backend": True}
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            r = await client.get("http://localhost:11434/api/tags")
            status["ollama"] = r.status_code == 200
    except Exception:
        status["ollama"] = False

    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            r = await client.get("http://localhost:4000/v1/models")
            status["litellm"] = r.status_code == 200
    except Exception:
        status["litellm"] = False

    settings = _load_settings()
    has_key = bool(settings.get("deepseek_api_key"))

    return {
        "success": True,
        "data": {
            "services": status,
            "has_api_key": has_key,
            "selected_model": settings.get("selected_model", "local-qwen:latest"),
        },
    }
