"""LocalWorker — 本地模型后台工作器

封装 qwen2.5:7b 用于异步后台任务：
- classify: 快速分类
- summarize: 短文本摘要
- extract_tags: 关键词标签提取
- quality_check: 响应质量快速检查

设计原则：
- 永不阻塞主流程（超时降级）
- 失败返回安全默认值
- 独立于 Provider 体系，直接调 Ollama API
"""

import json
import logging
import re
from typing import Optional

import httpx

logger = logging.getLogger("llm-router.local-worker")

OLLAMA_BASE = "http://localhost:11434"
DEFAULT_MODEL = "local-qwen:latest"
DEFAULT_TIMEOUT = 10  # 后台任务不紧急，但也不能拖太久
MAX_OUTPUT_TOKENS = 128  # 后台任务只需短输出


class LocalWorker:
    """本地模型后台工作器 — 异步、不阻塞、失败降级"""

    def __init__(
        self,
        base_url: str = OLLAMA_BASE,
        model: str = DEFAULT_MODEL,
        timeout: int = DEFAULT_TIMEOUT,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    async def _chat(self, system: str, user: str, max_tokens: int = MAX_OUTPUT_TOKENS) -> str:
        """向 Ollama 发送 chat 请求，失败返回空字符串"""
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(
                    f"{self.base_url}/api/chat",
                    json={
                        "model": self.model,
                        "messages": [
                            {"role": "system", "content": system},
                            {"role": "user", "content": user},
                        ],
                        "options": {"num_predict": max_tokens, "temperature": 0.1},
                        "stream": False,
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                msg = data.get("message", {})
                return (msg.get("content", "") or "").strip()
        except Exception:
            logger.debug("LocalWorker 调用失败（降级为默认值）", exc_info=True)
            return ""

    # ===== 公开方法 =====

    async def classify(self, text: str, labels: list[str]) -> str:
        """将文本分类到给定标签之一，失败返回 labels[0]"""
        if not labels:
            return ""
        if not text.strip():
            return labels[0]

        system = "你是一个文本分类器。只输出一个标签名，不要解释。"
        user = f"标签列表: {', '.join(labels)}\n\n文本: {text[:500]}\n\n最匹配的标签:"
        result = await self._chat(system, user)
        # 从结果中提取匹配的标签
        for label in labels:
            if label in result:
                return label
        return labels[0]

    async def summarize(self, text: str, max_chars: int = 200) -> str:
        """短文本摘要，失败返回原文截断"""
        if not text.strip():
            return ""

        system = f"用不超过{max_chars}个字总结以下内容。只输出摘要，不要解释。"
        user = text[:2000]
        result = await self._chat(system, user, max_tokens=256)
        return result if result else text[:max_chars]

    async def extract_tags(self, text: str, max_tags: int = 5) -> list[str]:
        """提取关键词标签，失败返回空列表"""
        if not text.strip():
            return []

        system = f"从文本中提取最多{max_tags}个标签，用逗号分隔。只输出标签，不要解释。"
        user = text[:1000]
        result = await self._chat(system, user, max_tokens=64)
        if not result:
            return []
        # 解析逗号分隔的标签
        tags = [t.strip().rstrip("。，,.") for t in re.split(r"[，,、]", result)]
        return [t for t in tags if t][:max_tags]

    async def quality_check(self, user_input: str, response_content: str) -> dict:
        """快速质量检查，失败返回默认通过"""
        if not response_content.strip():
            return {"passed": False, "issues": ["empty_response"], "score": 0}

        system = (
            "你是一个响应质量检查器。检查以下 AI 响应是否有明显问题。"
            "输出 JSON: {\"passed\": true/false, \"issues\": [\"问题描述\"], \"score\": 0-100}"
        )
        user = (
            f"用户输入: {user_input[:300]}\n\n"
            f"AI 响应: {response_content[:800]}\n\n"
            "请用 JSON 格式评估质量:"
        )
        result = await self._chat(system, user, max_tokens=256)
        if not result:
            return {"passed": True, "issues": [], "score": 100}

        # 尝试解析 JSON
        try:
            # 提取 JSON 部分（可能被包裹在 ``` 中）
            json_match = re.search(r"\{[^{}]*\}", result, re.DOTALL)
            if json_match:
                parsed = json.loads(json_match.group())
                return {
                    "passed": parsed.get("passed", True),
                    "issues": parsed.get("issues", []),
                    "score": parsed.get("score", 100),
                }
        except (json.JSONDecodeError, KeyError):
            pass
        return {"passed": True, "issues": [], "score": 100}
