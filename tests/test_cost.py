from backend.tracker.cost import format_cost, print_cost_summary, print_cost_trend
from backend.tracker.store import CallStore


class TestFormatCost:
    def test_very_small_cost(self):
        assert format_cost(0.0005) == "0.05分"
        assert format_cost(0.005) == "0.50分"
        assert format_cost(0.009) == "0.90分"

    def test_boundary_cost(self):
        assert format_cost(0.01) == "¥0.0100"
        assert format_cost(0.0099) == "0.99分"

    def test_large_cost(self):
        assert format_cost(1.5) == "¥1.5000"
        assert format_cost(0.05) == "¥0.0500"
        assert format_cost(10.0) == "¥10.0000"

    def test_zero_cost(self):
        assert format_cost(0) == "0.00分"

    def test_negative_cost(self):
        assert format_cost(-0.005) == "-0.50分"
        assert format_cost(-1.0) == "-100.00分"


class TestPrintCostSummary:
    def test_empty_store(self, temp_db_path):
        store = CallStore(temp_db_path)
        output = print_cost_summary(store)
        store.conn.close()
        assert "成本汇总" in output
        assert "0.00分" in output

    def test_with_data(self, temp_db_path):
        store = CallStore(temp_db_path)
        store.record_call(task_id="t", task_name="T", provider="deepseek", model="m",
                          input_tokens=100, output_tokens=200, cost=0.01, latency_ms=100)
        store.record_call(task_id="t", task_name="T", provider="ollama", model="m",
                          input_tokens=0, output_tokens=0, cost=0.0, latency_ms=100)
        output = print_cost_summary(store)
        store.conn.close()
        assert "deepseek" in output
        assert "ollama" in output


class TestPrintCostTrend:
    def test_empty_store(self, temp_db_path):
        store = CallStore(temp_db_path)
        output = print_cost_trend(store, days=7)
        store.conn.close()
        assert "成本趋势" in output

    def test_custom_days(self, temp_db_path):
        store = CallStore(temp_db_path)
        output = print_cost_trend(store, days=30)
        store.conn.close()
        assert "30 天" in output
