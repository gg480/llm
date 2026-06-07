"""IntentEnhancer — LLM↔Skill 闭环智能增强器

核心职责：
1. 接收用户原始输入 → 调用 Skill 知识检索 → 增强 Prompt
2. 调用 Skill 决策网关 → 获取推荐 Agent/Skill → 注入上下文
3. 输出增强后的消息结构和路由标签
4.  Skill 不可用时降级为纯规则路由

设计原则：
- 不可阻塞主流程（超时降级）
- 可观测（日志 + Scribe 记录）
- 无状态（所有状态在 Skill 层）

交互协议:
  LLM→Skill 查询知识:  POST skill:18787/api/v2/knowledge/search
  LLM→Skill 请求决策:  POST skill:8765/api/decide
"""

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from typing import Optional
from urllib.parse import quote

import httpx

logger = logging.getLogger("llm-router.enhancer")

_SKILL_TIMEOUT = 3.0
_DECISION_TIMEOUT = 2.0


@dataclass
class EnhancementResult:
    """增强结果"""
    enhanced_message: str = ""
    original_message: str = ""
    intent_label: str = ""
    confidence: float = 0.0
    knowledge_context: str = ""
    decision_context: str = ""
    is_enhanced: bool = False
    routing_hint: str = ""
    source_used: list[str] = field(default_factory=list)
    latency_ms: int = 0


class IntentEnhancer:
    """意图增强器 — 在路由之前预处理用户请求"""

    def __init__(
        self,
        skill_base_url: str = "http://localhost:18787",
        decision_gateway_url: str = "http://localhost:8765",
        enabled: bool = True,
    ):
        self.skill_base_url = skill_base_url.rstrip("/")
        self.decision_gateway_url = decision_gateway_url.rstrip("/")
        self.enabled = enabled
        self._http_client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._http_client is None:
            timeout = httpx.Timeout(_SKILL_TIMEOUT + 1.0)
            self._http_client = httpx.AsyncClient(timeout=timeout)
        return self._http_client

    async def enhance(
        self,
        message: str,
        task_id: str = "",
        project: str = "",
    ) -> EnhancementResult:
        """增强用户输入，返回增强后的消息和路由提示

        步骤：
        1. 并行调用 Skill 知识检索 + 决策网关
        2. 合并结果到增强上下文
        3. 返回增强后的消息结构
        """
        if not self.enabled:
            return EnhancementResult(
                original_message=message,
                is_enhanced=False,
            )

        start = time.time()
        result = EnhancementResult(original_message=message)
        sources = []

        knowledge_task = self._fetch_knowledge(message, project)
        decision_task = self._fetch_decision(message, task_id, project)

        knowledge_result, decision_result = await asyncio.gather(
            knowledge_task, decision_task, return_exceptions=True,
        )

        if isinstance(knowledge_result, dict) and not isinstance(knowledge_result, Exception):
            formatted = self._format_knowledge_context(knowledge_result)
            if formatted:
                sources.append("knowledge")
                result.knowledge_context = formatted

                if knowledge_result.get("intent"):
                    result.intent_label = knowledge_result["intent"]
                    result.confidence = knowledge_result.get("confidence", 0.0)

        if isinstance(decision_result, dict) and not isinstance(decision_result, Exception):
            if decision_result.get("routing_hint") or decision_result.get("recommended_agents"):
                sources.append("decision")
                result.decision_context = json.dumps(
                    decision_result, ensure_ascii=False, indent=2
                )
                if decision_result.get("routing_hint"):
                    result.routing_hint = decision_result["routing_hint"]

        if sources:
            result.enhanced_message = self._build_enhanced_message(
                message, result.knowledge_context, result.decision_context,
            )
            result.is_enhanced = True
            result.source_used = sources

        result.latency_ms = int((time.time() - start) * 1000)
        if sources:
            logger.info(
                "IntentEnhancer: 已增强 (sources=%s, intent=%s, %.0fms)",
                sources, result.intent_label, result.latency_ms,
            )
        else:
            logger.debug(
                "IntentEnhancer: 无增强源可用 (%.0fms)", result.latency_ms,
            )

        return result

    async def _fetch_knowledge(self, message: str, project: str = "") -> dict:
        """调用 Skill 知识检索 API

        Skill API 响应结构: { success: true, data: { hits: [...], pagination: {...} }, code, timestamp }
        """
        client = await self._get_client()
        url = f"{self.skill_base_url}/api/v2/knowledge/search"
        params = {"q": message[:200]}
        if project:
            params["project"] = project

        try:
            resp = await client.get(url, params=params)
            if resp.status_code == 200:
                body = resp.json()
                inner = body.get("data", {}) if isinstance(body, dict) else {}
                hits = inner.get("hits", []) if isinstance(inner, dict) else []
                if hits:
                    return {"hits": hits, "intent": self._infer_intent(hits), "confidence": 0.0}
                return {}
            else:
                logger.warning("知识检索返回 %s: %s", resp.status_code, resp.text[:200])
                return {}
        except httpx.TimeoutException:
            logger.warning("知识检索超时 (%ss)", _SKILL_TIMEOUT)
            return {}
        except Exception as e:
            logger.warning("知识检索失败: %s", e)
            return {}

    async def _fetch_decision(self, message: str, task_id: str, project: str) -> dict:
        """调用 Skill 决策网关 API (Phase 2 后启用)"""
        client = await self._get_client()
        url = f"{self.decision_gateway_url}/api/decide"
        payload = {
            "project": project or "llm",
            "task": message[:500],
            "task_type": task_id or "general",
            "context": {"original_message": message[:1000]},
        }

        try:
            resp = await client.post(url, json=payload)
            if resp.status_code == 200:
                return resp.json()
            return {}
        except (httpx.TimeoutException, httpx.ConnectError):
            return {}
        except Exception as e:
            logger.warning("决策网关调用失败: %s", e)
            return {}

    def _build_enhanced_message(
        self,
        original: str,
        knowledge_context: str,
        decision_context: str,
    ) -> str:
        """构建增强后的消息，将知识上下文注入到 system prompt 中"""
        parts = [original]
        if knowledge_context:
            parts.append(f"\n\n[参考案例]\n{knowledge_context}")
        if decision_context:
            parts.append(f"\n\n[决策参考]\n{decision_context}")
        return "\n".join(parts)

    def _format_knowledge_context(self, knowledge_result: dict) -> str:
        """将知识检索结果格式化为可读的上下文"""
        hits = knowledge_result.get("hits", [])
        if not hits:
            return ""

        lines = []
        for i, hit in enumerate(hits[:3], 1):
            topic = hit.get("topic", hit.get("intent", ""))
            summary = hit.get("summary", hit.get("response_content", ""))
            if summary:
                summary = summary[:300]
            lines.append(f"{i}. [{topic}] {summary}")

        return "\n".join(lines)

    def _infer_intent(self, hits: list) -> str:
        """从知识检索命中中推断意图标签"""
        if not hits:
            return ""
        tag_counts: dict[str, int] = {}
        for hit in hits:
            tags = hit.get("tags", []) if isinstance(hit, dict) else []
            if isinstance(tags, list):
                for tag in tags:
                    tag_counts[tag] = tag_counts.get(tag, 0) + 1
        if not tag_counts:
            return ""
        return max(tag_counts, key=tag_counts.get)

    def routing_hint_to_task_id(self, hint: str) -> str:
        """将路由提示转换为 task_id"""
        mapping = {
            "deep-thinking": "deep-thinking",
            "code-generation": "code-generation",
            "quick-response": "quick-response",
            "local-only": "local-only",
        }
        return mapping.get(hint, "")

    async def close(self):
        if self._http_client:
            await self._http_client.aclose()
            self._http_client = None
