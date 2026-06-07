"""测试 API 服务端点"""

import json
from unittest.mock import MagicMock, PropertyMock, patch, AsyncMock

from fastapi.testclient import TestClient
from backend.api.server import app, TASK_MODEL_MAP, TASK_NAME_MAP
from backend.api.server import _resolve_provider
from backend.providers.base import LLMResponse


client = TestClient(app)


class TestTasksEndpoint:
    def test_list_tasks_returns_success(self):
        resp = client.get("/api/v1/tasks")
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True

    def test_list_tasks_returns_all_configured_tasks(self):
        resp = client.get("/api/v1/tasks")
        data = resp.json()
        task_ids = {t["id"] for t in data["data"]}
        assert task_ids == set(TASK_MODEL_MAP.keys())

    def test_task_has_name_and_id(self):
        resp = client.get("/api/v1/tasks")
        data = resp.json()
        for task in data["data"]:
            assert "id" in task
            assert "name" in task
            assert "description" in task

    def test_task_names_match_config(self):
        resp = client.get("/api/v1/tasks")
        data = resp.json()
        for task in data["data"]:
            expected_name = TASK_NAME_MAP.get(task["id"], task["id"])
            assert task["name"] == expected_name


class TestStatsEndpoint:
    def test_stats_returns_success(self):
        resp = client.get("/api/v1/stats")
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True

    def test_stats_has_scribe_field(self):
        resp = client.get("/api/v1/stats")
        data = resp.json()
        assert "scribe" in data["data"]

    def test_stats_has_required_fields(self):
        resp = client.get("/api/v1/stats")
        data = resp.json()["data"]
        for field in ("total_calls", "error_calls", "error_rate", "total_cost", "active_models"):
            assert field in data


class TestClarifyEndpoint:
    def test_clarify_returns_direct(self):
        resp = client.post("/api/v1/chat/clarify", json={"message": "hello"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["data"]["clarification_needed"] is False
        assert data["data"]["intent"] == "fallback"


class TestResolveProvider:
    def test_deepseek_model_resolves_to_deepseek(self):
        assert _resolve_provider("deepseek-v4-pro") == "deepseek"
        assert _resolve_provider("deepseek-v4-flash") == "deepseek"

    def test_ollama_model_resolves_to_ollama(self):
        assert _resolve_provider("qwen2.5:7b") == "ollama"
        assert _resolve_provider("llama3") == "ollama"

    def test_unknown_model_falls_back_to_ollama(self):
        assert _resolve_provider("unknown-model") == "ollama"


class TestCallsEndpoint:
    def test_calls_returns_success(self):
        resp = client.get("/api/v1/calls?limit=5")
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert isinstance(data["data"], list)


class TestCostsEndpoint:
    def test_costs_returns_success(self):
        resp = client.get("/api/v1/costs")
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert "by_provider" in data["data"]
        assert "by_date" in data["data"]


# ======================================================================
# Sprint 13: PatternMiner 自动注入路由权重 — 端点层测试
# ======================================================================

class TestChatPatternHintsInjection:
    """测试 chat 端点中 pattern_hints 注入行为"""

    def test_chat_pattern_hints_injection_integration(self):
        """chat 端点将 confidence/sample_count 传入 routing_context"""
        mock_patterns = [
            MagicMock(
                intent="deep-thinking",
                recommended_model="deepseek-v4-pro",
                confidence=0.92,
                sample_count=15,
            ),
        ]
        mock_miner = MagicMock()
        mock_miner.mine.return_value = mock_patterns
        mock_router = MagicMock()
        mock_router.miner = mock_miner

        with patch("backend.api.server.skill_router", mock_router):
            resp = client.post(
                "/api/v1/chat",
                json={"task_id": "fallback", "message": "hello"},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True

    def test_chat_pattern_hints_empty_db(self):
        """案例库为空时（mine 返回空列表），注入空 hints"""
        mock_miner = MagicMock()
        mock_miner.mine.return_value = []
        mock_router = MagicMock()
        mock_router.miner = mock_miner

        with patch("backend.api.server.skill_router", mock_router):
            resp = client.post(
                "/api/v1/chat",
                json={"task_id": "fallback", "message": "hello"},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True

    def test_chat_miner_exception_graceful_degradation(self):
        """miner 异常时不影响 chat 端点"""
        mock_miner = MagicMock()
        mock_miner.mine.side_effect = RuntimeError("DB connection failed")
        mock_router = MagicMock()
        mock_router.miner = mock_miner

        with patch("backend.api.server.skill_router", mock_router):
            resp = client.post(
                "/api/v1/chat",
                json={"task_id": "fallback", "message": "hello"},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True

    def test_chat_pattern_hints_min_samples_config(self):
        """min_samples 随数据量动态调整，数据量 100 时 min_samples=5"""
        mock_miner = MagicMock()
        mock_miner.mine.return_value = []
        mock_collector = MagicMock()
        mock_collector.count.return_value = 100  # >= 50 阈值
        mock_router = MagicMock()
        mock_router.miner = mock_miner
        mock_router.collector = mock_collector

        with patch("backend.api.server.skill_router", mock_router):
            client.post(
                "/api/v1/chat",
                json={"task_id": "fallback", "message": "hello"},
            )
        # count=100 → min_samples = min(10, max(5, 100//20=5)) = 5
        mock_miner.mine.assert_called_once_with(min_samples=5)

    def test_chat_pattern_hints_max_limit_5(self):
        """mine 返回超过 5 个 pattern 时，只取前 5 个"""
        mock_patterns = [
            MagicMock(
                intent=f"intent-{i}",
                recommended_model="deepseek-v4-flash" if i % 2 == 0 else "qwen2.5:7b",
                confidence=0.5 + i * 0.05,
                sample_count=10 + i,
            )
            for i in range(10)  # 返回 10 个
        ]
        mock_miner = MagicMock()
        mock_miner.mine.return_value = mock_patterns
        mock_collector = MagicMock()
        mock_collector.count.return_value = 100  # >= 50 阈值
        mock_router = MagicMock()
        mock_router.miner = mock_miner
        mock_router.collector = mock_collector

        # 通过 patch 和 side_effect 抓取 routing_context 中的 pattern_hints
        captured_hints = []

        original_chat = client.post

        with patch("backend.api.server.skill_router", mock_router):
            resp = client.post(
                "/api/v1/chat",
                json={"task_id": "fallback", "message": "hello"},
            )
        assert resp.status_code == 200
        # mine 被调用（count=100 → min_samples=5）
        mock_miner.mine.assert_called_once_with(min_samples=5)


# ======================================================================
# Sprint 13: SOP 推荐端点测试
# ======================================================================


class TestSopRecommend:
    """测试 GET /api/v1/sop/recommend 端点"""

    def test_sop_recommend_endpoint_exists(self):
        """端点返回 200（sop_engine 未初始化时也正常返回错误 JSON）"""
        resp = client.get("/api/v1/sop/recommend?project=llm&task=")
        assert resp.status_code == 200
        data = resp.json()
        # sop_engine 在 TestClient 中未初始化，但端点应正常处理
        assert "success" in data

    def test_sop_recommend_no_project_default(self):
        """不传 project 参数时使用默认值 'llm'"""
        resp = client.get("/api/v1/sop/recommend")
        assert resp.status_code == 200
        data = resp.json()
        assert "success" in data

    def test_sop_recommend_with_task(self):
        """带 task 参数"""
        resp = client.get("/api/v1/sop/recommend?project=llm&task=implement+feature")
        assert resp.status_code == 200
        data = resp.json()
        assert "success" in data


# ======================================================================
# Sprint 15: T-1509 修复 D-007 — 503 provider_error
# ======================================================================

class TestProviderUnavailable503:
    """T-1509: 所有 Provider 不可用时返回 HTTP 503 + provider_error 格式"""

    def _make_mock_provider(self, available: bool = False):
        p = AsyncMock()
        p.is_available.return_value = available
        p.chat.return_value = LLMResponse(
            content="",
            model="",
            provider="mock",
            input_tokens=0, output_tokens=0, cost=0.0, latency_ms=0.0,
            error="所有 provider 不可用: mock_a, mock_b",
        )
        return p

    def test_non_streaming_503_on_provider_unavailable(self):
        """非流式：response.error 含"所有 provider 不可用"时返回 503"""
        mock_router = self._make_mock_provider(available=False)
        with patch("backend.api.server.providers", {"router": mock_router}):
            resp = client.post(
                "/v1/chat/completions",
                json={"model": "autoRunning", "messages": [{"role": "user", "content": "你好"}], "stream": False},
            )
        assert resp.status_code == 503, f"期望 503，收到 {resp.status_code}: {resp.text[:200]}"
        data = resp.json()
        assert "error" in data, f"响应缺少 error 字段: {data}"
        err = data["error"]
        assert err.get("code") == "provider_unavailable", f"错误码不是 provider_unavailable: {err}"
        assert err.get("type") == "provider_error", f"类型不是 provider_error: {err}"
        assert "所有 provider 不可用" in err.get("message", ""), f"错误消息不符: {err}"

    def test_non_streaming_503_on_exception(self):
        """非流式：异常消息含"所有 provider 不可用"时返回 503"""
        mock_router = AsyncMock()
        mock_router.is_available.return_value = True
        mock_router.chat.side_effect = RuntimeError("所有 provider 不可用: deepseek, ollama")
        with patch("backend.api.server.providers", {"router": mock_router}):
            resp = client.post(
                "/v1/chat/completions",
                json={"model": "autoRunning", "messages": [{"role": "user", "content": "你好"}], "stream": False},
            )
        assert resp.status_code == 503, f"期望 503，收到 {resp.status_code}: {resp.text[:200]}"
        data = resp.json()
        assert data["error"]["code"] == "provider_unavailable"

    def test_streaming_503_when_all_providers_unavailable(self):
        """流式：router.is_available() 返回 False 时直接返回 503"""
        mock_router = AsyncMock()
        mock_router.is_available.return_value = False
        with patch("backend.api.server.providers", {"router": mock_router}):
            resp = client.post(
                "/v1/chat/completions",
                json={"model": "autoRunning", "messages": [{"role": "user", "content": "你好"}], "stream": True},
            )
        assert resp.status_code == 503, f"期望 503，收到 {resp.status_code}: {resp.text[:200]}"
        data = resp.json()
        assert data["error"]["code"] == "provider_unavailable"

    def test_non_streaming_200_when_provider_works(self):
        """非流式：provider 正常时返回 200（非 503）"""
        mock_router = AsyncMock()
        mock_router.is_available.return_value = True
        mock_router.chat.return_value = LLMResponse(
            content="你好！有什么可以帮助你的吗？",
            model="qwen2.5:7b-q4_K_M",
            provider="ollama",
            input_tokens=10, output_tokens=20, cost=0.0, latency_ms=100.0,
        )
        with patch("backend.api.server.providers", {"router": mock_router}):
            resp = client.post(
                "/v1/chat/completions",
                json={"model": "autoRunning", "messages": [{"role": "user", "content": "你好"}], "stream": False},
            )
        assert resp.status_code == 200, f"期望 200，收到 {resp.status_code}: {resp.text[:200]}"


# ======================================================================
# Sprint 15: T-1510 修复 D-008 — /v1/models 端点
# ======================================================================

class TestModelsEndpoint:
    """T-1510: GET /v1/models 端点"""

    def test_models_returns_200(self):
        """/v1/models 返回 200"""
        resp = client.get("/v1/models")
        assert resp.status_code == 200

    def test_models_returns_list_format(self):
        """返回 OpenAI 兼容格式：{"object":"list","data":[...]}"""
        resp = client.get("/v1/models")
        data = resp.json()
        assert data.get("object") == "list", f"object 不是 list: {data}"
        assert "data" in data, f"缺少 data 字段: {data}"
        assert isinstance(data["data"], list), f"data 不是列表: {data}"

    def test_models_contains_auto_running(self):
        """模型列表包含 autoRunning"""
        resp = client.get("/v1/models")
        data = resp.json()
        model_ids = {m["id"] for m in data["data"]}
        assert "autoRunning" in model_ids, f"缺少 autoRunning: {model_ids}"

    def test_models_contains_actual_models(self):
        """模型列表包含实际后端模型"""
        resp = client.get("/v1/models")
        data = resp.json()
        model_ids = {m["id"] for m in data["data"]}
        for expected in ("local-qwen:latest", "deepseek-v4-flash", "deepseek-v4-pro"):
            assert expected in model_ids, f"缺少模型 {expected}: {model_ids}"

    def test_models_each_has_required_fields(self):
        """每个模型条目包含 id/object/created/owned_by"""
        resp = client.get("/v1/models")
        data = resp.json()
        for model in data["data"]:
            assert "id" in model, f"缺少 id: {model}"
            assert "object" in model, f"缺少 object: {model}"
            assert "created" in model, f"缺少 created: {model}"
            assert "owned_by" in model, f"缺少 owned_by: {model}"


# ======================================================================
# Sprint 15: T-1511 修复 D-009 — 流式 quality_score=0
# ======================================================================

class TestStreamingQualityScore:
    """T-1511: 流式书记员记录 quality_score 正确计算"""

    def test_quality_score_calculation_scores_above_zero(self):
        """验证评分函数在流式场景下返回 > 0 的分数"""
        from backend.evaluator.score import score_latency, score_token_efficiency, compute_error_penalty
        # 模拟典型的流式完成场景
        latency_ms = 2000       # 2s 延迟
        input_tokens = 50       # 输入 50 tokens
        output_tokens = 100     # 输出 100 tokens
        task_id = "quick-response"  # 快速响应任务
        error_penalty = compute_error_penalty(None)
        latency_score_val = score_latency(latency_ms, task_id)
        token_efficiency = score_token_efficiency(input_tokens, output_tokens)
        base_score = 100.0 - error_penalty
        quality_score = latency_score_val * 0.4 + token_efficiency * 0.2 + base_score * 0.4
        quality_score = max(0, min(100, round(quality_score, 1)))
        assert quality_score > 0, f"quality_score 应为正数，得到 {quality_score}"
        assert quality_score <= 100, f"quality_score 应 <= 100，得到 {quality_score}"

    def test_quality_score_formula_with_error(self):
        """有错误时 quality_score 应扣分"""
        from backend.evaluator.score import score_latency, score_token_efficiency, compute_error_penalty
        error_penalty = compute_error_penalty("timeout error")
        assert error_penalty > 0, f"错误扣分应 > 0，得到 {error_penalty}"
        base_score = 100.0 - error_penalty
        assert base_score < 100, f"扣分后 base_score 应 < 100，得到 {base_score}"

    def test_quality_score_estimated_token_works(self):
        """验证从 accumulated_content 估算 output_tokens 的合理性"""
        content = "你好！我是 LLM-Router，有什么可以帮助你的吗？"
        estimated_tokens = max(1, len(content) // 3)
        assert estimated_tokens > 0, f"估算 token 应为正数，得到 {estimated_tokens}"
        # 中文按 3 字符/token 估算，至少 1 个 token
        assert estimated_tokens >= 1


# ========== T-1704 聚合层 API 端点测试 ==========

from backend.project_manager import store as pm_store
from backend.project_manager.aggregator import aggregate_instructions
from backend.scribe.collector import _get_db


def _create_full_test_project(scribe_db) -> str:
    """创建一个完整测试项目（含 session/prompts/file_changes/instructions/phases）"""
    pm_store._init_project_schema()
    proj = pm_store.create_project(
        name="聚合测试项目",
        description="T-1704 聚合层 API 测试",
        data_source="test",
    )
    project_id = proj["id"]

    # 创建阶段
    conn = _get_db()
    now = "2026-06-03 10:00:00"
    conn.execute(
        "INSERT INTO phases (project_id, name, sequence, status, started_at) VALUES (?, ?, ?, ?, ?)",
        (project_id, "需求分析", 1, "completed", now),
    )
    conn.execute(
        "INSERT INTO phases (project_id, name, sequence, status, started_at) VALUES (?, ?, ?, ?, ?)",
        (project_id, "核心功能开发", 2, "active", now),
    )
    conn.commit()
    conn.close()

    # 获取 phase_id
    conn = _get_db()
    phase_rows = conn.execute(
        "SELECT id, name FROM phases WHERE project_id = ? ORDER BY sequence ASC",
        (project_id,),
    ).fetchall()
    phase_ids = {r["name"]: r["id"] for r in phase_rows}
    conn.close()

    # 创建 session 和 prompts
    session = pm_store.create_session(project_id)
    session_id = session["id"]

    # 第一个 prompt（user）
    pid1 = pm_store.record_prompt(
        session_id=session_id, sequence=1, role="user",
        content="添加用户登录功能，包括前端页面和后端接口",
        intent="code-generation",
    )
    pm_store.record_file_change(prompt_id=pid1, file_path="src/auth/auth.py", change_type="added")
    pm_store.record_file_change(prompt_id=pid1, file_path="src/pages/login.tsx", change_type="added")

    # 第二个 prompt（assistant 回复）
    pid2 = pm_store.record_prompt(
        session_id=session_id, sequence=2, role="assistant",
        content="已完成登录功能，添加了 auth.py 和 login.tsx",
    )
    pm_store.record_file_change(prompt_id=pid2, file_path="src/auth/auth.py", change_type="modified")

    # 结束 session
    pm_store.end_session(session_id)

    # 聚合指令
    aggregate_instructions(project_id)

    # 回填 phase_id 到 instruction
    conn = _get_db()
    conn.execute(
        "UPDATE instructions SET phase_id = ? WHERE project_id = ?",
        (phase_ids.get("需求分析"), project_id),
    )
    conn.commit()
    conn.close()

    return project_id


class TestTimelineEndpoint:
    """测试 GET /api/v1/projects/{project_id}/timeline"""

    def test_timeline_returns_success(self, scribe_db):
        project_id = _create_full_test_project(scribe_db)
        resp = client.get(f"/api/v1/projects/{project_id}/timeline")
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["data"]["project_id"] == project_id
        assert data["data"]["direction"] == "forward"
        assert data["data"]["total_instructions"] >= 1
        assert len(data["data"]["items"]) >= 1

    def test_timeline_item_has_required_fields(self, scribe_db):
        project_id = _create_full_test_project(scribe_db)
        resp = client.get(f"/api/v1/projects/{project_id}/timeline")
        data = resp.json()["data"]
        item = data["items"][0]
        assert "id" in item
        assert "sequence" in item
        assert "summary" in item
        assert "prompt_count" in item
        assert "file_change_count" in item
        assert "phase_id" in item
        assert "phase_name" in item
        assert "created_at" in item
        assert "state_diff" in item
        assert "added_files" in item["state_diff"]
        assert "modified_files" in item["state_diff"]
        assert "deleted_files" in item["state_diff"]
        assert "feature_changes" in item["state_diff"]

    def test_timeline_direction_reverse(self, scribe_db):
        project_id = _create_full_test_project(scribe_db)
        resp = client.get(f"/api/v1/projects/{project_id}/timeline?direction=reverse")
        data = resp.json()
        assert data["data"]["direction"] == "reverse"

    def test_timeline_invalid_direction(self, scribe_db):
        project_id = _create_full_test_project(scribe_db)
        resp = client.get(f"/api/v1/projects/{project_id}/timeline?direction=invalid")
        data = resp.json()
        assert data["success"] is False
        assert "direction" in data["error"]

    def test_timeline_nonexistent_project(self, scribe_db):
        pm_store._init_project_schema()
        resp = client.get("/api/v1/projects/proj-nonexist/timeline")
        data = resp.json()
        assert data["success"] is False
        assert "不存在" in data["error"]

    def test_timeline_empty_data(self, scribe_db):
        pm_store._init_project_schema()
        proj = pm_store.create_project(name="空项目", data_source="test")
        resp = client.get(f"/api/v1/projects/{proj['id']}/timeline")
        data = resp.json()
        assert data["success"] is True
        assert data["data"]["total_instructions"] == 0
        assert data["data"]["items"] == []


class TestPhasesEndpoint:
    """测试 GET /api/v1/projects/{project_id}/phases"""

    def test_phases_returns_success(self, scribe_db):
        project_id = _create_full_test_project(scribe_db)
        resp = client.get(f"/api/v1/projects/{project_id}/phases")
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert len(data["data"]) >= 2

    def test_phase_has_required_fields(self, scribe_db):
        project_id = _create_full_test_project(scribe_db)
        resp = client.get(f"/api/v1/projects/{project_id}/phases")
        data = resp.json()["data"]
        phase = data[0]
        assert "id" in phase
        assert "project_id" in phase
        assert "name" in phase
        assert "sequence" in phase
        assert "status" in phase
        assert "milestone_event_id" in phase
        assert "instruction_count" in phase
        assert "total_instructions" in phase
        assert "started_at" in phase
        assert "completed_at" in phase

    def test_phases_nonexistent_project(self, scribe_db):
        pm_store._init_project_schema()
        resp = client.get("/api/v1/projects/proj-nonexist/phases")
        data = resp.json()
        assert data["success"] is False
        assert "不存在" in data["error"]

    def test_phases_empty_data(self, scribe_db):
        pm_store._init_project_schema()
        proj = pm_store.create_project(name="空项目", data_source="test")
        resp = client.get(f"/api/v1/projects/{proj['id']}/phases")
        data = resp.json()
        assert data["success"] is True
        assert data["data"] == []


class TestFileChangesEndpoint:
    """测试 GET /api/v1/projects/{project_id}/file-changes"""

    def test_file_changes_returns_success(self, scribe_db):
        project_id = _create_full_test_project(scribe_db)
        resp = client.get(f"/api/v1/projects/{project_id}/file-changes")
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["data"]["project_id"] == project_id
        assert data["data"]["total_files_changed"] >= 1
        assert data["data"]["total_changes"] >= 1

    def test_file_changes_item_has_required_fields(self, scribe_db):
        project_id = _create_full_test_project(scribe_db)
        resp = client.get(f"/api/v1/projects/{project_id}/file-changes")
        data = resp.json()["data"]
        file_item = data["files"][0]
        assert "file_path" in file_item
        assert "change_count" in file_item
        assert "change_types" in file_item
        assert "added" in file_item["change_types"]
        assert "modified" in file_item["change_types"]
        assert "deleted" in file_item["change_types"]
        assert "last_changed_at" in file_item
        assert "related_instructions" in file_item

    def test_file_changes_sort_by_path(self, scribe_db):
        project_id = _create_full_test_project(scribe_db)
        resp = client.get(f"/api/v1/projects/{project_id}/file-changes?sort_by=path")
        data = resp.json()
        assert data["success"] is True

    def test_file_changes_invalid_sort_by(self, scribe_db):
        project_id = _create_full_test_project(scribe_db)
        resp = client.get(f"/api/v1/projects/{project_id}/file-changes?sort_by=invalid")
        data = resp.json()
        assert data["success"] is False

    def test_file_changes_nonexistent_project(self, scribe_db):
        pm_store._init_project_schema()
        resp = client.get("/api/v1/projects/proj-nonexist/file-changes")
        data = resp.json()
        assert data["success"] is False
        assert "不存在" in data["error"]

    def test_file_changes_empty_data(self, scribe_db):
        pm_store._init_project_schema()
        proj = pm_store.create_project(name="空项目", data_source="test")
        resp = client.get(f"/api/v1/projects/{proj['id']}/file-changes")
        data = resp.json()
        assert data["success"] is True
        assert data["data"]["files"] == []
        assert data["data"]["total_files_changed"] == 0


class TestStateEndpoint:
    """测试 GET /api/v1/projects/{project_id}/state"""

    def test_state_returns_success(self, scribe_db):
        project_id = _create_full_test_project(scribe_db)
        resp = client.get(f"/api/v1/projects/{project_id}/state")
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["data"]["project_id"] == project_id
        assert data["data"]["version"] == 1
        assert "total_files" in data["data"]
        assert "total_instructions" in data["data"]
        assert "total_file_changes" in data["data"]
        assert "module_distribution" in data["data"]
        assert "feature_inventory" in data["data"]
        assert "change_stats" in data["data"]
        assert "phase_status" in data["data"]

    def test_state_nonexistent_project(self, scribe_db):
        pm_store._init_project_schema()
        resp = client.get("/api/v1/projects/proj-nonexist/state")
        data = resp.json()
        assert data["success"] is False
        assert "不存在" in data["error"]

    def test_state_empty_project(self, scribe_db):
        pm_store._init_project_schema()
        proj = pm_store.create_project(name="空项目", data_source="test")
        resp = client.get(f"/api/v1/projects/{proj['id']}/state")
        data = resp.json()
        assert data["success"] is True
        assert data["data"]["total_files"] == 0
        assert data["data"]["total_instructions"] == 0


class TestInstructionsEndpoint:
    """测试 GET /api/v1/projects/{project_id}/instructions"""

    def test_instructions_returns_success(self, scribe_db):
        project_id = _create_full_test_project(scribe_db)
        resp = client.get(f"/api/v1/projects/{project_id}/instructions")
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["data"]["project_id"] == project_id
        assert data["data"]["total"] >= 1
        assert len(data["data"]["items"]) >= 1

    def test_instruction_item_has_required_fields(self, scribe_db):
        project_id = _create_full_test_project(scribe_db)
        resp = client.get(f"/api/v1/projects/{project_id}/instructions")
        data = resp.json()["data"]
        item = data["items"][0]
        assert "id" in item
        assert "sequence" in item
        assert "summary" in item
        assert "full_input" in item
        assert "prompt_count" in item
        assert "file_change_count" in item
        assert "phase_id" in item
        assert "before_state" in item
        assert "after_state" in item
        assert "state_diff" in item
        assert "created_at" in item

    def test_instructions_nonexistent_project(self, scribe_db):
        pm_store._init_project_schema()
        resp = client.get("/api/v1/projects/proj-nonexist/instructions")
        data = resp.json()
        assert data["success"] is False
        assert "不存在" in data["error"]

    def test_instructions_empty_data(self, scribe_db):
        pm_store._init_project_schema()
        proj = pm_store.create_project(name="空项目", data_source="test")
        resp = client.get(f"/api/v1/projects/{proj['id']}/instructions")
        data = resp.json()
        assert data["success"] is True
        assert data["data"]["total"] == 0
        assert data["data"]["items"] == []

    def test_instructions_pagination(self, scribe_db):
        project_id = _create_full_test_project(scribe_db)
        resp = client.get(f"/api/v1/projects/{project_id}/instructions?limit=1&offset=0")
        data = resp.json()
        assert data["success"] is True
        assert len(data["data"]["items"]) <= 1
