"""能力路由器

统一调用入口，负责协议转换和后端调用。
"""

import json
import logging
import time
from typing import Any, Optional

from .models import (
    CapabilityCall,
    CapabilityDef,
    CapabilityInvokeData,
    CapabilityInvokeRequest,
    CapabilityInvokeResponse,
)
from .store import CapabilityStore
from .deploy.remote import RemoteProxy

logger = logging.getLogger("llm-router.capability.router")


class CapabilityRouter:
    """能力路由器

    统一调用入口：
    Step 1: 验证能力存在且在线
    Step 2: 构造能力后端请求（协议转换）
    Step 3: 调用后端
    Step 4: 记录到 scribe（如果可用）
    Step 5: 记录调用日志到 capability_calls
    Step 6: 返回统一格式响应
    """

    def __init__(self, registry, store: Optional[CapabilityStore] = None):
        self._registry = registry
        self._store = store or CapabilityStore()
        self._remote = RemoteProxy()

    def invoke(self, name: str, req: CapabilityInvokeRequest) -> CapabilityInvokeResponse:
        """统一调用能力

        Args:
            name: 能力名称
            req: 调用请求

        Returns:
            统一格式响应
        """
        start_time = time.time()

        # Step 1: 验证能力存在且在线
        cap = self._registry.get(name)
        if not cap:
            return self._error_response("capability_not_found", f"能力 '{name}' 不存在")

        if cap.status not in ("online", "degraded"):
            return self._error_response(
                "capability_unavailable",
                f"能力 '{name}' 当前状态为 {cap.status}，不可用",
            )

        # Step 2: 构造后端请求（协议转换）
        try:
            payload = self._build_payload(cap, req)
        except Exception as e:
            return self._error_response("build_payload_error", f"构造请求失败: {str(e)}")

        # Step 3: 调用后端
        timeout_ms = req.timeout_ms or 30000
        try:
            response_data = self._remote.call(
                endpoint_url=cap.endpoint_url,
                input=payload,
                timeout_ms=timeout_ms,
            )
            status_code = response_data.get("status_code", 200)
            response_body = response_data.get("body", {})
            error_message = response_data.get("error", "")
        except Exception as e:
            status_code = 500
            response_body = {}
            error_message = str(e)

        duration_ms = int((time.time() - start_time) * 1000)
        input_size = len(json.dumps(payload, ensure_ascii=False))
        output_size = len(json.dumps(response_body, ensure_ascii=False))

        # Step 4: 记录到 scribe（如果可用）
        scribe_case_id = None
        try:
            scribe_case_id = self._record_to_scribe(cap, req, response_body, error_message)
        except Exception:
            logger.debug("记录到 scribe 失败（不阻塞）", exc_info=True)

        # Step 5: 记录调用日志
        try:
            call = CapabilityCall(
                capability_id=cap.id,
                capability_name=cap.name,
                capability_type=cap.capability_type,
                request_body=json.dumps(payload, ensure_ascii=False),
                response_body=json.dumps(response_body, ensure_ascii=False),
                status_code=status_code,
                error_message=error_message,
                duration_ms=duration_ms,
                input_size=input_size,
                output_size=output_size,
                cost=self._estimate_cost(input_size, output_size),
                caller=req.caller,
                source="api",
                scribe_case_id=scribe_case_id,
            )
            call_id = self._store.record_call(call)
        except Exception:
            logger.exception("记录调用日志失败（不阻塞）")
            call_id = 0

        # Step 6: 返回统一格式响应
        if error_message:
            return self._error_response(
                "invocation_error",
                error_message,
                meta={
                    "capability_id": cap.id,
                    "capability_name": cap.name,
                    "capability_type": cap.capability_type,
                    "duration_ms": duration_ms,
                    "input_size": input_size,
                    "output_size": output_size,
                    "cost": 0.0,
                    "call_id": call_id,
                },
            )

        return CapabilityInvokeResponse(
            success=True,
            data=CapabilityInvokeData(
                result=response_body,
                meta={
                    "capability_id": cap.id,
                    "capability_name": cap.name,
                    "capability_type": cap.capability_type,
                    "duration_ms": duration_ms,
                    "input_size": input_size,
                    "output_size": output_size,
                    "cost": 0.0,
                    "call_id": call_id,
                },
            ),
        )

    def _build_payload(self, cap: CapabilityDef, req: CapabilityInvokeRequest) -> dict:
        """协议转换：将统一输入格式转换为后端实际格式

        默认透传 input 和 params，子类可覆盖此方法实现特定协议的转换。
        """
        payload = dict(req.input)
        if req.params:
            payload["params"] = req.params
        return payload

    def _record_to_scribe(self, cap: CapabilityDef, req: CapabilityInvokeRequest,
                          response_body: dict, error_message: str) -> Optional[int]:
        """记录到 scribe 案例库，返回 case_id"""
        try:
            from ..scribe.interfaces import CaseRecord
            from ..scribe.router import SkillRouter

            # 尝试获取全局 skill_router
            from ..api.server import skill_router

            if not skill_router:
                return None

            case = CaseRecord(
                intent=f"capability:{cap.capability_type}",
                user_input=json.dumps(req.input, ensure_ascii=False)[:500],
                response_content=json.dumps(response_body, ensure_ascii=False)[:500] or error_message[:500],
                provider="capability-hub",
                model=f"{cap.model_name}/{cap.model_version}" if cap.model_name else cap.name,
                input_tokens=0,
                output_tokens=0,
                cost=0.0,
                latency_ms=0,
                quality_score=0.0,
                tags=["capability-hub", cap.name, cap.capability_type],
                source="capability-hub",
            )
            return skill_router.collector.record(case)
        except Exception:
            logger.debug("scribe 记录失败（不阻塞）", exc_info=True)
            return None

    def _estimate_cost(self, input_size: int, output_size: int) -> float:
        """估算调用成本（当前版本固定返回0，未来可按能力类型定价）"""
        return 0.0

    def _error_response(self, code: str, message: str, meta: Optional[dict] = None) -> CapabilityInvokeResponse:
        """构造错误响应"""
        return CapabilityInvokeResponse(
            success=False,
            error={"code": code, "message": message},
            data=CapabilityInvokeData(result={}, meta=meta or {}) if meta else None,
        )
