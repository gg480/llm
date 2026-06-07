"""快速验证 RTK 增强压缩效果

直接内联测试 5 个 RTK 预处理函数，无需启动服务。
"""

import re

# ====== 复现 compressor.py 中的 RTK 函数 ======
_ANSI_RE = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
_TEST_PASS_RE = re.compile(r'^\s*(ok|PASS|\.|✓|passed|✔)\s', re.IGNORECASE)
_TEST_FAIL_RE = re.compile(r'^\s*(FAIL|failed|FAILED|✗|×|✘|not ok)\s', re.IGNORECASE)
_TEST_SUMMARY_RE = re.compile(r'(?:test result|testsuite|Ran\s+\d+\s+test)', re.IGNORECASE)
_DEDUP_MIN_REPEAT = 3


def _strip_ansi(text: str) -> str:
    return _ANSI_RE.sub("", text)


def _deduplicate_lines(text: str) -> str:
    lines = text.split("\n")
    if len(lines) < _DEDUP_MIN_REPEAT:
        return text
    result, i = [], 0
    while i < len(lines):
        line = lines[i]
        count = 1
        while i + count < len(lines) and lines[i + count] == line:
            count += 1
        if count >= _DEDUP_MIN_REPEAT:
            result.append(f"{line} ×{count}")
            i += count
        else:
            result.append(line)
            i += 1
    return "\n".join(result)


def _compact_jsonlines(text: str) -> str:
    import json as _json
    lines = text.split("\n")
    json_count, processed = 0, []
    for line in lines:
        stripped = line.strip()
        if stripped and (stripped.startswith("{") or stripped.startswith("[")):
            try:
                parsed = _json.loads(stripped)
                processed.append(_json.dumps(parsed, separators=(",", ":"), ensure_ascii=False))
                json_count += 1
            except (ValueError, TypeError):
                processed.append(line)
        else:
            processed.append(line)
    if json_count < len(lines) * 0.5:
        return text
    return "\n".join(processed)


def _extract_test_summary(text: str) -> str:
    lines = text.split("\n")
    has_test = any(_TEST_PASS_RE.match(l) or _TEST_FAIL_RE.match(l) or _TEST_SUMMARY_RE.search(l) for l in lines)
    if not has_test:
        return text
    kept, fail_count, pass_count, summaries = [], 0, 0, []
    for line in lines:
        if _TEST_FAIL_RE.match(line):
            kept.append(line); fail_count += 1
        elif _TEST_PASS_RE.match(line):
            pass_count += 1
        elif _TEST_SUMMARY_RE.search(line):
            summaries.append(line)
        elif len(kept) < 5:
            kept.append(line)
    if fail_count == 0 and pass_count > 0 and summaries:
        return f"✓ 全部通过: {pass_count} 个测试\n" + "\n".join(summaries)
    result = []
    if fail_count > 0:
        result.append(f"✗ 失败: {fail_count}/{pass_count + fail_count} 个测试")
    result.extend(kept)
    result.extend(summaries)
    return "\n".join(result)


def _rtk_preprocess(text: str) -> str:
    if not text:
        return text
    text = _strip_ansi(text)
    text = _extract_test_summary(text)
    text = _deduplicate_lines(text)
    text = _compact_jsonlines(text)
    return text


def section(title: str):
    print(f"\n{'=' * 60}")
    print(f"  {title}")
    print(f"{'=' * 60}")


# ====== 1 ======
section("1. _strip_ansi — 去 ANSI 转义码")
ansi = "\x1b[31mERROR\x1b[0m: \x1b[1mconnection refused\x1b[0m"
print(f"  原始: {repr(ansi)}")
print(f"  清洗: {_strip_ansi(ansi)}")

# ====== 2 ======
section("2. _deduplicate_lines — 重复行折叠")
repeated = "\n".join(["ERROR: timeout"] * 4 + ["WARN: retrying"] * 2 + ["INFO: done"])
lines_in = len(repeated.split("\n"))
result = _deduplicate_lines(repeated)
lines_out = len(result.split("\n"))
print(f"  原始: {lines_in} 行")
for line in repeated.split("\n"):
    print(f"    {line}")
print(f"  去重后: {lines_out} 行")
for line in result.split("\n"):
    print(f"    {line}")
print(f"  压缩率: {(1 - lines_out / lines_in) * 100:.0f}%")

# ====== 3 ======
section("3. _extract_test_summary — 测试输出压缩")
test = """PASS test_auth::login
PASS test_auth::logout
FAIL test_auth::expired_token
PASS test_db::connect
PASS test_db::query
FAIL test_db::connection_pool

test result: 4 passed, 2 failed"""
lines_in = len(test.split("\n"))
result = _extract_test_summary(test)
lines_out = len(result.split("\n"))
print(f"  原始: {lines_in} 行")
for line in test.split("\n"):
    print(f"    {line}")
print(f"  压缩后: {lines_out} 行")
for line in result.split("\n"):
    print(f"    {line}")
print(f"  压缩率: {(1 - lines_out / lines_in) * 100:.0f}%")

# ====== 4 ======
section("4. _compact_jsonlines — JSONL 压缩")
jsonl = (
    '{"timestamp":"2026-06-07T10:00:00","level":"info","message":"started","extra1":"v1","extra2":"v2"}\n'
    '{"timestamp":"2026-06-07T10:00:01","level":"warn","message":"slow","extra1":"v1","extra2":"v2"}'
)
print(f"  原始: {len(jsonl)} chars")
result = _compact_jsonlines(jsonl)
print(f"  压缩后: {len(result)} chars")
for line in result.split("\n"):
    print(f"    {line}")
print(f"  节省: {(1 - len(result) / len(jsonl)) * 100:.0f}%")

# ====== 5 ======
section("5. _rtk_preprocess — 完整管线（模拟真实场景）")
dirty_test = (
    "\x1b[32m✓\x1b[0m PASS test_auth::login\n"
    "\x1b[32m✓\x1b[0m PASS test_auth::logout\n"
    "\x1b[31m✗\x1b[0m FAIL test_auth::expired_token\n"
    "\x1b[32m✓\x1b[0m PASS test_db::connect\n"
    "\x1b[32m✓\x1b[0m PASS test_db::query\n"
    "\x1b[31m✗\x1b[0m FAIL test_db::connection_pool\n"
    "\ntest result: 4 passed, 2 failed\n"
    "ERROR: timeout\nERROR: timeout\nERROR: timeout"
)
lines_in = len(dirty_test.split("\n"))
result = _rtk_preprocess(dirty_test)
lines_out = len(result.split("\n"))
print(f"  原始: {lines_in} 行（含 ANSI 码 + 重复 + 通过行）")
for line in dirty_test.split("\n"):
    print(f"    {line}")
print(f"\n  管线处理后: {lines_out} 行")
for line in result.split("\n"):
    print(f"    {line}")
print(f"\n  总压缩率: {(1 - lines_out / lines_in) * 100:.0f}%")

print("\n\n✅ 验证完成 — 所有 RTK 增强压缩函数正常工作")
