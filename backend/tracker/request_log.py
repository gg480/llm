import json
import os
import time
from pathlib import Path
from datetime import datetime, timezone


LOG_DIR = os.path.expanduser("~/.llm-router/logs")


def _ensure_dir():
    Path(LOG_DIR).mkdir(parents=True, exist_ok=True)


def log_request_failure(
    method: str,
    path: str,
    request_body: str,
    status_code: int,
    response_body: str,
    error_message: str = "",
    latency_ms: float = 0.0,
    client_ip: str = "",
):
    _ensure_dir()
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    entry = {
        "timestamp": timestamp,
        "method": method,
        "path": path,
        "client_ip": client_ip,
        "status_code": status_code,
        "latency_ms": round(latency_ms, 2),
        "error_message": error_message,
        "request_body_preview": request_body[:2000],
        "response_body_preview": response_body[:2000],
    }
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    log_file = os.path.join(LOG_DIR, f"failures-{date_str}.jsonl")
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def log_all_request(
    method: str,
    path: str,
    request_body: str,
    status_code: int,
    response_body: str,
    latency_ms: float = 0.0,
    client_ip: str = "",
):
    _ensure_dir()
    entry = {
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "method": method,
        "path": path,
        "client_ip": client_ip,
        "status_code": status_code,
        "latency_ms": round(latency_ms, 2),
        "request_size": len(request_body),
        "response_size": len(response_body),
    }
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    log_file = os.path.join(LOG_DIR, f"all-{date_str}.jsonl")
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def query_failures(days: int = 7, status_code: int = None):
    _ensure_dir()
    results = []
    now = time.time()
    for f in sorted(os.listdir(LOG_DIR), reverse=True):
        if not f.startswith("failures-"):
            continue
        fpath = os.path.join(LOG_DIR, f)
        f_mtime = os.path.getmtime(fpath)
        if (now - f_mtime) > days * 86400:
            continue
        with open(fpath, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                entry = json.loads(line)
                if status_code is not None and entry.get("status_code") != status_code:
                    continue
                results.append(entry)
    return sorted(results, key=lambda x: x["timestamp"], reverse=True)


def print_failure_report(days: int = 7):
    failures = query_failures(days)
    if not failures:
        print(f"最近 {days} 天无失败记录")
        return
    print(f"\n{'='*60}")
    print(f"请求失败报告（最近 {days} 天）")
    print(f"{'='*60}")
    by_status = {}
    for f in failures:
        sc = f["status_code"]
        by_status.setdefault(sc, []).append(f)
    for sc, entries in sorted(by_status.items()):
        print(f"\n--- HTTP {sc} ({len(entries)} 次) ---")
        for e in entries[:5]:
            print(f"  [{e['timestamp']}] {e['method']} {e['path']}")
            print(f"  IP: {e['client_ip']}  耗时: {e['latency_ms']}ms")
            if e["error_message"]:
                print(f"  错误: {e['error_message'][:200]}")
            print()
        if len(entries) > 5:
            print(f"  ... 还有 {len(entries)-5} 条同类型记录")
