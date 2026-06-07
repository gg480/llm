"""部署适配器

支持三种部署方式：
- docker: Docker 容器化部署管理
- process: 本地进程管理
- remote_api: 远程 API 代理
"""

from .docker import DockerManager
from .process import ProcessManager
from .remote import RemoteProxy

__all__ = ["DockerManager", "ProcessManager", "RemoteProxy"]
