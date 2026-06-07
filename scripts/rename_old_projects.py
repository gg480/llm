"""一键重命名：将旧的混合项目改为有意义的名称"""
from pathlib import Path
import sqlite3

db = Path.home() / ".llm-router" / "scribe.db"
c = sqlite3.connect(str(db))
c.row_factory = sqlite3.Row

# 重命名旧项目
c.execute("UPDATE projects SET name='旧数据-未分类(05.28-06.05)' WHERE name='autoRunning-会话'")
c.execute("UPDATE projects SET name='新数据-待归类' WHERE name='autoRunning-未识别项目'")
c.commit()

# 显示结果
for p in c.execute("SELECT name, data_source, created_at FROM projects").fetchall():
    print(f"  {p['name']} ({p['data_source']})")

c.close()
print("\n完成。重启服务后生效。")
