"""CacheStore 单元测试

覆盖 CRUD 操作、TTL 过期、空状态、统计信息。
"""
import json
import time

from backend.cache.store import CacheStore, CacheEntry


class TestCacheStore:
    def test_get_set_basic(self, temp_db_path):
        store = CacheStore(temp_db_path)
        key = "test-key-1"
        store.set(key, '{"hello": "world"}', "qwen2.5:7b")
        entry = store.get(key)
        assert entry is not None
        assert entry.key == key
        assert json.loads(entry.response_json) == {"hello": "world"}
        assert entry.model == "qwen2.5:7b"
        assert entry.ttl_seconds == 3600
        assert entry.access_count == 1  # get 更新了访问计数

    def test_get_non_existing(self, temp_db_path):
        store = CacheStore(temp_db_path)
        entry = store.get("non-existing-key")
        assert entry is None

    def test_get_access_count_incremented(self, temp_db_path):
        store = CacheStore(temp_db_path)
        key = "count-test"
        store.set(key, "data", "model-x")
        entry1 = store.get(key)
        assert entry1.access_count == 1
        entry2 = store.get(key)
        assert entry2.access_count == 2

    def test_set_overwrite_existing(self, temp_db_path):
        store = CacheStore(temp_db_path)
        key = "overwrite-key"
        store.set(key, "old-data", "model-a")
        store.set(key, "new-data", "model-b")
        entry = store.get(key)
        assert entry.response_json == "new-data"
        assert entry.model == "model-b"

    def test_delete_existing(self, temp_db_path):
        store = CacheStore(temp_db_path)
        key = "delete-me"
        store.set(key, "data", "model-x")
        assert store.delete(key) is True
        assert store.get(key) is None

    def test_delete_non_existing(self, temp_db_path):
        store = CacheStore(temp_db_path)
        assert store.delete("non-existing") is False

    def test_delete_expired(self, temp_db_path):
        store = CacheStore(temp_db_path)
        store.set("fresh", "data", "m1", ttl=3600)
        # 设置一个已过期的条目（ttl=0, 等 1ms 确保过期）
        store.set("stale", "data", "m1", ttl=0)
        time.sleep(0.001)
        deleted = store.delete_expired()
        assert deleted == 1
        assert store.get("fresh") is not None
        assert store.get("stale") is None

    def test_stats_empty(self, temp_db_path):
        store = CacheStore(temp_db_path)
        stats = store.stats()
        assert stats["total_entries"] == 0
        assert stats["expired_entries"] == 0
        assert stats["total_access_count"] == 0

    def test_stats_after_insert(self, temp_db_path):
        store = CacheStore(temp_db_path)
        store.set("k1", "d1", "m1")
        store.set("k2", "d2", "m2")
        stats = store.stats()
        assert stats["total_entries"] == 2
        assert stats["total_access_count"] == 0  # 还没 get 过

    def test_stats_with_access_and_expired(self, temp_db_path):
        store = CacheStore(temp_db_path)
        store.set("k1", "d1", "m1")
        store.set("expired", "d2", "m2", ttl=0)
        store.get("k1")  # 增加访问计数
        store.get("k1")
        time.sleep(0.001)
        stats = store.stats()
        assert stats["total_entries"] == 2
        assert stats["expired_entries"] == 1  # 已过期仍在表中
        assert stats["total_access_count"] == 2

    def test_clear(self, temp_db_path):
        store = CacheStore(temp_db_path)
        store.set("k1", "d1", "m1")
        store.set("k2", "d2", "m2")
        store.clear()
        assert store.stats()["total_entries"] == 0

    def test_custom_ttl(self, temp_db_path):
        store = CacheStore(temp_db_path)
        store.set("short", "data", "m1", ttl=1)
        entry = store.get("short")
        assert entry.ttl_seconds == 1

    def test_set_and_get_large_response(self, temp_db_path):
        store = CacheStore(temp_db_path)
        large_data = "x" * 10000
        store.set("large", large_data, "m1")
        entry = store.get("large")
        assert entry.response_json == large_data

    def test_conn_is_wal_mode(self, temp_db_path):
        store = CacheStore(temp_db_path)
        row = store.conn.execute("PRAGMA journal_mode").fetchone()
        assert row[0].lower() == "wal"

    def test_reuse_store_after_operations(self, temp_db_path):
        """验证多次 CRUD 操作后 store 仍正常工作"""
        store = CacheStore(temp_db_path)
        for i in range(10):
            store.set(f"k{i}", f"d{i}", "m1")
        for i in range(10):
            entry = store.get(f"k{i}")
            assert entry is not None
            assert entry.response_json == f"d{i}"
        assert store.stats()["total_entries"] == 10
        store.clear()
        assert store.stats()["total_entries"] == 0
