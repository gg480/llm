"""Headroom 配置模块

从 config.yaml 加载 headroom 配置节，提供类型安全的配置访问。
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class HeadroomCompressConfig:
    """压缩策略配置"""
    min_tokens: int = 500               # <500 token 不压缩（小 prompt 无收益）
    max_ratio: float = 0.5              # 最大压缩比（保留至少 50%，防止过度压缩）
    skip_roles: list[str] = field(default_factory=lambda: ["system"])  # 不压缩的角色
    skip_if_tools: bool = True          # 有工具调用时不压缩（避免破坏 tool 格式）
    keep_latest_rounds: int = 2         # 保留最新 N 轮对话不压缩（保护近期上下文）


@dataclass
class HeadroomConfig:
    """Headroom 完整配置"""
    enabled: bool = False               # 默认关闭，按需开启
    mode: str = "library"               # proxy | library（推荐 library）
    compress: HeadroomCompressConfig = field(default_factory=HeadroomCompressConfig)

    @classmethod
    def from_dict(cls, data: Optional[dict]) -> "HeadroomConfig":
        """从字典加载配置（从 config.yaml 解析后传入）"""
        if not data:
            return cls(enabled=False)

        compress_data = data.get("compress", {})

        return cls(
            enabled=data.get("enabled", False),
            mode=data.get("mode", "library"),
            compress=HeadroomCompressConfig(
                min_tokens=compress_data.get("min_tokens", 500),
                max_ratio=compress_data.get("max_ratio", 0.5),
                skip_roles=compress_data.get("skip_roles", ["system"]),
                skip_if_tools=compress_data.get("skip_if_tools", True),
                keep_latest_rounds=compress_data.get("keep_latest_rounds", 2),
            ),
        )
