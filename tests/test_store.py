from backend.tracker.store import CallStore


class TestCallStore:
    def test_init_creates_tables(self, temp_db_path):
        store = CallStore(temp_db_path)
        rows = store.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()
        store.conn.close()
        table_names = [r["name"] for r in rows]
        assert "calls" in table_names
        assert "cost_summary" in table_names

    def test_record_and_retrieve_call(self, temp_db_path):
        store = CallStore(temp_db_path)
        store.record_call(
            task_id="deep-thinking",
            task_name="深度推理",
            provider="deepseek",
            model="deepseek-chat",
            input_tokens=100,
            output_tokens=200,
            cost=0.00013,
            latency_ms=5000,
        )
        calls = store.get_recent_calls(10)
        store.conn.close()
        assert len(calls) == 1
        call = calls[0]
        assert call["task_id"] == "deep-thinking"
        assert call["provider"] == "deepseek"
        assert call["model"] == "deepseek-chat"
        assert call["input_tokens"] == 100
        assert call["output_tokens"] == 200
        assert call["cost"] == 0.00013
        assert call["latency_ms"] == 5000
        assert call["status"] == "success"
        assert call["error"] is None
        assert call["timestamp"] is not None

    def test_record_call_with_error(self, temp_db_path):
        store = CallStore(temp_db_path)
        store.record_call(
            task_id="quick-response",
            task_name="快速响应",
            provider="ollama",
            model="qwen2.5",
            input_tokens=0,
            output_tokens=0,
            cost=0.0,
            latency_ms=30000,
            error="timeout",
        )
        calls = store.get_recent_calls(10)
        store.conn.close()
        assert calls[0]["status"] == "error"
        assert calls[0]["error"] == "timeout"

    def test_get_recent_calls_ordered_by_id_desc(self, temp_db_path):
        store = CallStore(temp_db_path)
        for i in range(5):
            store.record_call(
                task_id="test", task_name="测试", provider="p", model="m",
                input_tokens=0, output_tokens=0, cost=0.0, latency_ms=0,
            )
        calls = store.get_recent_calls(10)
        store.conn.close()
        ids = [c["id"] for c in calls]
        assert ids == sorted(ids, reverse=True)

    def test_get_recent_calls_limit(self, temp_db_path):
        store = CallStore(temp_db_path)
        for i in range(10):
            store.record_call(
                task_id="test", task_name="测试", provider="p", model="m",
                input_tokens=0, output_tokens=0, cost=0.0, latency_ms=0,
            )
        assert len(store.get_recent_calls(3)) == 3
        assert len(store.get_recent_calls(100)) == 10
        store.conn.close()

    def test_get_cost_by_provider(self, temp_db_path):
        store = CallStore(temp_db_path)
        store.record_call(task_id="t1", task_name="任务1", provider="deepseek", model="m",
                          input_tokens=100, output_tokens=200, cost=0.01, latency_ms=100)
        store.record_call(task_id="t2", task_name="任务2", provider="ollama", model="m",
                          input_tokens=50, output_tokens=100, cost=0.0, latency_ms=100)
        store.record_call(task_id="t3", task_name="任务3", provider="deepseek", model="m",
                          input_tokens=200, output_tokens=400, cost=0.02, latency_ms=100)
        costs = store.get_cost_by_provider()
        store.conn.close()
        assert len(costs) == 2
        ds = [c for c in costs if c["provider"] == "deepseek"][0]
        assert ds["total"] == 0.03
        assert ds["calls"] == 2
        ol = [c for c in costs if c["provider"] == "ollama"][0]
        assert ol["total"] == 0.0
        assert ol["calls"] == 1

    def test_get_cost_by_date_empty(self, temp_db_path):
        store = CallStore(temp_db_path)
        result = store.get_cost_by_date(7)
        store.conn.close()
        assert result == []

    def test_multiple_stores_independent(self, temp_db_path):
        store1 = CallStore(temp_db_path)
        store2 = CallStore(temp_db_path)
        store1.record_call(task_id="t1", task_name="T1", provider="p", model="m",
                           input_tokens=0, output_tokens=0, cost=0.0, latency_ms=0)
        store1.conn.close()
        assert len(store2.get_recent_calls(10)) == 1
        store2.conn.close()
