"""SOP 自动触发引擎

根据 task_id 或 intent_label 自动匹配 SOP 模板并触发创建。
由配置控制启用/禁用，默认关闭以避免意外创建。

Public API:
    - AutoTrigger: 自动触发引擎
"""
import logging

from .engine import SOPEngine
from .schema import SOPDefinition

logger = logging.getLogger("llm-router.sop.auto_trigger")

# 默认 task_id → template 映射规则
_DEFAULT_RULES: list[dict] = [
    {"task_id": "deep-thinking", "template": "new-feature"},
    {"task_id": "code-generation", "template": "new-feature"},
]


class AutoTrigger:
    """SOP 自动触发引擎

    根据 task_id 或 intent_label 自动匹配 SOP 模板。
    由配置控制启用/禁用。

    Attributes:
        enabled: 是否启用自动触发
        rules: task_id/intent_label → template 的映射规则列表
    """

    def __init__(self, rules: list[dict] = None, enabled: bool = False):
        self.enabled = enabled
        self.rules = list(_DEFAULT_RULES) if rules is None else rules

    def should_trigger(self, task_id: str, intent_label: str = "") -> bool:
        """判断是否应该触发 SOP 创建

        优先级：task_id 精确匹配 > intent_label 精确匹配 > 不触发

        Args:
            task_id: 当前请求的任务 ID
            intent_label: （可选）意图增强后识别的意图标签

        Returns:
            True 表示应触发 SOP 创建，False 表示不应触发
        """
        if not self.enabled:
            return False
        if not task_id and not intent_label:
            return False
        return self.match_template(task_id, intent_label) is not None

    def match_template(self, task_id: str, intent_label: str = "") -> str:
        """匹配对应的模板文件名

        匹配顺序：
        1. task_id 精确匹配 rules 中的 task_id → 返回对应模板名
        2. intent_label 精确匹配 rules 中的 task_id → 返回对应模板名
        3. 都没匹配 → 返回 None（不触发）

        Args:
            task_id: 当前请求的任务 ID
            intent_label: （可选）意图增强后识别的意图标签

        Returns:
            模板文件名（如 "new-feature"），或 None 表示不匹配
        """
        # 优先级 1: task_id 精确匹配
        for rule in self.rules:
            if rule.get("task_id") == task_id:
                return rule.get("template")

        # 优先级 2: intent_label 精确匹配（视为 task_id）
        if intent_label:
            for rule in self.rules:
                if rule.get("task_id") == intent_label:
                    return rule.get("template")

        # 都没匹配
        return None

    async def try_trigger(
        self,
        task_id: str,
        intent_label: str,
        sop_engine: SOPEngine,
    ) -> dict | None:
        """尝试自动触发 SOP 创建

        在 should_trigger 返回 True 时，自动创建 SOP 实例。
        所有异常被捕获并记录日志，不阻塞主流程。

        Args:
            task_id: 当前请求的任务 ID
            intent_label: 意图增强后识别的意图标签
            sop_engine: SOPEngine 实例，用于创建 SOP

        Returns:
            {"sop_id": str, "template": str} 或 None（未触发或失败时）
        """
        if not self.enabled or not sop_engine:
            return None

        template = self.match_template(task_id, intent_label)
        if not template:
            return None

        try:
            sop_def: SOPDefinition = sop_engine.load(template)
            state = sop_engine.create(sop_def)
            logger.info(
                "SOP 自动触发成功: template=%s sop_id=%s (task_id=%s, intent_label=%s)",
                template, state.sop_id, task_id, intent_label,
            )
            return {"sop_id": state.sop_id, "template": template}
        except Exception as e:
            logger.error(
                "SOP 自动触发失败: template=%s (task_id=%s, intent_label=%s): %s",
                template, task_id, intent_label, e,
            )
            return None
