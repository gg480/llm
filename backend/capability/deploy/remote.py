"""远程 API 代理

发送 HTTP 请求到能力后端服务。
使用 httpx 实现异步 HTTP 调用。
"""

import json
import logging
from typing import Any, Optional

import httpx

logger = logging.getLogger("llm-router.capability.deploy.remote")


class RemoteProxy:
    """远程 API 代理

    负责与远程能力后端通信：
    - call: 发送 HTTP POST 请求调用能力
    - health_check: 发送 HTTP GET 请求检查健康状态
    """

    def __init__(self, default_timeout_ms: int = 30000):
        self._default_timeout_ms = default_timeout_ms

    def call(self, endpoint_url: str, input: dict,
             timeout_ms: Optional[int] = None) -> dict:
        """调用远程能力后端

        Args:
            endpoint_url: 能力后端端点 URL
            input: 请求数据（字典格式）
            timeout_ms: 超时时间（毫秒）

        Returns:
            响应数据，包含 status_code, body, error 等字段

        Raises:
            httpx.TimeoutException: 超时
            httpx.RequestError: 网络错误
        """
        timeout = (timeout_ms or self._default_timeout_ms) / 1000.0

        try:
            with httpx.Client(timeout=httpx.Timeout(timeout)) as client:
                response = client.post(
                    endpoint_url,
                    json=input,
                    headers={"Content-Type": "application/json"},
                )
                response.raise_for_status()
                try:
                    body = response.json()
                except json.JSONDecodeError:
                    body = {"raw": response.text}

                return {
                    "status_code": response.status_code,
                    "body": body,
                    "error": "",
                }
        except httpx.TimeoutException as e:
            logger.warning("远程调用超时 %s (timeout=%ss): %s", endpoint_url, timeout, e)
            return {
                "status_code": 408,
                "body": {},
                "error": f"请求超时 ({timeout}s)",
            }
        except httpx.HTTPStatusError as e:
            logger.warning("远程调用 HTTP 错误 %s: %s", endpoint_url, e)
            try:
                error_body = e.response.json()
            except (json.JSONDecodeError, AttributeError):
                error_body = {"raw": str(e)}
            return {
                "status_code": e.response.status_code,
                "body": error_body,
                "error": f"HTTP {e.response.status_code}: {e.response.reason_phrase}",
            }
        except httpx.RequestError as e:
            logger.warning("远程调用失败 %s: %s", endpoint_url, e)
            return {
                "status_code": 503,
                "body": {},
                "error": f"连接失败: {str(e)}",
            }

    def health_check(self, url: str, timeout_ms: int = 10000) -> dict:
        """健康检查

        Args:
            url: 健康检查端点 URL
            timeout_ms: 超时时间（毫秒）

        Returns:
            健康检查结果，包含 success, detail, error 等字段
        """
        timeout = timeout_ms / 1000.0

        try:
            with httpx.Client(timeout=httpx.Timeout(timeout)) as client:
                response = client.get(url)
                if response.status_code < 500:
                    try:
                        body = response.json()
                    except json.JSONDecodeError:
                        body = {"raw": response.text}

                    return {
                        "success": True,
                        "status_code": response.status_code,
                        "detail": body,
                        "error": "",
                    }

                return {
                    "success": False,
                    "status_code": response.status_code,
                    "detail": {},
                    "error": f"HTTP {response.status_code}",
                }
        except httpx.TimeoutException:
            return {
                "success": False,
                "status_code": 408,
                "detail": {},
                "error": "健康检查超时",
            }
        except httpx.RequestError as e:
            return {
                "success": False,
                "status_code": 503,
                "detail": {},
                "error": f"连接失败: {str(e)}",
            }
