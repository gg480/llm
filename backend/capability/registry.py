"""能力注册表管理

支持从 config.yaml 静态注册和运行时动态注册。
"""

import json
import logging
from typing import Any, Optional

import yaml

from .models import CapabilityDef
from .store import CapabilityStore

logger = logging.getLogger("llm-router.capability.registry")


def _load_config(config_path: str) -> dict:
    """加载 config.yaml 中的 capability 配置节"""
    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)
    return config.get("capability", {})


class CapabilityRegistry:
    """能力注册表

    管理能力的注册、注销、查询和状态更新。
    初始状态从 config.yaml 加载，运行时支持动态注册。
    """

    def __init__(self, store: Optional[CapabilityStore] = None):
        self._store = store or CapabilityStore()
        self._runtime: dict[str, CapabilityDef] = {}  # name -> CapabilityDef 运行时缓存

    # ========== 加载配置 ==========

    def load_from_config(self, config_path: str) -> int:
        """从 config.yaml 加载能力定义，返回注册数量"""
        try:
            cfg = _load_config(config_path)
            if not cfg.get("enabled", False):
                logger.info("能力中心未启用，跳过配置加载")
                return 0

            cap_list = cfg.get("capabilities", [])
            count = 0
            for item in cap_list:
                try:
                    cap = CapabilityDef(
                        name=item["name"],
                        display_name=item.get("display_name", item["name"]),
                        capability_type=item.get("type", item.get("capability_type", "general")),
                        version=item.get("version", "1.0.0"),
                        description=item.get("description", ""),
                        deploy_type=item.get("deploy_type", "remote_api"),
                        endpoint_url=item.get("endpoint_url", ""),
                        health_check_url=item.get("health_check_url", ""),
                        health_check_interval=item.get("health_check_interval", 30),
                        resource_requirements=item.get("resource_requirements", {}),
                        deploy_config=item.get("deploy_config", {}),
                        model_name=item.get("model_name", ""),
                        model_version=item.get("model_version", ""),
                        owner=item.get("owner", ""),
                        docs_url=item.get("docs_url", ""),
                    )
                    self.register(cap)
                    count += 1
                except Exception as e:
                    logger.warning("加载能力 '%s' 失败: %s", item.get("name", "?"), e)
            logger.info("从配置加载了 %d 个能力", count)
            return count
        except Exception as e:
            logger.error("加载能力配置失败: %s", e)
            return 0

    # ========== 注册管理 ==========

    def register(self, cap: CapabilityDef) -> CapabilityDef:
        """注册一个能力

        先写入数据库持久化，再更新运行时缓存。
        如果能力已存在则更新。
        """
        cap = self._store.upsert_capability(cap)
        self._runtime[cap.name] = cap
        logger.info("能力已注册: %s (%s, %s)", cap.name, cap.capability_type, cap.status)
        return cap

    def unregister(self, name: str) -> bool:
        """注销一个能力"""
        deleted = self._store.delete_capability(name)
        if deleted and name in self._runtime:
            del self._runtime[name]
            logger.info("能力已注销: %s", name)
        return deleted

    def get(self, name: str) -> Optional[CapabilityDef]:
        """获取能力详情（优先从运行时缓存，其次数据库）"""
        cap = self._runtime.get(name)
        if cap:
            return cap
        cap = self._store.get_capability(name)
        if cap:
            self._runtime[name] = cap
        return cap

    def list(self) -> list[CapabilityDef]:
        """列出所有能力"""
        caps = self._store.list_capabilities()
        # 同步运行时缓存
        for cap in caps:
            self._runtime[cap.name] = cap
        return caps

    def update_status(self, name: str, status: str) -> Optional[CapabilityDef]:
        """更新能力状态"""
        if status not in ("online", "offline", "degraded", "error"):
            raise ValueError(f"无效状态: {status}，允许: online/offline/degraded/error")
        cap = self._store.update_capability(name, status=status)
        if cap:
            self._runtime[name] = cap
        return cap

    def update_health_check(self, name: str, last_check_at: str,
                            consecutive_failures: int) -> Optional[CapabilityDef]:
        """更新健康检查信息"""
        cap = self._store.update_capability(
            name,
            last_health_check_at=last_check_at,
            consecutive_failures=consecutive_failures,
        )
        if cap:
            self._runtime[name] = cap
        return cap

    def get_store(self) -> CapabilityStore:
        """获取持久化存储实例"""
        return self._store

    def count(self) -> int:
        """快速返回能力总数"""
        return len(self._runtime) or len(self._store.list_capabilities())
