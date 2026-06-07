"""Docker 部署管理（占位实现）

当前版本返回 NotImplementedError，预留接口供后续实现。
"""

import logging
from typing import Any, Optional

logger = logging.getLogger("llm-router.capability.deploy.docker")


class DockerManager:
    """Docker 容器部署管理

    负责能力后端的 Docker 容器生命周期管理：
    - start: 启动容器
    - stop: 停止容器
    - restart: 重启容器
    - status: 查询容器状态
    """

    def start(self, image: str, name: str, ports: Optional[dict] = None,
              env: Optional[dict] = None, volumes: Optional[dict] = None,
              gpu: bool = False, **kwargs) -> dict:
        """启动 Docker 容器

        Args:
            image: Docker 镜像
            name: 容器名称
            ports: 端口映射 {host_port: container_port}
            env: 环境变量
            volumes: 卷挂载 {host_path: container_path}
            gpu: 是否使用 GPU

        Returns:
            容器信息

        Raises:
            NotImplementedError: 当前版本未实现
        """
        raise NotImplementedError("Docker 部署管理当前版本未实现，请使用 remote_api 部署方式")

    def stop(self, name: str) -> bool:
        """停止容器"""
        raise NotImplementedError("Docker 部署管理当前版本未实现")

    def restart(self, name: str) -> bool:
        """重启容器"""
        raise NotImplementedError("Docker 部署管理当前版本未实现")

    def status(self, name: str) -> dict:
        """查询容器状态"""
        raise NotImplementedError("Docker 部署管理当前版本未实现")
