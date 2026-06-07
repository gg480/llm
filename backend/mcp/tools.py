"""MCP 7 个核心工具的实现 + 1 个外部集成工具

每个工具函数都是 async，接收关键字参数，返回统一格式：
    {"success": bool, "data": ..., "error": ...}

工具内部有 try/except 兜底，确保不会抛出未捕获异常。
"""

import logging
from typing import Any, Optional

logger = logging.getLogger("llm-router.mcp.tools")

# 全局引用，在 MCPServer 初始化时注入
_skill_router = None
_cache_manager = None
_call_store = None
_sop_engine = None


def inject_dependencies(
    skill_router=None,
    cache_manager=None,
    call_store=None,
    sop_engine=None,
):
    """注入外部依赖到工具函数

    由 MCPServer 初始化时调用，将全局单例注入到工具层。
    """
    global _skill_router, _cache_manager, _call_store, _sop_engine
    _skill_router = skill_router
    _cache_manager = cache_manager
    _call_store = call_store
    _sop_engine = sop_engine


# ── 工具 1: scribe_search ──


async def scribe_search(
    q: str,
    tags: Optional[list[str]] = None,
    limit: int = 5,
) -> dict:
    """搜索历史案例（FTS5 全文检索）"""
    try:
        if not _skill_router or not _skill_router.retriever:
            return {"success": False, "data": None, "error": "书记员检索器未初始化"}
        results = _skill_router.retriever.search(q, tags, limit)
        data = []
        for r in results:
            item = {
                "id": r.id,
                "intent": r.intent,
                "user_input": r.user_input,
                "response_content": r.response_content,
                "provider": r.provider,
                "model": r.model,
                "input_tokens": r.input_tokens,
                "output_tokens": r.output_tokens,
                "cost": r.cost,
                "latency_ms": r.latency_ms,
                "quality_score": r.quality_score,
                "tags": r.tags,
                "source": r.source,
                "created_at": r.created_at,
            }
            data.append(item)
        return {"success": True, "data": data}
    except Exception as e:
        logger.exception("scribe_search 失败: %s", e)
        return {"success": False, "data": None, "error": str(e)}


# ── 工具 2: sop_status ──


async def sop_status(sop_id: Optional[str] = None) -> dict:
    """查询 SOP 流程状态和进度"""
    try:
        if not _sop_engine:
            return {"success": False, "data": None, "error": "SOP 引擎未初始化"}

        if sop_id:
            # 查询单个 SOP 实例
            state = _sop_engine.load_state(sop_id)
            if state is None:
                return {"success": False, "data": None, "error": f"SOP 实例 '{sop_id}' 不存在"}
            status = _sop_engine.get_status(state)
            data = [{
                "sop_id": status["sop_id"],
                "template_name": status["name"],
                "display_name": status["description"],
                "progress": status["progress_percentage"] / 100.0,
                "current_step": status.get("current_step", {}).get("id", "") if status.get("current_step") else "",
                "total_steps": status["total_steps"],
                "status": _compute_sop_overall_status(status),
                "steps": [
                    {
                        "id": sid,
                        "name": sid,
                        "status": s,
                        "assigned_agent": "",
                    }
                    for sid, s in status["step_statuses"].items()
                ],
                "created_at": "",
            }]
        else:
            # 列出所有运行实例
            instances = _sop_engine.list()
            data = []
            for inst in instances:
                state = _sop_engine.load_state(inst["sop_id"])
                if state:
                    status = _sop_engine.get_status(state)
                    data.append({
                        "sop_id": inst["sop_id"],
                        "template_name": inst["name"],
                        "display_name": "",
                        "progress": inst["progress"] / 100.0,
                        "current_step": str(inst["current_step"]),
                        "total_steps": inst["total_steps"],
                        "status": _compute_sop_overall_status(status),
                        "steps": [
                            {
                                "id": sid,
                                "name": sid,
                                "status": s,
                                "assigned_agent": "",
                            }
                            for sid, s in status["step_statuses"].items()
                        ],
                        "created_at": "",
                    })
        return {"success": True, "data": data}
    except Exception as e:
        logger.exception("sop_status 失败: %s", e)
        return {"success": False, "data": None, "error": str(e)}


def _compute_sop_overall_status(status: dict) -> str:
    """从状态字典计算 SOP 整体状态"""
    step_statuses = status.get("step_statuses", {})
    if any(s == "blocked" for s in step_statuses.values()):
        return "blocked"
    if all(s == "completed" for s in step_statuses.values()):
        return "completed"
    return "active"


# ── 工具 3: cost_stats ──


async def cost_stats(days: int = 7) -> dict:
    """查询 Token 消耗和成本统计"""
    try:
        if not _call_store:
            return {"success": False, "data": None, "error": "调用存储未初始化"}

        by_provider = _call_store.get_cost_by_provider()
        by_date = _call_store.get_cost_by_date(days)

        total_cost = sum(p["total"] for p in by_provider)
        total_calls = sum(p["calls"] for p in by_provider)
        avg_cost = round(total_cost / total_calls, 6) if total_calls > 0 else 0.0

        # 格式化 by_provider 为 {provider: cost} 格式
        provider_map: dict[str, float] = {}
        for p in by_provider:
            provider_map[p["provider"]] = p["total"]

        return {
            "success": True,
            "data": {
                "by_provider": provider_map,
                "by_date": [
                    {"date": d["date"], "total_cost": d["total"], "total_calls": 0}
                    for d in by_date
                ],
                "total_cost": total_cost,
                "total_calls": total_calls,
                "avg_cost_per_call": avg_cost,
            },
        }
    except Exception as e:
        logger.exception("cost_stats 失败: %s", e)
        return {"success": False, "data": None, "error": str(e)}


# ── 工具 4: cache_stats ──


async def cache_stats() -> dict:
    """查询缓存命中率和条目统计"""
    try:
        if not _cache_manager:
            return {"success": False, "data": None, "error": "缓存管理器未初始化"}
        stats = _cache_manager.stats()
        return {
            "success": True,
            "data": {
                "entries": stats["entries"],
                "expired": stats["expired"],
                "access_count": stats["access_count"],
                "hits": stats["hits"],
                "misses": stats["misses"],
                "hit_rate": stats["hit_rate"],
                "memory_usage_bytes": 0,  # SQLite 存储，无法精确计算内存占用
            },
        }
    except Exception as e:
        logger.exception("cache_stats 失败: %s", e)
        return {"success": False, "data": None, "error": str(e)}


# ── 工具 5: capability_invoke ──


async def capability_invoke(
    name: str,
    input: dict[str, Any],
    params: Optional[dict[str, Any]] = None,
    timeout_ms: int = 30000,
) -> dict:
    """调用能力中心已注册的能力

    通过 CapabilityRouter 转发到后端服务（如 PaddleOCR 等）。
    """
    try:
        # 尝试从全局 server 获取 capability_router
        from ..api.server import capability_router

        if not capability_router:
            return {"success": False, "data": None, "error": "能力中心未初始化"}

        from ..capability.models import CapabilityInvokeRequest

        invoke_req = CapabilityInvokeRequest(
            input=input,
            params=params,
            timeout_ms=timeout_ms,
            caller="mcp:capability_invoke",
        )
        result = capability_router.invoke(name, invoke_req)

        if result.success and result.data:
            return {
                "success": True,
                "data": {
                    "result": result.data.result,
                    "meta": result.data.meta,
                },
            }
        else:
            error_msg = result.error.get("message", "未知错误") if result.error else "未知错误"
            return {"success": False, "data": None, "error": error_msg}

    except ImportError:
        # 能力中心模块未加载，返回友好提示
        return {"success": False, "data": None, "error": "能力中心模块未加载（capability 未启用）"}
    except Exception as e:
        logger.exception("capability_invoke 失败: %s", e)
        return {"success": False, "data": None, "error": str(e)}


# ── 工具 6: project_state ──


async def project_state(project_id: str) -> dict:
    """获取项目当前状态快照"""
    try:
        from ..project_manager import store as project_store
        from ..project_manager import aggregator

        # 先检查项目是否存在
        existing = project_store.get_project(project_id)
        if existing is None:
            return {"success": False, "data": None, "error": f"项目 '{project_id}' 不存在"}

        state = aggregator.compute_project_state(project_id)
        return {
            "success": True,
            "data": {
                "project_id": project_id,
                "version": state.get("version", 1),
                "total_files": state.get("total_files", 0),
                "total_instructions": state.get("total_instructions", 0),
                "total_file_changes": state.get("total_file_changes", 0),
                "module_distribution": state.get("module_distribution", {}),
                "feature_inventory": state.get("feature_inventory", []),
                "change_stats": state.get("change_stats", {"added": 0, "modified": 0, "deleted": 0}),
                "phase_status": state.get("phase_status", {"completed_phases": 0, "active_phase": None, "total_phases": 0}),
                "latest_instruction_at": state.get("latest_instruction_at", ""),
                "snapshot_at": state.get("snapshot_at", ""),
            },
        }
    except Exception as e:
        logger.exception("project_state 失败: %s", e)
        return {"success": False, "data": None, "error": str(e)}


# ── 工具 7: pattern_hints ──


async def pattern_hints(min_samples: int = 5) -> dict:
    """获取路由模式提示（历史模式挖掘）"""
    try:
        if not _skill_router or not _skill_router.miner:
            return {"success": False, "data": None, "error": "模式挖掘器未初始化"}
        patterns = _skill_router.miner.mine(min_samples=min_samples)
        data = [
            {
                "intent": p.intent,
                "recommended_model": p.recommended_model,
                "confidence": p.confidence,
                "sample_count": p.sample_count,
            }
            for p in patterns
        ]
        return {"success": True, "data": data}
    except Exception as e:
        logger.exception("pattern_hints 失败: %s", e)
        return {"success": False, "data": None, "error": str(e)}


# ── 工具 8: speckit_call ──


async def speckit_call(action: str, params_json: str = "{}") -> dict:
    """调用 Spec Kit MCP 工具（规范驱动开发）

    支持以下 action:
        init: 初始化 SDD 项目结构
        specify: 编写规范文档
        plan: 生成实施计划
        tasks: 拆解为可执行任务
        implement: 按规范生成代码
        analyze: 跨制品一致性检查
    """
    try:
        import json
        from ..enhancer.spec_kit import call_spec_kit

        params = json.loads(params_json) if isinstance(params_json, str) else params_json
        result = await call_spec_kit(action, params)
        return result
    except Exception as e:
        logger.exception("speckit_call 失败: %s", e)
        return {"success": False, "data": None, "error": str(e)}


# ── 工具 9: paddle_ocr ──


async def paddle_ocr(
    file: str,
    timeout_ms: int = 120000,
) -> dict:
    """PaddleOCR 文字识别

    调用本地 PaddleOCR 服务（端口 9435）识别图片中的文字。
    支持图片 URL 和 base64 编码两种输入方式。

    Args:
        file: 图片 URL（http/https）或 base64 编码的图片数据
        timeout_ms: 超时时间（毫秒），默认 120s

    Returns:
        识别结果，包含 rec_texts（文本列表）、rec_scores（置信度）、
        rec_boxes（文本框坐标）
    """
    import httpx
    try:
        ocr_url = "http://localhost:9435/ocr"
        async with httpx.AsyncClient(timeout=httpx.Timeout(timeout_ms / 1000.0)) as client:
            resp = await client.post(ocr_url, json={"file": file})
            resp.raise_for_status()
            data = resp.json()

        # 提取核心结果
        pr = data.get("result", {}).get("ocrResults", [{}])[0].get("prunedResult", {})
        texts = pr.get("rec_texts", [])
        scores = pr.get("rec_scores", [])
        boxes = pr.get("rec_boxes", [])

        # 组装成结构化结果
        items = []
        for i, text in enumerate(texts):
            items.append({
                "text": text,
                "score": scores[i] if i < len(scores) else 0,
                "box": boxes[i] if i < len(boxes) else [],
            })

        return {
            "success": True,
            "data": {
                "texts": texts,
                "scores": scores,
                "boxes": boxes,
                "items": items,
                "full_text": "\n".join(texts),
                "total": len(texts),
            },
        }
    except httpx.HTTPStatusError as e:
        return {"success": False, "data": None, "error": f"OCR 服务返回错误: HTTP {e.response.status_code}"}
    except httpx.ConnectError:
        return {"success": False, "data": None, "error": "PaddleOCR 服务未启动（localhost:9435），请先启动 ocr_server.py"}
    except httpx.TimeoutException:
        return {"success": False, "data": None, "error": "OCR 请求超时"}
    except Exception as e:
        logger.exception("paddle_ocr 失败: %s", e)
        return {"success": False, "data": None, "error": str(e)}
