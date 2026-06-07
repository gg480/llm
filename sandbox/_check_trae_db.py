import sqlite3, os

db_path = os.path.expanduser(r"~/AppData/Roaming/Trae CN/ModularData/ai-agent/database.db")
print(f"Checking: {db_path}")
print(f"Exists: {os.path.exists(db_path)}")

if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    print(f"Tables: {[t[0] for t in tables]}")
    
    for t in [r[0] for r in tables]:
        cols = conn.execute(f"PRAGMA table_info('{t}')").fetchall()
        print(f"\n{t}: {[(c[1], c[2]) for c in cols[:8]]}...")
        cnt = conn.execute(f"SELECT COUNT(*) FROM '{t}'").fetchone()[0]
        print(f"  rows: {cnt}")
        if cnt > 0:
            sample = conn.execute(f"SELECT * FROM '{t}' LIMIT 1").fetchone()
            print(f"  sample: {sample[:3]}")
    conn.close()

db2 = os.path.expanduser(r"~/AppData/Roaming/TRAE SOLO CN/ModularData/ai-agent/database.db")
print(f"\n\nSOLO DB: {db2}")
print(f"Exists: {os.path.exists(db2)}")
if os.path.exists(db2):
    conn = sqlite3.connect(db2)
    tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    print(f"Tables: {[t[0] for t in tables]}")
    for t in [r[0] for r in tables]:
        cnt = conn.execute(f"SELECT COUNT(*) FROM '{t}'").fetchone()[0]
        print(f"  {t}: {cnt} rows")
    conn.close()
