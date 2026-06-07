"""SOP 执行引擎 — 管理 SOP 的生命周期

职责：
1. 从 YAML 加载 SOP 定义
2. 初始化 SOP 执行状态并持久化到 ~/.llm-router/sop-state/
3. 推进步骤执行、标记阻塞、查询进度
"""
import json
import logging
import os
import uuid
from pathlib import Path
from typing import Optional

import yaml

from .schema import SOPDefinition, SOPStep, SOPState, StepStatus

logger = logging.getLogger("llm-router.sop")

# SOP 状态存储目录
SOP_STATE_DIR = os.path.expanduser("~/.llm-router/sop-state")


class SOPEngine:
    """SOP 执行引擎

    单例模式，管理所有 SOP 实例的加载、创建、推进和状态查询。
    """

    def __init__(self, state_dir: str = SOP_STATE_DIR):
        self.state_dir = state_dir
        Path(self.state_dir).mkdir(parents=True, exist_ok=True)
        self._template_dir = Path(__file__).resolve().parent / "templates"

    def load(self, path: str) -> SOPDefinition:
        """从 YAML 文件加载 SOP 定义"""
        yaml_path = Path(path)
        if not yaml_path.exists():
            # 尝试从模板目录加载
            yaml_path = self._template_dir / f"{path}.yaml"
            if not yaml_path.exists():
                # 再尝试直接作为模板名称
                yaml_path = self._template_dir / path
                if not yaml_path.exists():
                    raise FileNotFoundError(f"SOP 文件未找到: {path}")

        with open(yaml_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)

        steps = []
        for s_data in data.get("steps", []):
            step = SOPStep(
                name=s_data.get("name", ""),
                id=s_data.get("id", s_data.get("name", "").lower().replace(" ", "-")),
                agent=s_data.get("agent", "assistant"),
                depends_on=s_data.get("depends_on", []),
                description=s_data.get("description", ""),
            )
            steps.append(step)

        return SOPDefinition(
            name=data.get("name", ""),
            steps=steps,
            description=data.get("description", ""),
        )

    def create(self, sop_def: SOPDefinition) -> SOPState:
        """创建新的 SOP 执行实例

        初始化状态并持久化到磁盘。
        """
        sop_id = sop_def.name.lower().replace(" ", "-") + "-" + uuid.uuid4().hex[:8]
        step_statuses = {step.id: StepStatus.PENDING for step in sop_def.steps}
        # 第一个步骤标记为 IN_PROGRESS
        if sop_def.steps:
            step_statuses[sop_def.steps[0].id] = StepStatus.IN_PROGRESS

        state = SOPState(
            sop_id=sop_id,
            definition=sop_def,
            current_step_index=0,
            step_statuses=step_statuses,
        )
        self._save_state(state)
        logger.info("创建 SOP 实例: %s (%s)", sop_id, sop_def.name)
        return state

    async def create_from_gateway(self, project: str, task: str) -> SOPState:
        """调决策网关获取阶段信息 → 加载对应 SOP 模板 → 创建实例

        1. 用 httpx 调 http://localhost:8765/api/decide 传 {project, task}
        2. 从返回的 decision_card.phase.id 获取阶段号
        3. 根据阶段号选择模板

        Phase 映射:
            - 0-1: research.yaml（调研任务）
            - 2-4: new-feature.yaml（新功能开发）
            - 5+:  refactor.yaml（重构任务）
        """
        import httpx

        gateway_url = "http://localhost:8765/api/decide"
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(
                    gateway_url,
                    json={"project": project, "task": task},
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.TimeoutException:
            logger.error("决策网关超时 (%s): project=%s task=%s", gateway_url, project, task)
            raise
        except httpx.HTTPStatusError as e:
            logger.error("决策网关返回错误状态 %s: %s", e.response.status_code, e.response.text)
            raise
        except httpx.RequestError as e:
            logger.error("决策网关连接失败 (%s): %s", gateway_url, e)
            raise

        # 从 decision_card.phase.id 获取阶段号
        decision_card = data.get("decision_card", {})
        phase = decision_card.get("phase", {})
        phase_id = phase.get("id", 0)

        # 根据阶段号选择模板
        if phase_id == 0:
            template_name = "design-research"
        elif phase_id == 1:
            template_name = "research"
        elif 2 <= phase_id <= 4:
            template_name = "new-feature"
        else:  # phase_id >= 5
            template_name = "refactor"

        logger.info(
            "决策网关返回阶段 %s → 选择模板 %s (project=%s task=%s)",
            phase_id, template_name, project, task,
        )
        sop_def = self.load(template_name)
        return self.create(sop_def)

    async def recommend_next(self, project: str, task: str) -> dict:
        """调决策网关获取推荐，返回建议但不自动创建 SOP

        返回结构:
            {
                "recommendation": {"phase": int, "cycle": str, "risk_level": str},
                "recommended_sop": {"name": str, "steps_count": int, "steps": [...]},
                "recommended_agents": [{"name": str, "activation_prompt": str}],
                "recommended_skills": [{"name": str, "priority": str}],
                "note": str  # 人工确认提示
            }

        决策网关不可用时降级返回空推荐。
        """
        import httpx

        gateway_url = "http://localhost:8765/api/decide"
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(
                    gateway_url,
                    json={"project": project, "task": task},
                )
                resp.raise_for_status()
                data = resp.json()
        except (httpx.TimeoutException, httpx.HTTPStatusError, httpx.RequestError) as e:
            logger.warning("决策网关不可用 (%s): %s", gateway_url, e)
            # 降级返回空推荐
            return {
                "recommendation": {"phase": 0, "cycle": "unknown", "risk_level": "unknown"},
                "recommended_sop": {"name": "", "steps_count": 0, "steps": []},
                "recommended_agents": [],
                "recommended_skills": [],
                "note": f"决策网关不可用，无法获取推荐 ({type(e).__name__})",
            }

        # 解析决策卡
        decision_card = data.get("decision_card", {})
        phase = decision_card.get("phase", {})
        phase_id = phase.get("id", 0)
        cycle = phase.get("cycle", "unknown")
        risk_level = decision_card.get("risk_level", "medium")

        # 根据阶段号选择推荐模板
        if phase_id == 0:
            template_name = "design-research"
            template_label = "设计研讨 SOP"
        elif phase_id == 1:
            template_name = "research"
            template_label = "调研任务 SOP"
        elif 2 <= phase_id <= 4:
            template_name = "new-feature"
            template_label = "新功能开发 SOP"
        else:  # phase_id >= 5
            template_name = "refactor"
            template_label = "重构任务 SOP"

        # 加载模板信息（不创建实例）
        recommended_sop = {"name": template_label, "steps_count": 0, "steps": []}
        try:
            sop_def = self.load(template_name)
            recommended_sop["steps_count"] = len(sop_def.steps)
            recommended_sop["steps"] = [
                {
                    "id": step.id,
                    "name": step.name,
                    "agent": step.agent,
                    "description": step.description,
                }
                for step in sop_def.steps
            ]
        except FileNotFoundError:
            logger.warning("模板 %s 未找到，跳过加载", template_name)

        # 解析推荐 Agent 和 Skill
        recommended_agents = [
            {"name": a.get("name", ""), "activation_prompt": a.get("activation_prompt", "")}
            for a in data.get("recommended_agents", [])
        ]
        recommended_skills = [
            {"name": s.get("name", ""), "priority": s.get("priority", "medium")}
            for s in data.get("recommended_skills", [])
        ]

        return {
            "recommendation": {
                "phase": phase_id,
                "cycle": cycle,
                "risk_level": risk_level,
            },
            "recommended_sop": recommended_sop,
            "recommended_agents": recommended_agents,
            "recommended_skills": recommended_skills,
            "note": f"决策网关建议阶段 {phase_id}（{cycle}），推荐 {template_label}。请人工确认后执行 `sop start {template_name}`。",
        }

    def list(self) -> list[dict]:
        """列出所有 SOP 运行实例"""
        states = []
        state_dir = Path(self.state_dir)
        if not state_dir.exists():
            return states
        for f in sorted(state_dir.glob("*.json"), reverse=True):
            try:
                with open(f, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                states.append({
                    "sop_id": data.get("sop_id", ""),
                    "name": data.get("definition", {}).get("name", ""),
                    "progress": data.get("progress_percentage", 0),
                    "current_step": data.get("current_step_index", 0),
                    "total_steps": len(data.get("definition", {}).get("steps", [])),
                })
            except Exception as e:
                logger.warning("读取 SOP 状态文件失败 %s: %s", f, e)
        return states

    def get_current_step(self, state: SOPState) -> Optional[SOPStep]:
        """获取当前步骤"""
        return state.get_current_step()

    def advance(self, state: SOPState, step_id: str, force: bool = False) -> SOPState:
        """推进到下一步

        如果步骤处于 REQUIREMENT_VERIFY 状态，必须先走 verify() 路径才能 advance。
        如果步骤处于 IN_PROGRESS 且 force=False，自动标记为 REQUIREMENT_VERIFY 暂停。
        force=True 时跳过验证直接完成。
        """
        if step_id not in state.step_statuses:
            raise ValueError(f"步骤 {step_id} 不存在")

        current_status = state.step_statuses.get(step_id)

        # 处于 REQUIREMENT_VERIFY 状态 → 不允许直接推进
        if current_status == StepStatus.REQUIREMENT_VERIFY and not force:
            raise ValueError(
                f"步骤 {step_id} 处于 REQUIREMENT_VERIFY 状态，"
                f"请先调用 verify() 确认通过后再推进"
            )

        # 处于 IN_PROGRESS 状态 → 自动进入 REQUIREMENT_VERIFY 暂停态
        if current_status == StepStatus.IN_PROGRESS and not force:
            state.step_statuses[step_id] = StepStatus.REQUIREMENT_VERIFY
            self._save_state(state)
            logger.info(
                "步骤进入验证暂停态: %s (%s)", step_id,
                next((s.name for s in state.definition.steps if s.id == step_id), ""),
            )
            return state

        # 标记当前步骤为 COMPLETED
        state.step_statuses[step_id] = StepStatus.COMPLETED

        # 检查所有依赖是否完成，推进到下一个可执行的步骤
        for i, step in enumerate(state.definition.steps):
            if state.step_statuses.get(step.id) == StepStatus.COMPLETED:
                continue
            if state.step_statuses.get(step.id) == StepStatus.BLOCKED:
                continue

            # 检查依赖是否都完成了
            deps_met = all(
                state.step_statuses.get(dep) == StepStatus.COMPLETED
                for dep in step.depends_on
            )
            if deps_met:
                state.current_step_index = i
                state.step_statuses[step.id] = StepStatus.IN_PROGRESS
                self._save_state(state)
                logger.info("推进到步骤: %s (%s)", step.id, step.name)
                return state

        # 所有步骤都已完成
        state.current_step_index = len(state.definition.steps)
        self._save_state(state)
        logger.info("SOP 全部完成: %s", state.sop_id)
        return state

    def block(self, state: SOPState, step_id: str, reason: str) -> SOPState:
        """标记步骤为阻塞状态"""
        if step_id not in state.step_statuses:
            raise ValueError(f"步骤 {step_id} 不存在")

        state.step_statuses[step_id] = StepStatus.BLOCKED
        state.block_reasons[step_id] = reason
        self._save_state(state)
        logger.warning("步骤阻塞: %s - %s", step_id, reason)
        return state

    def verify_step(self, state: SOPState, step_id: str, passed: bool, reason: str = "") -> SOPState:
        """验证一个处于 REQUIREMENT_VERIFY 状态的步骤

        - passed=True: 步骤标记为 COMPLETED，推进到下一步
        - passed=False: 步骤标记为 BLOCKED，记录偏离原因
        """
        if step_id not in state.step_statuses:
            raise ValueError(f"步骤 {step_id} 不存在")

        if state.step_statuses.get(step_id) != StepStatus.REQUIREMENT_VERIFY:
            raise ValueError(
                f"步骤 {step_id} 当前状态为 {state.step_statuses.get(step_id)}，"
                f"只有 REQUIREMENT_VERIFY 状态的步骤才能验证"
            )

        if passed:
            # 验证通过 → 标记为 COMPLETED，推进到下一步
            return self.advance(state, step_id, force=True)
        else:
            # 验证不通过 → 标记为 BLOCKED
            state.step_statuses[step_id] = StepStatus.BLOCKED
            state.block_reasons[step_id] = reason or "中程验证未通过"
            self._save_state(state)
            logger.warning("中程验证未通过: %s - %s", step_id, reason)
            return state

    def get_status(self, state: SOPState) -> dict:
        """获取 SOP 执行状态摘要"""
        return {
            "sop_id": state.sop_id,
            "name": state.definition.name,
            "description": state.definition.description,
            "current_step_index": state.current_step_index,
            "total_steps": len(state.definition.steps),
            "progress_percentage": state.progress_percentage,
            "current_step": (
                {
                    "id": state.get_current_step().id,
                    "name": state.get_current_step().name,
                    "agent": state.get_current_step().agent,
                }
                if state.get_current_step()
                else None
            ),
            "step_statuses": {
                sid: s.value for sid, s in state.step_statuses.items()
            },
            "blocked_items": [
                {"step_id": sid, "reason": reason}
                for sid, reason in state.block_reasons.items()
            ],
        }

    def load_state(self, sop_id: str) -> Optional[SOPState]:
        """从磁盘加载 SOP 状态"""
        state_path = Path(self.state_dir) / f"{sop_id}.json"
        if not state_path.exists():
            return None
        try:
            with open(state_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            steps = [
                SOPStep(**s) for s in data.get("definition", {}).get("steps", [])
            ]
            definition = SOPDefinition(
                name=data.get("definition", {}).get("name", ""),
                steps=steps,
                description=data.get("definition", {}).get("description", ""),
            )

            step_statuses = {
                k: StepStatus(v) for k, v in data.get("step_statuses", {}).items()
            }

            return SOPState(
                sop_id=data.get("sop_id", ""),
                definition=definition,
                current_step_index=data.get("current_step_index", 0),
                step_statuses=step_statuses,
                block_reasons=data.get("block_reasons", {}),
            )
        except Exception as e:
            logger.error("加载 SOP 状态失败 %s: %s", sop_id, e)
            return None

    def _save_state(self, state: SOPState):
        """持久化 SOP 状态到磁盘"""
        state_path = Path(self.state_dir) / f"{state.sop_id}.json"
        data = {
            "sop_id": state.sop_id,
            "progress_percentage": state.progress_percentage,
            "current_step_index": state.current_step_index,
            "step_statuses": {k: v.value for k, v in state.step_statuses.items()},
            "block_reasons": state.block_reasons,
            "definition": {
                "name": state.definition.name,
                "description": state.definition.description,
                "steps": [
                    {
                        "name": s.name,
                        "id": s.id,
                        "agent": s.agent,
                        "depends_on": s.depends_on,
                        "description": s.description,
                    }
                    for s in state.definition.steps
                ],
            },
        }
        with open(state_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
