from contextlib import asynccontextmanager
import asyncio
import json
import logging
import os
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ..tracker.request_log import log_request_failure, log_all_request
from ..tracker.store import CallStore
from ..tracker.alert import AlertChecker
from ..evaluator.reporter import report_quality_summary
from ..evaluator.optimizer import analyze_and_suggest
from ..project_manager import store as project_store
from ..project_manager.models import Project, ProjectCreate, BaselineCreate, ProjectEventCreate
from backend.routes.feedback import router as feedback_router
from backend.routes.settings import router as settings_router
from backend.mip.router import router as mip_router
from backend.mip import MIPManager, mip_manager as _mip_global


skill_router: "SkillRouter" = None
providers: dict[str, "BaseProvider"] = {}
cache_manager: "CacheManager" = None
intent_enhancer: "IntentEnhancer" = None
sop_engine: "SOPEngine" = None
auto_trigger: "AutoTrigger" = None
local_worker: "LocalWorker" = None
mcp_server: "MCPServer" = None
call_store = CallStore()

# 能力中心全局实例
capability_registry: "CapabilityRegistry" = None
capability_router: "CapabilityRouter" = None
health_scheduler: "HealthScheduler" = None

# 开发模式标志（从 config.yaml 读取）
_debug_mode: bool = False

# 告警检查器（在 lifespan 中初始化）
alert_checker: AlertChecker = None
_alert_thresholds: dict = {
    "daily_cost": 1.0,
    "cache_hit_rate": 0.2,
    "provider_errors": 5,
}

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BACKEND_DIR.parent
FRONTEND_DIST = PROJECT_DIR / "frontend" / "dist"

TASK_MODEL_MAP: dict[str, str] = {
    "deep-thinking": "deepseek-v4-pro",
    "code-generation": "deepseek-v4-flash",
    "quick-response": "deepseek-v4-flash",
    "local-only": "local-qwen:latest",
    "fallback": "deepseek-v4-flash",
}

TASK_NAME_MAP: dict[str, str] = {
    "deep-thinking": "深度推理",
    "code-generation": "代码生成",
    "quick-response": "快速响应",
    "local-only": "本地执行",
    "fallback": "兜底路由",
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    global skill_router, providers, cache_manager, intent_enhancer, sop_engine, auto_trigger, _debug_mode, alert_checker, _alert_thresholds, local_worker, mcp_server
    from backend.scribe.router import SkillRouter
    from backend.providers import create_providers
    from backend.cache import CacheManager
    from backend.enhancer import IntentEnhancer
    from backend.sop.engine import SOPEngine
    from backend.sop.auto_trigger import AutoTrigger
    from backend.workers.local_worker import LocalWorker
    from backend.mcp import MCPServer
    import yaml
    cache_manager = CacheManager()
    skill_router = SkillRouter()
    providers = create_providers()
    # 注入本地模型后台工作器到书记员
    local_worker = LocalWorker()
    skill_router.collector.set_worker(local_worker)
    logger.info("LocalWorker 已注入到 scribe collector")
    intent_enhancer = IntentEnhancer(
        skill_base_url="http://localhost:18787",
        enabled=True,
    )
    sop_engine = SOPEngine()
    # 初始化 MCP Server（依赖 skill_router、cache_manager、call_store、sop_engine）
    mcp_server = MCPServer(
        skill_router=skill_router,
        cache_manager=cache_manager,
        call_store=call_store,
        sop_engine=sop_engine,
    )
    logger.info("MCP Server 已初始化（8 个核心工具 + OCR + 增强工具已注册）")
    # 从 config.yaml 读取 auto_trigger 配置和 debug 模式
    config_path = BACKEND_DIR / "config.yaml"
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
        sop_cfg = config.get("sop", {})
        at_cfg = sop_cfg.get("auto_trigger", {})
        auto_trigger = AutoTrigger(
            enabled=at_cfg.get("enabled", False),
            rules=at_cfg.get("rules", None),
        )
        _debug_mode = config.get("debug", False) or os.environ.get("LLM_ROUTER_DEBUG", "").lower() in ("1", "true", "yes")
        # 初始化告警检查器
        alert_cfg = config.get("alert", {})
        if alert_cfg.get("enabled", True):
            thresholds = alert_cfg.get("thresholds", {})
            _alert_thresholds["daily_cost"] = thresholds.get("daily_cost", 1.0)
            _alert_thresholds["cache_hit_rate"] = thresholds.get("cache_hit_rate", 0.2)
            _alert_thresholds["provider_errors"] = thresholds.get("provider_errors", 5)
            alert_checker = AlertChecker(call_store=call_store, cache_manager=cache_manager)
            logger.info("告警检查器已初始化，阈值: %s", _alert_thresholds)
    except Exception as e:
        logger.warning("读取配置失败: %s，使用默认配置", e)
        auto_trigger = AutoTrigger(enabled=False)
        _debug_mode = os.environ.get("LLM_ROUTER_DEBUG", "").lower() in ("1", "true", "yes")
        alert_checker = AlertChecker(call_store=call_store, cache_manager=cache_manager)
    project_store._init_project_schema()

    # ========== 能力中心初始化 ==========
    global capability_registry, capability_router, health_scheduler
    try:
        cap_cfg = config.get("capability", {}) if 'config' in dir() else {}
        if cap_cfg.get("enabled", False):
            from backend.capability import CapabilityRegistry, CapabilityRouter, HealthScheduler
            capability_registry = CapabilityRegistry()
            capability_router = CapabilityRouter(capability_registry)
            # 从配置加载能力
            capability_registry.load_from_config(str(config_path))
            # 自动启动已注册但未运行的能力
            asyncio.ensure_future(_auto_start_capabilities(capability_registry))
            # 启动健康检查
            hc_cfg = cap_cfg.get("health_check", {})
            if hc_cfg.get("enabled", True):
                health_scheduler = HealthScheduler(
                    registry=capability_registry,
                    interval=hc_cfg.get("interval", 30),
                    max_failures=hc_cfg.get("max_failures", 3),
                    recovery_count=hc_cfg.get("recovery_check_count", 2),
                )
                health_scheduler.start()
                logger.info("能力中心健康检查调度器已启动")
        else:
            logger.info("能力中心未启用")
    except Exception as e:
        logger.warning("能力中心初始化失败: %s（不阻塞主流程）", e)

    # ========== MIP 管理器初始化 ==========
    global mip_manager
    try:
        mip_manager = MIPManager()
        logger.info("MIP Manager 已初始化（%d 个项目）", len(mip_manager.list_projects()))
    except Exception as e:
        logger.warning("MIP Manager 初始化失败: %s", e)
        mip_manager = None

    yield

    # 停止 MIP 探活调度器
    if mip_manager:
        try:
            mip_manager.stop_health_scheduler()
        except Exception:
            pass
    # 停止健康检查
    if health_scheduler:
        try:
            health_scheduler.stop()
        except Exception:
            pass
    await intent_enhancer.close()


app = FastAPI(title="LLM-Router API", version="1.0.0", lifespan=lifespan)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("llm-router")


# ========== MCP (Model Context Protocol) 端点 ==========


@app.get("/mcp/sse")
async def mcp_sse(request: Request):
    """MCP SSE 连接端点

    建立 SSE 长连接，返回 session_id 用于后续消息收发。
    """
    global mcp_server
    if not mcp_server:
        return JSONResponse(status_code=503, content={"error": "MCP Server 未初始化"})
    return await mcp_server.handle_sse(request)


@app.post("/mcp/messages")
async def mcp_messages(request: Request):
    """MCP 消息收发端点

    接收 JSON-RPC 2.0 格式的 MCP 请求（tools/list、tools/call），
    通过 SSE 连接推送响应。
    """
    global mcp_server
    if not mcp_server:
        return JSONResponse(status_code=503, content={"error": "MCP Server 未初始化"})

    session_id = request.query_params.get("session_id", "")
    if not session_id:
        return JSONResponse(status_code=400, content={"error": "缺少必填参数 session_id"})
    return await mcp_server.handle_message(session_id, request)


@app.post("/api/v1/mcp/tools/list")
async def mcp_tools_list_http(request: Request):
    """MCP 工具列表（HTTP 直连版，无需 SSE 连接）"""
    global mcp_server
    if not mcp_server:
        return JSONResponse(status_code=503, content={"error": "MCP Server 未初始化"})
    result = await mcp_server.handle_tools_list_http(request)
    return JSONResponse(content=result)


@app.post("/api/v1/mcp/tools/call")
async def mcp_tools_call_http(request: Request):
    """MCP 工具调用（HTTP 直连版，无需 SSE 连接）"""
    global mcp_server
    if not mcp_server:
        return JSONResponse(status_code=503, content={"error": "MCP Server 未初始化"})
    result = await mcp_server.handle_tools_call_http(request)
    return JSONResponse(content=result)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    logger.error(f"[422] {request.method} {request.url.path}: {exc.errors()}")
    body = await request.body()
    logger.error(f"[422 BODY 前300B]: {body.decode('utf-8', errors='replace')[:300]}")
    return await request_validation_exception_handler(request, exc)

def _log_response(method, path, request_body, status_code, response_body, elapsed, client_ip, is_streaming=False):
    streaming_suffix = ", streaming" if is_streaming else ""
    logger.info(f"[OUT] {method} {path} → {status_code} ({elapsed:.0f}ms{streaming_suffix})")

    log_all_request(
        method=method, path=path, request_body=request_body,
        status_code=status_code, response_body=response_body,
        latency_ms=elapsed, client_ip=client_ip,
    )

    if status_code >= 400:
        log_request_failure(
            method=method, path=path, request_body=request_body,
            status_code=status_code, response_body=response_body,
            error_message=f"HTTP {status_code}",
            latency_ms=elapsed, client_ip=client_ip,
        )


def _log_exception(method, path, request_body, exception, elapsed, client_ip):
    logger.error(f"[EXCEPTION] {method} {path}: {exception}")
    log_request_failure(
        method=method, path=path, request_body=request_body,
        status_code=500, response_body=str(exception),
        error_message=str(exception),
        latency_ms=elapsed, client_ip=client_ip,
    )


@app.middleware("http")
async def log_requests(request, call_next):
    import time
    start = time.time()
    body = await request.body()
    client_ip = request.client.host if request.client else ""
    body_str = body.decode("utf-8", errors="replace")

    logger.info(f"[IN] {request.method} {request.url.path} ({len(body)}B body)")

    try:
        response = await call_next(request)
        elapsed = (time.time() - start) * 1000

        if isinstance(response, StreamingResponse):
            _log_response(request.method, request.url.path, body_str, response.status_code, "<streaming>", elapsed, client_ip, is_streaming=True)
            return response

        resp_body = b""
        async for chunk in response.body_iterator:
            resp_body += chunk

        from fastapi.responses import Response
        response = Response(
            content=resp_body,
            status_code=response.status_code,
            headers=dict(response.headers),
            media_type=response.media_type,
        )

        _log_response(request.method, request.url.path, body_str, response.status_code, resp_body.decode("utf-8", errors="replace"), elapsed, client_ip)

        return response
    except Exception as e:
        elapsed = (time.time() - start) * 1000
        _log_exception(request.method, request.url.path, body_str, e, elapsed, client_ip)
        raise

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(feedback_router)
app.include_router(settings_router)
app.include_router(mip_router)


@app.get("/api/v1/calls")
def list_calls(limit: int = 50):
    calls = call_store.get_recent_calls(limit)
    return {"success": True, "data": calls}


@app.get("/api/v1/costs")
def get_costs():
    by_provider = call_store.get_cost_by_provider()
    by_date = call_store.get_cost_by_date(30)
    return {"success": True, "data": {"by_provider": by_provider, "by_date": by_date}}


@app.get("/api/v1/quality")
def get_quality(limit: int = 100):
    return {"success": True, "data": report_quality_summary(call_store, limit)}


@app.get("/api/v1/optimize")
def get_optimize(limit: int = 200):
    return {"success": True, "data": analyze_and_suggest(call_store, limit)}


@app.get("/api/v1/failures")
def get_failures(days: int = 7, status_code: int = None):
    from ..tracker.request_log import query_failures
    failures = query_failures(days, status_code)
    return {"success": True, "data": failures[:100], "total": len(failures)}


@app.get("/api/v1/failures/report")
def get_failure_report(days: int = 7):
    from ..tracker.request_log import query_failures
    failures = query_failures(days)
    if not failures:
        return {"success": True, "data": {"message": f"最近 {days} 天无失败记录", "total": 0}}
    by_status = {}
    for f in failures:
        sc = f["status_code"]
        by_status.setdefault(sc, []).append(f)
    report = []
    for sc, entries in sorted(by_status.items()):
        report.append({
            "status_code": sc,
            "count": len(entries),
            "samples": entries[:3],
        })
    return {"success": True, "data": {"total": len(failures), "by_status": report}}


@app.get("/api/v1/stats")
def get_stats():
    calls = call_store.get_recent_calls(500)
    total_calls = len(calls)
    error_calls = len([c for c in calls if c["status"] == "error"])
    total_cost = sum(c["cost"] for c in calls)
    active_models = len(
        set(f"{c['provider']}/{c['model']}" for c in calls)
    )

    scribe_stats = {}
    if skill_router:
        try:
            scribe_stats = skill_router.collector.get_stats()
        except Exception:
            scribe_stats = {"total_cases": 0, "avg_quality_score": 0, "total_cost": 0}

    cache_stats = {}
    if cache_manager:
        try:
            cache_stats = cache_manager.stats()
        except Exception:
            cache_stats = {"entries": 0, "hits": 0, "misses": 0, "hit_rate": 0}

    return {
        "success": True,
        "data": {
            "total_calls": total_calls,
            "error_calls": error_calls,
            "error_rate": round(error_calls / total_calls * 100, 1) if total_calls else 0,
            "total_cost": total_cost,
            "active_models": active_models,
            "scribe": scribe_stats,
            "cache": cache_stats,
        },
    }


@app.get("/api/v1/cache/stats")
def get_cache_stats():
    global cache_manager
    if not cache_manager:
        return {"success": False, "error": "缓存未初始化"}
    return {"success": True, "data": cache_manager.stats()}


@app.post("/api/v1/cache/clear")
def clear_cache():
    global cache_manager, _debug_mode
    if not _debug_mode:
        return {"success": False, "error": "仅开发模式可用"}
    if not cache_manager:
        return {"success": False, "error": "缓存未初始化"}
    cache_manager.clear()
    return {"success": True, "message": "缓存已清空"}


@app.get("/api/v1/headroom/stats")
def get_headroom_stats():
    """获取 Headroom 压缩统计"""
    global providers
    router = providers.get("router")
    if not router:
        return {"success": False, "error": "路由引擎未初始化"}
    # CompressedProvider 有 get_compression_stats 方法
    if hasattr(router, "get_compression_stats"):
        return {"success": True, "data": router.get_compression_stats()}
    return {"success": False, "error": "Headroom 压缩未启用或不可用"}


# ========== 告警 API ==========

class ThresholdUpdateRequest(BaseModel):
    daily_cost: Optional[float] = None
    cache_hit_rate: Optional[float] = None
    provider_errors: Optional[int] = None


@app.get("/api/v1/alerts")
def get_alerts():
    """获取当前告警列表"""
    global alert_checker, _alert_thresholds
    if not alert_checker:
        return {"success": False, "error": "告警检查器未初始化"}
    try:
        alerts = alert_checker.check_all(
            daily_cost_threshold=_alert_thresholds["daily_cost"],
            cache_hit_rate_threshold=_alert_thresholds["cache_hit_rate"],
            provider_errors_threshold=_alert_thresholds["provider_errors"],
        )
        return {
            "success": True,
            "data": {
                "alerts": alerts,
                "checked_at": datetime.now(timezone.utc).isoformat(),
            },
        }
    except Exception as e:
        logger.exception("告警检查失败")
        return {"success": False, "error": str(e)}


@app.post("/api/v1/alerts/thresholds")
def update_thresholds(req: ThresholdUpdateRequest):
    """更新告警阈值"""
    global _alert_thresholds
    if req.daily_cost is not None:
        _alert_thresholds["daily_cost"] = req.daily_cost
    if req.cache_hit_rate is not None:
        _alert_thresholds["cache_hit_rate"] = req.cache_hit_rate
    if req.provider_errors is not None:
        _alert_thresholds["provider_errors"] = req.provider_errors
    logger.info("告警阈值已更新: %s", _alert_thresholds)
    return {"success": True, "message": "阈值已更新"}


# ========== OpenAI 兼容端点（autoRunning 单模型代理） ==========

@app.get("/v1/models")
async def list_models():
    """返回可用模型列表（autoRunning 虚拟模型 + 后端实际模型）"""
    import time
    created = int(time.time())
    models = [
        {"id": "autoRunning", "object": "model", "created": created, "owned_by": "llm-router"},
        {"id": "local-qwen:latest", "object": "model", "created": created, "owned_by": "ollama"},
        {"id": "deepseek-v4-flash", "object": "model", "created": created, "owned_by": "deepseek"},
        {"id": "deepseek-v4-pro", "object": "model", "created": created, "owned_by": "deepseek"},
    ]
    return {"object": "list", "data": models}

class OpenAIChatMessage(BaseModel):
    role: str
    content: Optional[str | list] = None
    tool_calls: Optional[list] = None


class OpenAIChatRequest(BaseModel):
    model: str
    messages: list[dict]
    stream: bool = False
    temperature: float = 0.7
    max_tokens: int = 4096
    tools: Optional[list] = None
    tool_choice: Optional[str | dict] = None
    stop: Optional[str | list[str]] = None
    top_p: float = 1.0
    n: int = 1
    frequency_penalty: float = 0.0
    presence_penalty: float = 0.0
    response_format: Optional[dict] = None
    seed: Optional[int] = None
    user: str = ""
    logprobs: Optional[bool] = None
    top_logprobs: Optional[int] = None
    parallel_tool_calls: Optional[bool] = None

    @property
    def extra_kwargs(self) -> dict:
        """提取需要透传给 provider 的参数"""
        kwargs = {}
        for k in ("stop", "top_p", "frequency_penalty", "presence_penalty",
                  "response_format", "seed", "logprobs", "top_logprobs"):
            v = getattr(self, k, None)
            if v is not None and v != getattr(OpenAIChatRequest, k, None):
                kwargs[k] = v
        if self.parallel_tool_calls is not None:
            kwargs["parallel_tool_calls"] = self.parallel_tool_calls
        return kwargs


def _extract_text_from_content(content) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        texts = []
        for part in content:
            if isinstance(part, dict) and part.get("type") == "text":
                texts.append(part.get("text", ""))
        return "\n".join(texts)
    return str(content)


def _log_messages_structure(messages: list[dict]) -> None:
    """诊断日志：记录 messages 的结构信息，用于排查"继续丢失上下文"问题

    在 INFO 级别记录：
    - 消息总数
    - 每条消息的 role、content 长度、是否有 tool_calls
    - 最后一条 user 消息的前 100 字符
    - 所有 system 消息的内容长度（方便判断 system prompt 膨胀情况）
    """
    if not logger.isEnabledFor(logging.INFO):
        return
    total = len(messages)
    roles_count = {}
    for msg in messages:
        role = msg.get("role", "?")
        roles_count[role] = roles_count.get(role, 0) + 1

    summary_parts = [
        f"msgs={total}",
        f"roles={{{', '.join(f'{k}={v}' for k, v in sorted(roles_count.items()))}}}",
    ]

    # 记录最后一条 user 消息的前 100 字符
    for msg in reversed(messages):
        if msg.get("role") == "user":
            content = msg.get("content", "")
            if isinstance(content, str):
                text_preview = content[:100].replace("\n", "\\n")
            elif isinstance(content, list):
                text_preview = f"[list:{len(content)} parts]"
            else:
                text_preview = str(content)[:100]
            summary_parts.append(f'last_user="{text_preview}"')
            break

    # 记录 system 消息总长度
    system_total_len = 0
    for msg in messages:
        if msg.get("role") == "system":
            content = msg.get("content", "")
            if isinstance(content, str):
                system_total_len += len(content)
    if system_total_len > 0:
        summary_parts.append(f"system_chars={system_total_len}")

    logger.info(f"[MSG_STRUCTURE] {' | '.join(summary_parts)}")


def _validate_chat_request(req: OpenAIChatRequest) -> Optional[JSONResponse]:
    if req.model != "autoRunning":
        return JSONResponse(
            status_code=400,
            content={
                "error": {
                    "message": f"model 字段必须为 'autoRunning'，收到: '{req.model}'",
                    "type": "invalid_request_error",
                    "code": "invalid_model",
                    "param": "model",
                }
            },
        )
    if not req.messages:
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "message": "messages 字段缺失或为空",
                    "type": "invalid_request_error",
                    "code": "missing_messages",
                    "param": "messages",
                }
            },
        )
    if not (0.0 <= req.temperature <= 2.0):
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "message": f"temperature 超出范围 [0, 2]: {req.temperature}",
                    "type": "invalid_request_error",
                    "code": "invalid_temperature",
                    "param": "temperature",
                }
            },
        )
    if not (1 <= req.max_tokens <= 32768):
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "message": f"max_tokens 超出范围 [1, 32768]: {req.max_tokens}",
                    "type": "invalid_request_error",
                    "code": "invalid_max_tokens",
                    "param": "max_tokens",
                }
            },
        )
    return None


def _is_all_providers_unavailable(error_message: str) -> bool:
    """检测错误消息是否为"所有 provider 不可用" """
    return "所有 provider 不可用" in (error_message or "")


PROVIDER_UNAVAILABLE_RESPONSE = JSONResponse(
    status_code=503,
    content={
        "error": {
            "message": "所有 provider 不可用",
            "type": "provider_error",
            "code": "provider_unavailable",
        }
    },
)


@app.post("/v1/chat/completions")
async def openai_chat_completions(req: OpenAIChatRequest):
    error = _validate_chat_request(req)
    if error:
        return error

    # ====== 诊断日志：记录请求消息结构 ======
    _log_messages_structure(req.messages)
    # ====================================

    tools = req.tools
    tool_choice = req.tool_choice
    router = providers.get("router")
    if not router:
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "message": "路由引擎未初始化",
                    "type": "server_error",
                    "code": "internal_error",
                    "param": None,
                }
            },
        )
    # 流式请求：先检查 router 可用性，全部不可用则直接返回 503
    if req.stream and not await router.is_available():
        return PROVIDER_UNAVAILABLE_RESPONSE
    routing_context = await _build_completions_context(req.messages)
    if req.stream:
        resp = await _handle_streaming_chat(req, router, routing_context, tools, tool_choice)
        asyncio.ensure_future(_record_lifeline_async(req, routing_context))
        return resp
    resp = await _handle_non_streaming_chat(req, router, routing_context, tools, tool_choice)
    asyncio.ensure_future(_record_lifeline_async(req, routing_context))
    return resp


def _make_chat_id() -> str:
    return f"chatcmpl-aur-{int(time.time() * 1000)}"


def _build_chat_response(
    chat_id: str, created: int, intent_label: str, quality_score: float,
    response: Any, content: Optional[str], finish_reason: str, tool_calls: Optional[list],
    decision_source: str = "rule",
) -> dict:
    message: dict[str, Any] = {"role": "assistant", "content": content}
    if tool_calls:
        message["tool_calls"] = tool_calls
    return {
        "id": chat_id,
        "object": "chat.completion",
        "created": created,
        "model": "autoRunning",
        "choices": [{"index": 0, "message": message, "finish_reason": finish_reason, "logprobs": None}],
        "usage": {
            "prompt_tokens": response.input_tokens,
            "completion_tokens": response.output_tokens,
            "total_tokens": response.input_tokens + response.output_tokens,
        },
        "_llm_router": {
            "actual_model": f"{response.provider}/{response.model}",
            "actual_provider": response.provider,
            "task_id": intent_label,
            "task_name": TASK_NAME_MAP.get(intent_label, "路由决策"),
            "quality_score": quality_score,
            "cost": response.cost,
            "latency_ms": response.latency_ms,
            "decision_source": decision_source,
        },
    }


async def _build_pattern_hints(ctx: dict) -> None:
    """共享 pattern_hints 构建逻辑，带数据量阈值检查

    案例数 < 50 时跳过 pattern 挖掘以节省资源；
    min_samples 随数据量动态调整（5～10）。
    """
    if not skill_router:
        return
    try:
        count = skill_router.collector.count()
        if count < 50:
            return
        min_samples = min(10, max(5, count // 20))
        patterns = skill_router.miner.mine(min_samples=min_samples)
        if patterns:
            ctx["pattern_hints"] = [
                {
                    "intent": p.intent,
                    "recommended_model": p.recommended_model,
                    "confidence": p.confidence,
                    "sample_count": p.sample_count,
                }
                for p in patterns[:5]
            ]
            ctx.setdefault("_llm_router", {})["pattern_mined"] = True
    except Exception:
        pass


async def _build_completions_context(messages: list[dict]) -> dict:
    context: dict = {"task_id": "fallback"}
    user_text = ""
    for msg in reversed(messages):
        if msg.get("role") == "user":
            content = msg.get("content", "")
            if isinstance(content, str):
                user_text = content
            elif isinstance(content, list):
                texts = []
                for part in content:
                    if isinstance(part, dict) and part.get("type") == "text":
                        texts.append(part.get("text", ""))
                user_text = "\n".join(texts)
            break
    if intent_enhancer:
        try:
            enhancement = await intent_enhancer.enhance(user_text, "")
            if enhancement.is_enhanced and enhancement.intent_label:
                context["intent_label"] = enhancement.intent_label
        except Exception:
            pass
    await _build_pattern_hints(context)
    return context


def _fire_and_forget_enrich(case_id: int, user_input: str, response_content: str) -> None:
    """后台自动标签提取（fire-and-forget，不阻塞主流程）"""
    global skill_router
    if not skill_router:
        return
    try:
        asyncio.ensure_future(
            skill_router.collector.enrich_case(case_id, user_input, response_content)
        )
    except Exception:
        pass


async def _record_scribe_for_stream(
    user_input: str,
    accumulated_content: str,
    intent_label: str,
    provider: str,
    model: str,
    input_tokens: int,
    output_tokens: int,
    cost: float,
    latency_ms: int,
    quality_score: float,
    decision_source: str,
):
    """旁路记录到 scribe 库，失败不阻塞主流程

    供流式和非流式 handler 共享调用
    """
    global skill_router
    if not skill_router:
        return
    try:
        from ..scribe.interfaces import CaseRecord
        case_record = CaseRecord(
            intent=intent_label,
            user_input=user_input,
            response_content=accumulated_content,
            provider=provider,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost=cost,
            latency_ms=latency_ms,
            quality_score=quality_score,
            tags=[provider, model, "autoRunning", f"decision:{decision_source}"],
            source="autoRunning",
        )
        case_id = skill_router.collector.record(case_record)
        await _try_sync_experience_to_skill(case_record, case_id)
        # 后台自动标签提取（不阻塞主流程）
        _fire_and_forget_enrich(case_id, user_input, accumulated_content)
    except Exception:
        logger.exception("书记员流式记录失败（不阻塞主流程）")


async def _handle_non_streaming_chat(
    req: OpenAIChatRequest,
    router: "BaseProvider",
    routing_context: dict,
    tools: Optional[list],
    tool_choice: Optional[str | dict],
):
    chat_id = _make_chat_id()
    created = int(time.time())
    messages = _clean_messages_openai(req.messages)
    extra = req.extra_kwargs
    try:
        response = await router.chat(
            messages, model="autoRunning",
            temperature=req.temperature, max_tokens=req.max_tokens,
            routing_context=routing_context,
            tools=tools, tool_choice=tool_choice,
            **extra,
        )
    except Exception as e:
        logger.exception("路由调用失败")
        # 检测 provider 不可用异常
        if _is_all_providers_unavailable(str(e)):
            return PROVIDER_UNAVAILABLE_RESPONSE
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "message": f"后端路由异常: {str(e)}",
                    "type": "server_error",
                    "code": "internal_error",
                    "param": None,
                }
            },
        )
    # 检测 response.error 中的 provider 不可用
    if response.error and _is_all_providers_unavailable(response.error):
        return PROVIDER_UNAVAILABLE_RESPONSE
    finish_reason = "stop"
    tool_calls = None
    content = response.content
    if response.tool_calls:
        finish_reason = "tool_calls"
        tool_calls = response.tool_calls
        content = None
    if response.error:
        finish_reason = "error"
        tool_calls = None
        content = response.error
    intent_label = routing_context.get("intent_label", "fallback")
    quality_score = 0.0
    if not response.error:
        try:
            from ..evaluator.score import evaluate_response
            q = evaluate_response(response, intent_label)
            quality_score = q.overall_score
        except Exception:
            pass
    decision_source = response.decision_source

    if skill_router and not response.error:
        await _record_scribe_for_stream(
            user_input=_extract_user_text_from_messages(req.messages),
            accumulated_content=response.content or "",
            intent_label=intent_label,
            provider=response.provider,
            model=response.model,
            input_tokens=response.input_tokens,
            output_tokens=response.output_tokens,
            cost=response.cost,
            latency_ms=int(response.latency_ms),
            quality_score=quality_score,
            decision_source=decision_source,
        )
        # F-025: 同步写入 calls.db（供 Calls 页面读取）
        if call_store and not response.error:
            try:
                call_store.record_call(
                    task_id=intent_label or "auto",
                    task_name=TASK_NAME_MAP.get(intent_label, intent_label or "auto"),
                    provider=response.provider,
                    model=response.model,
                    input_tokens=response.input_tokens,
                    output_tokens=response.output_tokens,
                    cost=response.cost or 0.0,
                    latency_ms=response.latency_ms or 0.0,
                )
            except Exception:
                logger.exception("call_store 记录失败（不阻塞主流程）")

    return _build_chat_response(chat_id, created, intent_label, quality_score, response, content, finish_reason, tool_calls, decision_source)


async def _handle_streaming_chat(
    req: OpenAIChatRequest,
    router: "BaseProvider",
    routing_context: dict,
    tools: Optional[list],
    tool_choice: Optional[str | dict],
):
    chat_id = _make_chat_id()
    created = int(time.time())
    messages = _clean_messages_openai(req.messages)
    start_time = time.time()
    accumulated_content = ""
    user_input = _extract_user_text_from_messages(req.messages)
    intent_label = routing_context.get("intent_label", "fallback")
    extra = req.extra_kwargs

    async def event_stream():
        nonlocal accumulated_content, intent_label
        first_chunk_sent = False
        try:
            async for chunk in router.chat_stream(
                messages, model="autoRunning",
                temperature=req.temperature, max_tokens=req.max_tokens,
                routing_context=routing_context,
                tools=tools, tool_choice=tool_choice,
                **extra,
            ):
                if not first_chunk_sent:
                    first_chunk_sent = True
                    yield f"data: {json.dumps({'id': chat_id, 'object': 'chat.completion.chunk', 'created': created, 'model': 'autoRunning', 'choices': [{'index': 0, 'delta': {'role': 'assistant', 'content': ''}, 'finish_reason': None, 'logprobs': None}]})}\n\n"

                delta: dict[str, Any] = {}

                if chunk.tool_calls:
                    delta["tool_calls"] = chunk.tool_calls
                elif chunk.content:
                    delta["content"] = chunk.content
                    accumulated_content += chunk.content

                finish_reason = None
                if chunk.finish_reason:
                    if chunk.finish_reason.startswith("error"):
                        finish_reason = "error"
                    else:
                        finish_reason = chunk.finish_reason

                if delta or finish_reason:
                    payload = {
                        "id": chat_id,
                        "object": "chat.completion.chunk",
                        "created": created,
                        "model": "autoRunning",
                        "choices": [
                            {
                                "index": 0,
                                "delta": delta,
                                "finish_reason": finish_reason,
                                "logprobs": None,
                            }
                        ],
                    }
                    yield f"data: {json.dumps(payload)}\n\n"

                if finish_reason:
                    yield "data: [DONE]\n\n"
                    return

        except Exception as e:
            logger.exception("流式调用失败")
            yield f"data: {json.dumps({'id': chat_id, 'object': 'chat.completion.chunk', 'created': created, 'model': 'autoRunning', 'choices': [{'index': 0, 'delta': {}, 'finish_reason': 'error', 'logprobs': None}]})}\n\n"
            yield "data: [DONE]\n\n"

    async def event_stream_with_scribe():
        """包裹 event_stream，流结束后旁路记录到 scribe"""
        nonlocal accumulated_content, intent_label
        try:
            async for data in event_stream():
                yield data
        finally:
            # 流结束后，从 router.last_decision 获取路由元数据并记录
            latency_ms = int((time.time() - start_time) * 1000)
            decision_source = "rule"
            provider = ""
            model = ""
            input_tokens = 0
            cost = 0.0
            if hasattr(router, "last_decision") and router.last_decision:
                decision = router.last_decision
                provider = decision.provider_name
                model = decision.model
                decision_source = decision.decision_source
                input_tokens = decision.estimated_tokens
                intent_label = intent_label or "fallback"
            # 估算 output token 数：从累计内容长度估算
            output_tokens = max(1, len(accumulated_content) // 3)
            # 计算 quality_score：调用 evaluator 的评分函数
            quality_score = 0.0
            try:
                from ..evaluator.score import score_latency, score_token_efficiency, compute_error_penalty
                # 流式正常结束（accumulated_content 非空），无错误
                error_penalty = compute_error_penalty(None)
                latency_score_val = score_latency(latency_ms, intent_label)
                token_efficiency = score_token_efficiency(input_tokens, output_tokens)
                base_score = 100.0 - error_penalty
                quality_score = latency_score_val * 0.4 + token_efficiency * 0.2 + base_score * 0.4
                quality_score = max(0, min(100, round(quality_score, 1)))
            except Exception:
                pass
            await _record_scribe_for_stream(
                user_input=user_input,
                accumulated_content=accumulated_content,
                intent_label=intent_label,
                provider=provider,
                model=model,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cost=cost,
                latency_ms=latency_ms,
                quality_score=quality_score,
                decision_source=decision_source,
            )
            # F-025: 同步写入 calls.db
            if call_store and accumulated_content:
                try:
                    call_store.record_call(
                        task_id=intent_label or "auto",
                        task_name=TASK_NAME_MAP.get(intent_label, intent_label or "auto"),
                        provider=provider,
                        model=model,
                        input_tokens=input_tokens,
                        output_tokens=output_tokens,
                        cost=cost or 0.0,
                        latency_ms=latency_ms or 0.0,
                    )
                except Exception:
                    logger.exception("call_store 记录失败（不阻塞主流程）")

    return StreamingResponse(event_stream_with_scribe(), media_type="text/event-stream")


def _extract_user_text_from_messages(messages: list[dict]) -> str:
    texts = []
    for msg in messages:
        if msg.get("role") == "user":
            content = msg.get("content", "")
            texts.append(str(content))
    return "\n".join(texts)


def _extract_project_name_from_messages(messages: list[dict]) -> Optional[str]:
    """从 Trae 系统消息中提取工作目录，取最后一级作为项目名"""
    import re
    # Trae 系统消息中的工作目录模式：Primary working directory、working directory 等
    dir_patterns = [
        r'(?:Primary\s+)?working\s+directory[:\s]+([A-Za-z]:[\\/][^\s\n]+)',
        r'Workspace[:\s]+([A-Za-z]:[\\/][^\s\n]+)',
        r'cwd[:\s]+([A-Za-z]:[\\/][^\s\n]+)',
    ]
    for msg in messages:
        content = str(msg.get("content", ""))
        if not content:
            continue
        for pat in dir_patterns:
            match = re.search(pat, content, re.IGNORECASE)
            if match:
                path = match.group(1).rstrip('/\\')
                # 取最后一级目录作为项目名
                return os.path.basename(path)
    return None


def _clean_messages_openai(messages: list[dict]) -> list[dict]:
    cleaned = []
    for msg in messages:
        entry = dict(msg)
        content = entry.get("content")
        if isinstance(content, list):
            entry["content"] = _extract_text_from_content(content)
        elif content is None:
            entry["content"] = ""
        cleaned.append(entry)
    return cleaned


# ========== SOP 推荐 API ==========

@app.get("/api/v1/sop/recommend")
async def sop_recommend(project: str = "llm", task: str = ""):
    """获取 SOP 推荐（仅建议，不自动创建SOP）

    调决策网关获取当前阶段的推荐 Agent/Skill/SOP 模板，
    返回建议但不创建 SOP 实例，需人工确认后手动创建。

    - 决策网关不可用时会降级返回空推荐
    """
    global sop_engine
    if not sop_engine:
        return {"success": False, "error": "SOP 引擎未初始化"}
    try:
        recommendation = await sop_engine.recommend_next(project, task)
        return {"success": True, "data": recommendation}
    except Exception as e:
        return {"success": False, "error": str(e)}


# ========== 项目管理 / 基线管理 API ==========

class ProjectUpdateRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    baseline_version: Optional[str] = None
    data_source: Optional[str] = None


@app.get("/api/v1/projects")
def list_projects_api(status: str = ""):
    try:
        data = project_store.list_projects(status or None)
        return {"success": True, "data": data}
    except Exception as e:
        logger.exception("list_projects 失败")
        return {"success": False, "error": str(e)}


@app.get("/api/v1/projects/{project_id}")
def get_project_api(project_id: str):
    try:
        data = project_store.get_project(project_id)
        if data is None:
            return {"success": False, "error": f"项目 {project_id} 不存在"}
        return {"success": True, "data": data}
    except Exception as e:
        logger.exception("get_project 失败")
        return {"success": False, "error": str(e)}


@app.post("/api/v1/projects")
def create_project_api(req: ProjectCreate):
    try:
        data = project_store.create_project(
            name=req.name, description=req.description,
            status=req.status, baseline_version=req.baseline_version,
            data_source=req.data_source,
        )
        return {"success": True, "data": data}
    except Exception as e:
        logger.exception("create_project 失败")
        return {"success": False, "error": str(e)}


@app.put("/api/v1/projects/{project_id}")
def update_project_api(project_id: str, req: ProjectUpdateRequest):
    try:
        existing = project_store.get_project(project_id)
        if existing is None:
            return {"success": False, "error": f"项目 {project_id} 不存在"}
        kwargs = {k: v for k, v in req.model_dump().items() if v is not None}
        data = project_store.update_project(project_id, **kwargs)
        return {"success": True, "data": data}
    except Exception as e:
        logger.exception("update_project 失败")
        return {"success": False, "error": str(e)}


@app.delete("/api/v1/projects/{project_id}")
def delete_project_api(project_id: str):
    try:
        deleted = project_store.delete_project(project_id)
        if not deleted:
            return {"success": False, "error": f"项目 {project_id} 不存在"}
        return {"success": True, "data": {"deleted": True}}
    except Exception as e:
        logger.exception("delete_project 失败")
        return {"success": False, "error": str(e)}


@app.post("/api/v1/projects/{project_id}/events")
def add_event_api(project_id: str, req: ProjectEventCreate):
    try:
        existing = project_store.get_project(project_id)
        if existing is None:
            return {"success": False, "error": f"项目 {project_id} 不存在"}
        data = project_store.add_event(
            project_id=project_id, event_type=req.event_type,
            description=req.content, source=req.source,
        )
        return {"success": True, "data": data}
    except Exception as e:
        logger.exception("add_event 失败")
        return {"success": False, "error": str(e)}


@app.get("/api/v1/projects/{project_id}/events")
def list_events_api(project_id: str, event_type: str = "", limit: int = 50):
    try:
        data = project_store.list_events(
            project_id, event_type or None, limit,
        )
        return {"success": True, "data": data}
    except Exception as e:
        logger.exception("list_events 失败")
        return {"success": False, "error": str(e)}


@app.post("/api/v1/projects/{project_id}/baselines")
def create_baseline_api(project_id: str, req: BaselineCreate):
    try:
        existing = project_store.get_project(project_id)
        if existing is None:
            return {"success": False, "error": f"项目 {project_id} 不存在"}
        data = project_store.create_baseline(
            project_id=project_id, version=req.version,
            snapshot=req.snapshot,
        )
        if data is None:
            return {"success": False, "error": "创建基线失败"}
        return {"success": True, "data": data}
    except Exception as e:
        logger.exception("create_baseline 失败")
        return {"success": False, "error": str(e)}


@app.get("/api/v1/projects/{project_id}/baselines")
def list_baselines_api(project_id: str):
    try:
        data = project_store.list_baselines(project_id)
        return {"success": True, "data": data}
    except Exception as e:
        logger.exception("list_baselines 失败")
        return {"success": False, "error": str(e)}


class TraeImportRequest(BaseModel):
    project_name: str = ""
    messages: list[dict]
    source: str = "trae_export"  # trae_export | autorunning_scribe
    model: str = ""
    provider: str = ""


@app.post("/api/v1/import/conversation")
def import_trae_conversation(req: TraeImportRequest):
    """导入对话历史到项目管理

    支持 Trae 导出和 autoRunning 书记员两种数据源。
    自动创建或复用项目，创建 session+prompt+生命线事件三步记录。
    """
    project_id = ""
    try:
        if not req.project_name:
            req.project_name = f"对话导入-{int(time.time())}"
        projects = project_store.list_projects()
        matched = [p for p in projects if p["name"] == req.project_name]
        if matched:
            project_id = matched[0]["id"]
        else:
            new_proj = project_store.create_project(
                name=req.project_name,
                description=f"从 {req.source} 导入的对话历史",
                data_source=req.source,
            )
            project_id = new_proj["id"]

        # 创建 session 和 prompt 记录（对齐 import_trae_local_chats）
        session = project_store.get_active_session(project_id)
        if not session:
            session = project_store.create_session(project_id)

        event_count = 0
        prompt_count = 0
        for msg in req.messages:
            role = msg.get("role", "")
            content = msg.get("content", "")
            tool_calls = msg.get("tool_calls")
            summary = content[:200] if content else ""
            if tool_calls:
                func_names = [tc.get("function", {}).get("name", "") for tc in tool_calls]
                summary = f"工具调用: {', '.join(func_names)}"
                if content:
                    summary = f"{content[:100]} → {summary}"

            # 记录 prompt（与 life line 对齐）
            seq = session["total_prompts"] + prompt_count + 1
            pid = project_store.record_prompt(
                session_id=session["id"],
                sequence=seq,
                role=role,
                content=str(content),
                intent="imported",
                decision_source="import",
                has_tool_calls=bool(tool_calls),
            )
            prompt_count += 1

            if role == "user":
                event_type = "note"
            elif role == "assistant":
                event_type = "decision" if tool_calls else "note"
            elif role == "tool":
                event_type = "milestone"
            else:
                event_type = "note"
            project_store.add_event(
                project_id=project_id,
                event_type=event_type,
                description=f"[{role}] {summary}",
                source=req.source,
                session_id=session["id"],
                prompt_id=pid,
            )
            event_count += 1

        return {"success": True, "data": {
            "project_id": project_id,
            "project_name": req.project_name,
            "events_imported": event_count,
            "prompts_imported": prompt_count,
            "session_id": session["id"],
            "source": req.source,
        }}
    except Exception as e:
        logger.exception("导入对话历史失败")
        return {"success": False, "error": str(e)}


# ========== 生命线 API ==========

class PromptLogRequest(BaseModel):
    session_id: str
    role: str
    content: str
    model: str = ""
    intent: str = ""
    decision_source: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0
    has_tool_calls: bool = False


class FileChangeLogRequest(BaseModel):
    prompt_id: int
    file_path: str
    change_type: str
    diff_summary: str = ""


@app.get("/api/v1/projects/{project_id}/lifeline")
def get_lifeline_api(project_id: str, limit: int = 200):
    try:
        data = project_store.get_lifeline(project_id, limit)
        return {"success": True, "data": data}
    except Exception as e:
        logger.exception("get_lifeline 失败")
        return {"success": False, "error": str(e)}


@app.post("/api/v1/projects/{project_id}/sessions")
def create_session_api(project_id: str):
    try:
        data = project_store.create_session(project_id)
        return {"success": True, "data": data}
    except Exception as e:
        logger.exception("create_session 失败")
        return {"success": False, "error": str(e)}


@app.get("/api/v1/projects/{project_id}/sessions")
def list_sessions_api(project_id: str):
    try:
        data = project_store.list_sessions(project_id)
        return {"success": True, "data": data}
    except Exception as e:
        logger.exception("list_sessions 失败")
        return {"success": False, "error": str(e)}


@app.post("/api/v1/sessions/{session_id}/end")
def end_session_api(session_id: str):
    try:
        ok = project_store.end_session(session_id)
        return {"success": ok}
    except Exception as e:
        logger.exception("end_session 失败")
        return {"success": False, "error": str(e)}


@app.get("/api/v1/sessions/{session_id}/prompts")
def list_prompts_api(session_id: str):
    try:
        data = project_store.list_prompts(session_id)
        return {"success": True, "data": data}
    except Exception as e:
        logger.exception("list_prompts 失败")
        return {"success": False, "error": str(e)}


@app.post("/api/v1/prompts/record")
def record_prompt_api(req: PromptLogRequest):
    try:
        pid = project_store.record_prompt(**req.model_dump())
        return {"success": True, "data": {"id": pid}}
    except Exception as e:
        logger.exception("record_prompt 失败")
        return {"success": False, "error": str(e)}


@app.post("/api/v1/file-changes/record")
def record_file_change_api(req: FileChangeLogRequest):
    try:
        fid = project_store.record_file_change(**req.model_dump())
        return {"success": True, "data": {"id": fid}}
    except Exception as e:
        logger.exception("record_file_change 失败")
        return {"success": False, "error": str(e)}


@app.get("/api/v1/prompts/{prompt_id}/file-changes")
def list_file_changes_for_prompt_api(prompt_id: int):
    try:
        data = project_store.list_file_changes(prompt_id=prompt_id)
        return {"success": True, "data": data}
    except Exception as e:
        logger.exception("list_file_changes 失败")
        return {"success": False, "error": str(e)}


# ========== 聚合层 API（Sprint 17 T-1704） ==========

from ..project_manager import aggregator


@app.get("/api/v1/projects/{project_id}/timeline")
def get_project_timeline(project_id: str, direction: str = "forward", limit: int = 50, offset: int = 0):
    """获取项目演变时间线，以指令为聚合单元展示"""
    try:
        if direction not in ("forward", "reverse"):
            return {"success": False, "error": "direction 参数必须为 forward 或 reverse"}
        existing = project_store.get_project(project_id)
        if existing is None:
            return {"success": False, "error": f"项目 {project_id} 不存在"}
        order = "ASC" if direction == "forward" else "DESC"
        conn = _get_db_for_aggregator()
        rows = conn.execute(
            f"""SELECT i.*, p.name as phase_name
                FROM instructions i
                LEFT JOIN phases p ON i.phase_id = p.id
                WHERE i.project_id = ?
                ORDER BY i.sequence {order}
                LIMIT ? OFFSET ?""",
            (project_id, limit, offset),
        ).fetchall()
        total_row = conn.execute(
            "SELECT COUNT(*) as cnt FROM instructions WHERE project_id = ?",
            (project_id,),
        ).fetchone()
        total_instructions = total_row["cnt"] if total_row else 0
        conn.close()
        items = []
        for r in rows:
            item = dict(r)
            for json_field in ("before_state", "after_state", "state_diff"):
                if isinstance(item.get(json_field), str):
                    try:
                        item[json_field] = json.loads(item[json_field])
                    except (json.JSONDecodeError, TypeError):
                        item[json_field] = {}
            state_diff = item.get("state_diff", {})
            if not isinstance(state_diff, dict):
                state_diff = {}
            items.append({
                "id": item["id"],
                "sequence": item["sequence"],
                "summary": item["summary"],
                "prompt_count": item["prompt_count"],
                "file_change_count": item["file_change_count"],
                "phase_id": item["phase_id"],
                "phase_name": item["phase_name"] or "",
                "created_at": item["created_at"],
                "state_diff": {
                    "added_files": state_diff.get("added_files", []),
                    "modified_files": state_diff.get("modified_files", []),
                    "deleted_files": state_diff.get("deleted_files", []),
                    "feature_changes": state_diff.get("feature_changes", []),
                },
            })
        return {
            "success": True,
            "data": {
                "project_id": project_id,
                "total_instructions": total_instructions,
                "direction": direction,
                "items": items,
            },
        }
    except Exception as e:
        logger.exception("get_timeline 失败")
        return {"success": False, "error": str(e)}


@app.get("/api/v1/projects/{project_id}/phases")
def get_project_phases(project_id: str):
    """获取项目的阶段划分列表"""
    try:
        existing = project_store.get_project(project_id)
        if existing is None:
            return {"success": False, "error": f"项目 {project_id} 不存在"}
        conn = _get_db_for_aggregator()
        rows = conn.execute(
            """SELECT p.*, e.description as milestone_description
               FROM phases p
               LEFT JOIN lifeline_events e ON p.milestone_event_id = e.id
               WHERE p.project_id = ?
               ORDER BY p.sequence ASC""",
            (project_id,),
        ).fetchall()
        total_row = conn.execute(
            "SELECT COUNT(*) as cnt FROM instructions WHERE project_id = ?",
            (project_id,),
        ).fetchone()
        total_instructions = total_row["cnt"] if total_row else 0
        conn.close()
        phases = []
        for r in rows:
            phases.append({
                "id": r["id"],
                "project_id": r["project_id"],
                "name": r["name"],
                "sequence": r["sequence"],
                "status": r["status"],
                "milestone_event_id": r["milestone_event_id"],
                "milestone_description": r["milestone_description"],
                "instruction_count": r["instruction_count"],
                "total_instructions": total_instructions,
                "started_at": r["started_at"],
                "completed_at": r["completed_at"],
            })
        return {"success": True, "data": phases}
    except Exception as e:
        logger.exception("get_phases 失败")
        return {"success": False, "error": str(e)}


@app.get("/api/v1/projects/{project_id}/file-changes")
def get_project_file_changes(project_id: str, sort_by: str = "count", limit: int = 50):
    """获取项目文件变更全景，按路径分组"""
    try:
        if sort_by not in ("count", "path"):
            return {"success": False, "error": "sort_by 参数必须为 count 或 path"}
        existing = project_store.get_project(project_id)
        if existing is None:
            return {"success": False, "error": f"项目 {project_id} 不存在"}
        conn = _get_db_for_aggregator()
        # 按 file_path 分组聚合
        rows = conn.execute(
            """SELECT fc.file_path,
                      COUNT(*) as change_count,
                      SUM(CASE WHEN fc.change_type = 'added' THEN 1 ELSE 0 END) as added_count,
                      SUM(CASE WHEN fc.change_type = 'modified' THEN 1 ELSE 0 END) as modified_count,
                      SUM(CASE WHEN fc.change_type = 'deleted' THEN 1 ELSE 0 END) as deleted_count,
                      MAX(fc.created_at) as last_changed_at
               FROM file_changes fc
               JOIN prompts p ON fc.prompt_id = p.id
               JOIN sessions s ON p.session_id = s.id
               WHERE s.project_id = ?
               GROUP BY fc.file_path""",
            (project_id,),
        ).fetchall()

        order_clause = "change_count DESC" if sort_by == "count" else "fc.file_path ASC"
        # 重新按排序取
        sorted_rows = conn.execute(
            f"""SELECT fc.file_path,
                      COUNT(*) as change_count,
                      SUM(CASE WHEN fc.change_type = 'added' THEN 1 ELSE 0 END) as added_count,
                      SUM(CASE WHEN fc.change_type = 'modified' THEN 1 ELSE 0 END) as modified_count,
                      SUM(CASE WHEN fc.change_type = 'deleted' THEN 1 ELSE 0 END) as deleted_count,
                      MAX(fc.created_at) as last_changed_at
               FROM file_changes fc
               JOIN prompts p ON fc.prompt_id = p.id
               JOIN sessions s ON p.session_id = s.id
               WHERE s.project_id = ?
               GROUP BY fc.file_path
               ORDER BY {order_clause}
               LIMIT ?""",
            (project_id, limit),
        ).fetchall()

        # 获取每个文件关联的 instruction_id
        files = []
        for r in sorted_rows:
            file_path = r["file_path"]
            # 查询关联的 instruction_id
            ins_rows = conn.execute(
                """SELECT DISTINCT ins.id as instruction_id
                   FROM instructions ins
                   JOIN sessions s ON ins.session_id = s.id
                   JOIN prompts p ON p.session_id = s.id
                   JOIN file_changes fc ON fc.prompt_id = p.id
                   WHERE s.project_id = ? AND fc.file_path = ?
                   ORDER BY ins.id ASC""",
                (project_id, file_path),
            ).fetchall()
            related_instructions = [ir["instruction_id"] for ir in ins_rows]
            files.append({
                "file_path": file_path,
                "change_count": r["change_count"],
                "change_types": {
                    "added": r["added_count"],
                    "modified": r["modified_count"],
                    "deleted": r["deleted_count"],
                },
                "last_changed_at": r["last_changed_at"],
                "related_instructions": related_instructions,
            })
        conn.close()
        total_changes = sum(f["change_count"] for f in files)
        return {
            "success": True,
            "data": {
                "project_id": project_id,
                "total_files_changed": len(files),
                "total_changes": total_changes,
                "files": files,
            },
        }
    except Exception as e:
        logger.exception("get_file_changes 失败")
        return {"success": False, "error": str(e)}


@app.get("/api/v1/projects/{project_id}/state")
def get_project_state(project_id: str):
    """获取项目当前最新状态快照"""
    try:
        existing = project_store.get_project(project_id)
        if existing is None:
            return {"success": False, "error": f"项目 {project_id} 不存在"}
        state = aggregator.compute_project_state(project_id)
        state["project_id"] = project_id
        state["version"] = 1
        return {"success": True, "data": state}
    except Exception as e:
        logger.exception("get_project_state 失败")
        return {"success": False, "error": str(e)}


@app.get("/api/v1/projects/{project_id}/instructions")
def get_project_instructions(project_id: str, limit: int = 50, offset: int = 0):
    """获取指令列表，含 before/after 状态"""
    try:
        existing = project_store.get_project(project_id)
        if existing is None:
            return {"success": False, "error": f"项目 {project_id} 不存在"}
        data = aggregator.get_instructions(project_id, limit, offset)
        data["project_id"] = project_id
        return {"success": True, "data": data}
    except Exception as e:
        logger.exception("get_instructions 失败")
        return {"success": False, "error": str(e)}


def _get_db_for_aggregator():
    """获取 aggregator 用的数据库连接（与 store 共享 scribe.db）"""
    from ..scribe.collector import _get_db
    conn = _get_db()
    conn.row_factory = sqlite3.Row
    return conn


# ========== Trae 本地数据导入 ==========

TRAE_PAST_CHAT_DIRS = [
    os.path.expanduser("~/AppData/Roaming/Trae CN/workspaceStorage"),
    os.path.expanduser("~/AppData/Roaming/TRAE SOLO CN/workspaceStorage"),
]


def _parse_past_chat_markdown(filepath: str) -> list[dict]:
    """解析 Trae past-chat Markdown 文件为消息列表"""
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    messages = []
    lines = content.split("\n")
    current_role = None
    current_content = []

    for line in lines:
        if line.startswith("## User"):
            if current_role and current_content:
                messages.append({"role": current_role, "content": "\n".join(current_content).strip()})
            current_role = "user"
            current_content = []
        elif line.startswith("## Assistant"):
            if current_role and current_content:
                messages.append({"role": current_role, "content": "\n".join(current_content).strip()})
            current_role = "assistant"
            current_content = []
        elif line.startswith("# ") or line.startswith(">") or line.startswith("---"):
            continue
        elif current_role:
            current_content.append(line)

    if current_role and current_content:
        messages.append({"role": current_role, "content": "\n".join(current_content).strip()})

    # 提取标题作为项目名
    title = ""
    for line in lines:
        if line.startswith("# "):
            title = line[2:].strip()
            break

    return messages, title


@app.post("/api/v1/import/trae-local")
def import_trae_local_chats(project_name: str = ""):
    """从 Trae 本地 past-chat 文件导入对话历史"""
    imported = 0
    results = []

    for base_dir in TRAE_PAST_CHAT_DIRS:
        if not os.path.exists(base_dir):
            continue
        for root, dirs, files in os.walk(base_dir):
            for f in files:
                if f.startswith("past-chat-") and f.endswith(".md"):
                    filepath = os.path.join(root, f)
                    try:
                        messages, chat_title = _parse_past_chat_markdown(filepath)
                        if not messages:
                            continue

                        name = project_name or chat_title or f"Trae会话-{os.path.basename(f)}"
                        projects = project_store.list_projects()
                        matched = [p for p in projects if p["name"] == name]
                        if matched:
                            project_id = matched[0]["id"]
                        else:
                            new_proj = project_store.create_project(
                                name=name,
                                description=f"从 Trae 本地 past-chat 导入",
                                data_source="trae_export",
                            )
                            project_id = new_proj["id"]

                        session = project_store.get_active_session(project_id)
                        if not session:
                            session = project_store.create_session(project_id)

                        for i, msg in enumerate(messages):
                            seq = session["total_prompts"] + i + 1
                            pid = project_store.record_prompt(
                                session_id=session["id"], sequence=seq,
                                role=msg["role"], content=msg["content"],
                            )
                            project_store.add_event(
                                project_id=project_id, event_type="prompt_sent",
                                description=f"[{msg['role']}] {msg['content'][:100]}",
                                source="trae_export", session_id=session["id"],
                                prompt_id=pid,
                            )
                            imported += 1

                        results.append({"file": f, "project": name, "messages": len(messages)})
                    except Exception as e:
                        logger.warning("解析 past-chat 失败 %s: %s", f, e)

    if not results:
        return {"success": True, "data": {"imported": 0, "message": "未找到 past-chat 文件", "scan_dirs": TRAE_PAST_CHAT_DIRS}}

    return {"success": True, "data": {"imported": imported, "files": results}}


# ========== Chat / 测试 API ==========

class ChatRequest(BaseModel):
    task_id: str = "fallback"
    message: str
    temperature: float = 0.7
    max_tokens: int = 4096


class ClarifyRequest(BaseModel):
    message: str


class ClarifyAndChatRequest(BaseModel):
    message: str
    confirmed_intent: str = ""


@app.get("/api/v1/tasks")
def list_tasks():
    tasks = [
        {"id": tid, "name": TASK_NAME_MAP.get(tid, tid), "description": ""}
        for tid in TASK_MODEL_MAP
    ]
    return {"success": True, "data": tasks}


async def _auto_start_capabilities(registry):
    """启动已注册但未运行的本地能力（process/docker 类型）

    在能力中心初始化后自动调用，不阻塞主流程。
    """
    try:
        from backend.capability.deploy.process import ProcessManager
        pm = ProcessManager()
        caps = registry.list()
        started = 0
        for cap in caps:
            if cap.status in ("online",) or cap.deploy_type not in ("process", "docker"):
                continue
            deploy_cfg = cap.deploy_config or {}
            command = deploy_cfg.get("command", "")
            if not command:
                continue
            port = deploy_cfg.get("port", 0)
            # 检查端口是否已被占用（服务可能已经在运行）
            if port and pm.find_by_port(port):
                logger.info("能力 '%s' 端口 %d 已被占用，跳过自动启动", cap.name, port)
                registry.update_status(cap.name, "online")
                registry.update_health_check(
                    cap.name,
                    __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    0,
                )
                started += 1
                continue
            # 启动进程
            args = deploy_cfg.get("args")
            cwd = deploy_cfg.get("work_dir")
            result = pm.spawn(command, args, cwd=cwd)
            if result["success"]:
                # 等待端口开放
                if port:
                    await pm.wait_for_port_async(port, timeout=deploy_cfg.get("start_timeout", 30))
                registry.update_status(cap.name, "online")
                registry.update_health_check(
                    cap.name,
                    __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    0,
                )
                started += 1
                logger.info("能力自动启动成功: %s (PID=%d)", cap.name, result.get("pid"))
            else:
                logger.warning("能力自动启动失败 '%s': %s", cap.name, result.get("error"))
        if started:
            logger.info("能力自动启动完成: %d 个已就绪", started)
    except Exception as e:
        logger.warning("能力自动启动异常（不阻塞主流程）: %s", e)


async def _try_sync_experience_to_skill(case, case_id: int):
    """记录案例到 Skill 知识服务，失败不阻塞主流程"""
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            await client.post(
                "http://localhost:18787/api/v2/knowledge/record",
                json={
                    "project": "llm",
                    "summary": f"[案例#{case_id}] {case.intent} - {case.model}",
                    "detail": f"用户输入: {case.user_input[:200]}\n响应: {case.response_content[:500]}",
                    "tags": case.tags + [f"cost:{case.cost}"],
                },
                timeout=3.0,
            )
    except Exception:
        pass


async def _record_lifeline_async(req: OpenAIChatRequest, routing_context: dict):
    """旁路记录每次 chat 请求到生命线，失败不阻塞主流程"""
    try:
        # 从 Trae 系统消息中提取项目工作目录名
        project_name = _extract_project_name_from_messages(req.messages)
        if not project_name:
            project_name = "autoRunning-未识别项目"

        projects = project_store.list_projects()
        matched = [p for p in projects if p["name"] == project_name]
        if matched:
            project_id = matched[0]["id"]
        else:
            new_proj = project_store.create_project(
                name=project_name,
                description="autoRunning 自动记录的会话",
                data_source="autorunning_scribe",
            )
            project_id = new_proj["id"]
        session = project_store.get_active_session(project_id)
        if not session:
            session = project_store.create_session(project_id)
        seq = session["total_prompts"] + 1
        user_text = _extract_user_text_from_messages(req.messages)
        intent_label = routing_context.get("intent_label", "fallback")
        has_tools = req.tools is not None
        prompt_id = project_store.record_prompt(
            session_id=session["id"],
            sequence=seq,
            role="user",
            content=user_text,
            intent=intent_label,
            decision_source=intent_label,
            has_tool_calls=has_tools,
        )
        project_store.add_event(
            project_id=project_id,
            event_type="prompt_sent",
            description=f"[{intent_label}] {user_text[:100]}",
            source="autorunning",
            session_id=session["id"],
            prompt_id=prompt_id,
            detail={"intent": intent_label, "has_tools": has_tools, "model": req.model},
        )
    except Exception:
        logger.debug("生命线记录失败（不阻塞）")


@app.post("/api/v1/chat")
async def chat(req: ChatRequest):
    messages = [{"role": "user", "content": req.message}]

    routing_context: dict = {"task_id": req.task_id}
    enhancer_info = {}

    if intent_enhancer:
        try:
            enhancement = await intent_enhancer.enhance(req.message, req.task_id)
            if enhancement.is_enhanced:
                if enhancement.knowledge_context:
                    messages = [
                        {"role": "system", "content": f"以下参考案例：\n{enhancement.knowledge_context}"},
                        {"role": "user", "content": req.message},
                    ]
                if enhancement.intent_label:
                    routing_context["intent_label"] = enhancement.intent_label
                enhancer_info = {
                    "enhanced": True,
                    "intent_label": enhancement.intent_label,
                    "latency_ms": enhancement.latency_ms,
                }
        except Exception as e:
            logger.warning("IntentEnhancer 增强失败: %s", e)

    await _build_pattern_hints(routing_context)

    router = providers.get("router")
    if router:
        response = await router.chat(
            messages, model="",
            temperature=req.temperature, max_tokens=req.max_tokens,
            routing_context=routing_context,
        )
        provider_name = response.provider
        model_id = response.model
    else:
        provider_name = _resolve_provider(req.task_id)
        provider = providers.get(provider_name)
        if not provider:
            return {
                "success": True,
                "data": {
                    "content": "", "model": "unknown",
                    "input_tokens": 0, "output_tokens": 0,
                    "cost": 0.0, "latency_ms": 0,
                    "error": f"Provider {provider_name} 不可用",
                    "quality_score": 0, "quality_breakdown": "",
                },
            }
        model_id = TASK_MODEL_MAP.get(req.task_id, "deepseek-v4-flash")
        if routing_context.get("intent_label"):
            model_id = TASK_MODEL_MAP.get(routing_context["intent_label"], model_id)
        response = await provider.chat(messages, model_id, req.temperature, req.max_tokens)

    quality_score = 0
    quality_breakdown = ""
    if not response.error:
        from ..evaluator.score import evaluate_response
        q = evaluate_response(response, req.task_id)
        quality_score = q.overall_score
        quality_breakdown = q.score_breakdown

    if skill_router and not response.error:
        from ..scribe.interfaces import CaseRecord
        case_record = CaseRecord(
            intent=routing_context.get("intent_label", req.task_id),
            user_input=req.message,
            response_content=response.content,
            provider=provider_name,
            model=model_id,
            input_tokens=response.input_tokens,
            output_tokens=response.output_tokens,
            cost=response.cost,
            latency_ms=int(response.latency_ms),
            quality_score=quality_score,
            tags=[provider_name, model_id, req.task_id],
            source="manual",
        )
        case_id = skill_router.collector.record(case_record)
        await _try_sync_experience_to_skill(case_record, case_id)
        _fire_and_forget_enrich(case_id, req.message, response.content)
        # F-025: 同步写入 calls.db
        if call_store:
            try:
                call_store.record_call(
                    task_id=routing_context.get("intent_label", req.task_id or "chat"),
                    task_name=req.task_id or "chat",
                    provider=provider_name,
                    model=model_id,
                    input_tokens=response.input_tokens,
                    output_tokens=response.output_tokens,
                    cost=response.cost or 0.0,
                    latency_ms=response.latency_ms or 0.0,
                )
            except Exception:
                logger.exception("call_store 记录失败（不阻塞主流程）")

    # SOP 自动触发（不阻塞主流程）
    auto_trigger_result = None
    if auto_trigger and sop_engine:
        try:
            intent_label = routing_context.get("intent_label", "")
            if auto_trigger.should_trigger(req.task_id, intent_label):
                template = auto_trigger.match_template(req.task_id, intent_label)
                if template:
                    sop_def = sop_engine.load(template)
                    state = sop_engine.create(sop_def)
                    auto_trigger_result = {"sop_id": state.sop_id, "template": template}
        except Exception:
            logger.warning("SOP 自动触发失败，不阻塞主流程")

    return {
        "success": True,
        "data": {
            "content": response.content,
            "model": f"{provider_name}/{model_id}",
            "input_tokens": response.input_tokens,
            "output_tokens": response.output_tokens,
            "cost": response.cost,
            "latency_ms": response.latency_ms,
            "error": response.error,
            "quality_score": quality_score,
            "quality_breakdown": quality_breakdown,
            "enhancer": enhancer_info or None,
            "decision_source": f"三层路由({routing_context.get('intent_label', req.task_id)})" if router else f"规则路由({req.task_id})",
            "sop_auto_trigger": auto_trigger_result,
        },
    }


@app.post("/api/v1/chat/clarify")
async def clarify_intent(req: ClarifyRequest):
    if not intent_enhancer:
        return {
            "success": True,
            "data": {
                "intent": "fallback",
                "confidence": 0.5,
                "source": "direct",
                "reason": "增强器未初始化，使用兜底路由",
                "clarification_needed": False,
            },
        }

    enhancement = await intent_enhancer.enhance(req.message)
    if enhancement.is_enhanced and enhancement.intent_label:
        return {
            "success": True,
            "data": {
                "intent": enhancement.intent_label,
                "confidence": enhancement.confidence,
                "source": "skill_knowledge",
                "reason": "基于 Skill 知识检索的意图识别",
                "clarification_needed": False,
                "enhanced_message": enhancement.enhanced_message,
                "enhancer_latency_ms": enhancement.latency_ms,
            },
        }

    return {
        "success": True,
        "data": {
            "intent": "fallback",
            "confidence": 0.3,
            "source": "direct",
            "reason": "知识检索未命中，使用兜底路由",
            "clarification_needed": False,
            "enhancer_latency_ms": enhancement.latency_ms,
        },
    }


@app.post("/api/v1/enhance")
async def enhance_request(req: ClarifyRequest):
    if not intent_enhancer:
        return {"success": False, "error": "增强器未初始化"}

    enhancement = await intent_enhancer.enhance(req.message)
    return {
        "success": True,
        "data": {
            "enhanced_message": enhancement.enhanced_message,
            "original_message": enhancement.original_message,
            "intent_label": enhancement.intent_label,
            "confidence": enhancement.confidence,
            "is_enhanced": enhancement.is_enhanced,
            "routing_hint": enhancement.routing_hint,
            "source_used": enhancement.source_used,
            "latency_ms": enhancement.latency_ms,
        },
    }


@app.post("/api/v1/chat/clarify-and-chat")
async def clarify_and_chat(req: ClarifyAndChatRequest):
    enhanced_task_id = req.confirmed_intent or "fallback"

    if intent_enhancer and not req.confirmed_intent:
        enhancement = await intent_enhancer.enhance(req.message)
        if enhancement.is_enhanced and enhancement.intent_label:
            enhanced_task_id = enhancement.intent_label
        elif enhancement.routing_hint:
            hint_task = intent_enhancer.routing_hint_to_task_id(enhancement.routing_hint)
            if hint_task:
                enhanced_task_id = hint_task

    chat_req = ChatRequest(task_id=enhanced_task_id, message=req.message)
    result = await chat(chat_req)
    if result["success"]:
        result["data"]["confirmed_intent"] = enhanced_task_id
    return result


@app.post("/api/v1/chat/stream")
async def chat_stream(req: ChatRequest):
    from fastapi.responses import StreamingResponse

    router = providers.get("router")
    if router:
        async def event_stream():
            messages = [{"role": "user", "content": req.message}]
            routing_context = {"task_id": req.task_id}
            try:
                async for chunk in router.chat_stream(
                    messages, model="",
                    temperature=req.temperature, max_tokens=req.max_tokens,
                    routing_context=routing_context,
                ):
                    if chunk.content:
                        yield f"data: {json.dumps({'type': 'token', 'content': chunk.content})}\n\n"
                    if chunk.finish_reason:
                        if chunk.finish_reason == "stop":
                            yield f"data: {json.dumps({'type': 'done'})}\n\n"
                        else:
                            yield f"data: {json.dumps({'type': 'error', 'message': chunk.finish_reason})}\n\n"
            except Exception as e:
                yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
    else:
        model_id = TASK_MODEL_MAP.get(req.task_id, "deepseek-v4-flash")
        provider_name = _resolve_provider(model_id)
        provider = providers.get(provider_name)

        if not provider:
            return {
                "success": True,
                "data": {
                    "content": "", "model": model_id,
                    "input_tokens": 0, "output_tokens": 0,
                    "cost": 0.0, "latency_ms": 0,
                    "error": f"Provider {provider_name} 不可用",
                    "quality_score": 0, "quality_breakdown": "",
                },
            }

        async def event_stream():
            messages = [{"role": "user", "content": req.message}]
            try:
                async for chunk in provider.chat_stream(messages, model_id, req.temperature, req.max_tokens):
                    if chunk.content:
                        yield f"data: {json.dumps({'type': 'token', 'content': chunk.content})}\n\n"
                    if chunk.finish_reason:
                        if chunk.finish_reason == "stop":
                            yield f"data: {json.dumps({'type': 'done'})}\n\n"
                        else:
                            yield f"data: {json.dumps({'type': 'error', 'message': chunk.finish_reason})}\n\n"
            except Exception as e:
                yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


def _resolve_provider(model_id: str) -> str:
    if model_id.startswith("deepseek"):
        return "deepseek"
    return "ollama"





# ========== V2 API（书记员核心） ==========

class RecordCallRequest(BaseModel):
    intent: str = "general"
    user_input: str
    response_content: str
    provider: str = ""
    model: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    cost: float = 0.0
    latency_ms: int = 0
    quality_score: float = 0.0
    tags: list[str] = []
    source: str = "manual"


class SearchCaseRequest(BaseModel):
    q: str = ""
    tags: list[str] = []
    limit: int = 5


class LogDecisionRequest(BaseModel):
    sprint: str
    decision: str
    assumption: str
    verification_method: str = ""
    verification_result: str = ""


@app.post("/api/v2/calls/record")
async def record_call(req: RecordCallRequest):
    from ..scribe.interfaces import CaseRecord
    case_record = CaseRecord(
        intent=req.intent, user_input=req.user_input,
        response_content=req.response_content, provider=req.provider,
        model=req.model, input_tokens=req.input_tokens,
        output_tokens=req.output_tokens, cost=req.cost,
        latency_ms=req.latency_ms, quality_score=req.quality_score,
        tags=req.tags, source=req.source,
    )
    case_id = skill_router.collector.record(case_record)
    await _try_sync_experience_to_skill(case_record, case_id)
    _fire_and_forget_enrich(case_id, req.user_input, req.response_content)
    return {"success": True, "data": {"id": case_id}}


@app.post("/api/v2/litellm/callback")
async def litellm_callback(request: Request):
    from ..scribe.interfaces import CaseRecord
    try:
        body = await request.json()
        model = body.get("model", "")
        provider = ""
        clean_model = model
        if "/" in model:
            parts = model.split("/", 1)
            provider = parts[0].lower()
            clean_model = parts[1]

        messages = body.get("messages", [])
        user_input = ""
        for msg in reversed(messages):
            if msg.get("role") == "user":
                content = msg.get("content", "")
                user_input = str(content) if not isinstance(content, str) else content
                break

        response_content = ""
        choices = body.get("choices", [])
        if choices and isinstance(choices, list):
            choice = choices[0]
            msg = choice.get("message", {})
            if msg:
                response_content = msg.get("content", "")

        usage = body.get("usage", {}) or {}
        input_tokens = usage.get("prompt_tokens", 0) or 0
        output_tokens = usage.get("completion_tokens", 0) or 0

        cost = float(body.get("cost", 0) or 0)

        case = CaseRecord(
            intent="unknown",
            user_input=str(user_input),
            response_content=str(response_content),
            provider=provider or "unknown",
            model=clean_model,
            input_tokens=int(input_tokens),
            output_tokens=int(output_tokens),
            cost=cost,
            tags=["litellm", provider or "unknown"],
            source="litellm",
        )
        case_id = skill_router.collector.record(case)
        _fire_and_forget_enrich(case_id, str(user_input), str(response_content))
        logger.info("LiteLLM webhook saved case #%s: %s", case_id, model)
        return {"success": True, "data": {"id": case_id}}
    except Exception as e:
        logger.exception("LiteLLM webhook 处理失败: %s", e)
        return {"success": False, "error": str(e)}


@app.get("/api/v2/cases")
async def search_cases(q: str = "", tags: str = "", limit: int = 5):
    from ..scribe.collector import _get_db
    tag_list = [t.strip() for t in tags.split(",") if t.strip()] if tags else None
    if q:
        results = skill_router.retriever.search(q, tag_list, limit)
    else:
        results = skill_router.collector.get_recent(tag_list, limit)
    # 补充 SearchResult 缺失的字段：用全量 SQL 查询补齐
    ids = [r.id for r in results]
    if ids:
        conn = _get_db()
        placeholders = ",".join("?" for _ in ids)
        rows = conn.execute(
            f"SELECT id, cost, input_tokens, output_tokens, latency_ms, source, created_at, tags FROM cases WHERE id IN ({placeholders})",
            ids,
        ).fetchall()
        conn.close()
        extra = {}
        for row in rows:
            extra[row["id"]] = {
                "cost": row["cost"] or 0,
                "input_tokens": row["input_tokens"] or 0,
                "output_tokens": row["output_tokens"] or 0,
                "latency_ms": row["latency_ms"] or 0,
                "source": row["source"] or "manual",
                "created_at": row["created_at"] or "",
            }
    else:
        extra = {}
    data = []
    for r in results:
        d = r.__dict__.copy()
        d.update(extra.get(r.id, {}))
        data.append(d)
    return {"success": True, "data": data}


@app.post("/api/v2/cases")
async def create_case(req: RecordCallRequest):
    from ..scribe.interfaces import CaseRecord
    case_id = skill_router.collector.record(CaseRecord(
        intent=req.intent, user_input=req.user_input,
        response_content=req.response_content, provider=req.provider,
        model=req.model, input_tokens=req.input_tokens,
        output_tokens=req.output_tokens, cost=req.cost,
        latency_ms=req.latency_ms, quality_score=req.quality_score,
        tags=req.tags, source=req.source,
    ))
    return {"success": True, "data": {"id": case_id}}


@app.delete("/api/v2/cases/{case_id}")
async def delete_case(case_id: int):
    deleted = skill_router.collector.delete(case_id)
    return {"success": deleted}


@app.get("/api/v2/patterns")
async def get_patterns(min_samples: int = 10):
    patterns = skill_router.miner.mine(min_samples)
    return {"success": True, "data": [{"name": p.name, "intent": p.intent, "description": p.description, "recommended_model": p.recommended_model, "confidence": p.confidence, "sample_count": p.sample_count} for p in patterns]}


@app.get("/api/v2/review/daily")
async def get_daily_review(date: str = None):
    report = skill_router.reporter.generate_daily(date)
    return {"success": True, "data": {"date": report.date, "total_calls": report.total_calls, "total_cost": report.total_cost, "total_saved": report.total_saved, "quality_distribution": report.quality_distribution, "top_models": report.top_models, "suggestions": report.suggestions}}


@app.get("/api/v2/stats")
async def get_scribe_stats():
    return {"success": True, "data": skill_router.collector.get_stats()}


@app.get("/api/v2/health")
async def v2_health():
    results = {}
    for name, skill in [
        ("collector", skill_router.collector),
        ("retriever", skill_router.retriever),
        ("miner", skill_router.miner),
        ("reporter", skill_router.reporter),
        ("error_guard", skill_router.error_guard),
    ]:
        try:
            results[name] = await skill.health_check()
        except Exception:
            results[name] = False
    return {"success": True, "data": results}


@app.post("/api/v2/decisions")
async def log_decision(req: LogDecisionRequest):
    did = skill_router.error_guard.log_decision(
        sprint=req.sprint, decision=req.decision,
        assumption=req.assumption,
        verification_method=req.verification_method,
        verification_result=req.verification_result,
    )
    return {"success": True, "data": {"id": did}}


@app.get("/api/v2/decisions/accuracy")
async def get_decision_accuracy(sprint: str = ""):
    result = skill_router.error_guard.get_sprint_accuracy(sprint)
    return {"success": True, "data": result}


class VerifyDecisionRequest(BaseModel):
    was_correct: bool
    effort_wasted_hours: float = 0


@app.get("/api/v2/decisions/unverified")
async def get_unverified_decisions():
    decisions = skill_router.error_guard.get_unverified_decisions()
    return {"success": True, "data": decisions}


@app.post("/api/v2/decisions/{decision_id}/verify")
async def verify_decision(decision_id: int, req: VerifyDecisionRequest):
    skill_router.error_guard.verify_decision(
        decision_id=decision_id,
        was_correct=req.was_correct,
        wasted_hours=req.effort_wasted_hours,
    )
    return {"success": True, "data": {"id": decision_id}}


# ========== 能力中心 API ==========

class CapabilityInvokeBody(BaseModel):
    """能力调用请求体"""
    input: dict = {}
    params: Optional[dict] = None
    timeout_ms: int = 30000
    caller: str = ""


@app.get("/api/v1/capabilities")
def list_capabilities():
    """获取能力列表"""
    global capability_registry
    if not capability_registry:
        return {"success": False, "error": "能力中心未初始化"}
    try:
        caps = capability_registry.list()
        data = []
        for c in caps:
            data.append({
                "id": c.id,
                "name": c.name,
                "display_name": c.display_name,
                "capability_type": c.capability_type,
                "version": c.version,
                "description": c.description,
                "deploy_type": c.deploy_type,
                "endpoint_url": c.endpoint_url,
                "status": c.status,
                "model_name": c.model_name,
                "model_version": c.model_version,
                "owner": c.owner,
                "last_health_check_at": c.last_health_check_at,
                "consecutive_failures": c.consecutive_failures,
                "created_at": c.created_at,
                "updated_at": c.updated_at,
            })
        return {"success": True, "data": data}
    except Exception as e:
        logger.exception("list_capabilities 失败")
        return {"success": False, "error": str(e)}


# 注意：calls 和 stats 路由必须定义在 {name} 之前，避免被 {name} 捕获


@app.get("/api/v1/capabilities/calls")
def list_capability_calls(capability_name: str = "", limit: int = 50, offset: int = 0):
    """获取能力调用记录"""
    global capability_registry
    if not capability_registry:
        return {"success": False, "error": "能力中心未初始化"}
    try:
        store = capability_registry.get_store()
        calls = store.list_calls(
            capability_name=capability_name or None,
            limit=limit,
            offset=offset,
        )
        total = store.count_calls(capability_name=capability_name or None)
        return {
            "success": True,
            "data": {
                "total": total,
                "calls": [
                    {
                        "id": c.id,
                        "capability_id": c.capability_id,
                        "capability_name": c.capability_name,
                        "capability_type": c.capability_type,
                        "status_code": c.status_code,
                        "error_message": c.error_message,
                        "duration_ms": c.duration_ms,
                        "input_size": c.input_size,
                        "output_size": c.output_size,
                        "cost": c.cost,
                        "caller": c.caller,
                        "source": c.source,
                        "created_at": c.created_at,
                    }
                    for c in calls
                ],
            },
        }
    except Exception as e:
        logger.exception("list_capability_calls 失败")
        return {"success": False, "error": str(e)}


@app.get("/api/v1/capabilities/stats")
def get_capability_stats():
    """获取能力中心统计"""
    global capability_registry
    if not capability_registry:
        return {"success": False, "error": "能力中心未初始化"}
    try:
        store = capability_registry.get_store()
        stats = store.get_stats()
        return {"success": True, "data": stats.model_dump()}
    except Exception as e:
        logger.exception("get_capability_stats 失败")
        return {"success": False, "error": str(e)}


@app.get("/api/v1/capabilities/{name}")
def get_capability(name: str):
    """获取能力详情"""
    global capability_registry
    if not capability_registry:
        return {"success": False, "error": "能力中心未初始化"}
    try:
        cap = capability_registry.get(name)
        if not cap:
            return {"success": False, "error": f"能力 '{name}' 不存在"}
        return {"success": True, "data": {
            "id": cap.id,
            "name": cap.name,
            "display_name": cap.display_name,
            "capability_type": cap.capability_type,
            "version": cap.version,
            "description": cap.description,
            "deploy_type": cap.deploy_type,
            "endpoint_url": cap.endpoint_url,
            "health_check_url": cap.health_check_url,
            "health_check_interval": cap.health_check_interval,
            "resource_requirements": cap.resource_requirements,
            "status": cap.status,
            "last_health_check_at": cap.last_health_check_at,
            "consecutive_failures": cap.consecutive_failures,
            "model_name": cap.model_name,
            "model_version": cap.model_version,
            "owner": cap.owner,
            "docs_url": cap.docs_url,
            "created_at": cap.created_at,
            "updated_at": cap.updated_at,
        }}
    except Exception as e:
        logger.exception("get_capability 失败")
        return {"success": False, "error": str(e)}


@app.post("/api/v1/capabilities/{name}/invoke")
def invoke_capability(name: str, req: CapabilityInvokeBody):
    """调用能力"""
    global capability_router
    if not capability_router:
        return {"success": False, "error": "能力中心未初始化"}
    try:
        from backend.capability.models import CapabilityInvokeRequest
        invoke_req = CapabilityInvokeRequest(
            input=req.input,
            params=req.params,
            timeout_ms=req.timeout_ms,
            caller=req.caller,
        )
        result = capability_router.invoke(name, invoke_req)
        return {
            "success": result.success,
            "data": result.data.model_dump() if result.data else None,
            "error": result.error,
        }
    except Exception as e:
        logger.exception("invoke_capability 失败")
        return {"success": False, "error": str(e)}


@app.get("/api/v1/capabilities/{name}/health")
def get_capability_health(name: str):
    """获取能力健康状态"""
    global capability_registry
    if not capability_registry:
        return {"success": False, "error": "能力中心未初始化"}
    try:
        cap = capability_registry.get(name)
        if not cap:
            return {"success": False, "error": f"能力 '{name}' 不存在"}
        store = capability_registry.get_store()
        logs = store.get_recent_health_logs(cap.id, limit=10)
        return {"success": True, "data": {
            "status": cap.status,
            "last_health_check_at": cap.last_health_check_at,
            "consecutive_failures": cap.consecutive_failures,
            "recent_logs": [
                {
                    "id": log.id,
                    "status": log.status,
                    "response_time_ms": log.response_time_ms,
                    "error_message": log.error_message,
                    "checked_at": log.checked_at,
                }
                for log in logs
            ],
        }}
    except Exception as e:
        logger.exception("get_capability_health 失败")
        return {"success": False, "error": str(e)}


# ========== 前端静态文件托管 ==========

if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="frontend-assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404)
        return FileResponse(str(FRONTEND_DIST / "index.html"), media_type="text/html")
