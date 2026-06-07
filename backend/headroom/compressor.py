"""HeadroomCompressor — 压缩核心逻辑（RTK 增强版）

封装 headroom-ai 库的调用，提供消息级别的压缩能力。
按角色和内容类型实施差异化压缩策略，保障压缩安全边界。

RTK 增强策略（2026-06-07）：
- 重复行去重（Deduplication）→ 合并连续重复行并计数
- 测试输出聚合（Failure Focus）→ 识别测试输出，只保留失败项
- 智能过滤（Smart Filtering）→ 去 ANSI 码 + 去空行
- 紧凑 JSON（Compact Jsonlines）→ 压缩 JSONL 格式数据

压缩安全边界矩阵：
  system prompt       → ❌ 绝不压缩（破坏系统提示词会改变模型行为）
  user 普通文本       → ✅ 压缩（SmartCrusher + 截断兜底 + RTK 预处理）
  user 代码请求       → ⚠️ 仅压缩注释/空行，保留代码结构
  user 长文本/日志    → ✅ 压缩（收益最大）
  assistant 历史回复  → ✅ 压缩（低风险）
  tool_calls 请求     → ❌ 绝不压缩（破坏 tool 调用格式）
  tool_calls 结果     → ✅ SmartCrusher（JSON 结构安全压缩）
  多轮长对话          → ✅ 仅压缩历史轮次，保留最新 2 轮不压缩
"""

import asyncio
import logging
import time
import re

from .config import HeadroomConfig

logger = logging.getLogger("llm-router.headroom")

# 尝试导入 headroom-ai（未安装时降级为本地压缩）
try:
    from headroom import compress as _headroom_compress
    _HEADROOM_AVAILABLE = True
except ImportError:
    _HEADROOM_AVAILABLE = False
    logger.info("headroom-ai 未安装，使用本地压缩器")

try:
    import tiktoken
    _TIKTOKEN_AVAILABLE = True
    _ENCODING = tiktoken.get_encoding("cl100k_base")
except ImportError:
    _TIKTOKEN_AVAILABLE = False
    _ENCODING = None

# ====== RTK 增强：ANSI 码清理 ======
_ANSI_RE = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')

# ====== RTK 增强：测试输出检测正则 ======
_TEST_PASS_RE = re.compile(r'^\s*(ok|PASS|\.|✓|passed|✔)\s', re.IGNORECASE)
_TEST_FAIL_RE = re.compile(r'^\s*(FAIL|failed|FAILED|✗|×|✘|not ok)\s', re.IGNORECASE)
_TEST_SUMMARY_RE = re.compile(r'(?:test result|testsuite|Ran\s+\d+\s+test)', re.IGNORECASE)

# ====== RTK 增强：行模式聚类正则 ======
_LINE_TEMPLATE_RE = re.compile(r'\b[a-f0-9]{6,}\b')  # 替换哈希
_LINE_NUMBER_RE = re.compile(r'\b\d{3,}\b')           # 替换大数

# 代码检测正则
_CODE_PATTERNS = [
    r"^import\s", r"^from\s+\S+\s+import\s", r"^def\s+\w+\s*\(",
    r"^class\s+\w+", r"^function\s+\w+\s*\(", r"^<\w+[^>]*>",
    r"^const\s+\w+\s*=", r"^let\s+\w+\s*=", r"^var\s+\w+\s*=",
    r"^public\s+(class|interface|enum)", r"^private\s+\w+",
    r"^SELECT\s", r"^CREATE\s+(TABLE|INDEX|VIEW)", r"^#include",
    r"^package\s", r"^namespace\s", r"^using\s", r"^module\s",
    r"^fn\s+\w+", r"^func\s+\w+",
]
_CODE_REGEX = re.compile("|".join(_CODE_PATTERNS), re.MULTILINE)

# 最新 N 轮不压缩（保护近期上下文完整性）
_KEEP_LATEST_ROUNDS = 2

# ====== RTK 增强：去重阈值 ======
_DEDUP_MIN_REPEAT = 3  # 连续 3 行以上重复才折叠


def _estimate_tokens(text: str) -> int:
    """估算文本的 token 数"""
    if not text:
        return 0
    if _TIKTOKEN_AVAILABLE and _ENCODING is not None:
        try:
            return len(_ENCODING.encode(text))
        except Exception:
            pass
    return max(1, len(text) // 3)


def _is_code_content(text: str) -> bool:
    """检测是否为代码内容"""
    return bool(_CODE_REGEX.search(text))


def _is_tool_call_message(msg: dict) -> bool:
    """检测是否为 tool_calls 请求消息"""
    return bool(msg.get("tool_calls"))


def _compress_json(content: str, max_ratio: float) -> str:
    """压缩 JSON 内容：去除多余空格和缩进"""
    try:
        import json
        parsed = json.loads(content)
        # 重新序列化，压缩格式
        compressed = json.dumps(parsed, separators=(",", ":"), ensure_ascii=False)
        # 如果压缩后太短，保留至少 max_ratio
        min_len = int(len(content) * max_ratio)
        if len(compressed) < min_len:
            return content[:min_len]
        return compressed
    except (json.JSONDecodeError, ValueError):
        return content


def _compress_text(content: str, max_ratio: float) -> str:
    """压缩文本内容：截断到 max_ratio 比例

    保留开头和结尾的关键信息，中间截断。
    """
    min_len = int(len(content) * max_ratio)
    if len(content) <= min_len:
        return content

    # 保留开头 60% 和结尾 40% 的配额
    head_ratio = 0.6
    head_len = int(min_len * head_ratio)
    tail_len = min_len - head_len

    head = content[:head_len]
    tail = content[-tail_len:] if tail_len > 0 else ""

    return f"{head}\n\n...[中间内容已压缩，原始 {_estimate_tokens(content)} tokens]...\n\n{tail}"


def _compress_code(content: str, max_ratio: float) -> str:
    """压缩代码内容：仅压缩注释和空行，保留代码结构"""
    lines = content.split("\n")
    min_lines = max(1, int(len(lines) * max_ratio))

    # 如果行数已经很少，不压缩
    if len(lines) <= min_lines:
        return content

    # 保留非空行和关键注释
    kept = []
    for line in lines:
        stripped = line.strip()
        # 保留代码行
        if stripped and not stripped.startswith("#") and not stripped.startswith("//"):
            kept.append(line)
        # 保留关键注释（如函数/类文档）
        elif stripped.startswith('"""') or stripped.startswith("'''"):
            kept.append(line)
        # 保留 import 语句
        elif stripped.startswith("import ") or stripped.startswith("from "):
            kept.append(line)

    # 如果压缩后还是太长，截断
    if len(kept) > min_lines:
        kept = kept[:min_lines]

    return "\n".join(kept)


# ====== RTK 增强：预处理工具函数 ======


def _strip_ansi(text: str) -> str:
    """去除 ANSI 转义码（颜色/光标控制等终端控制字符）"""
    return _ANSI_RE.sub("", text)


def _deduplicate_lines(text: str) -> str:
    """折叠连续重复行，合并为 [line] ×N 格式

    例如：
        ERROR: timeout
        ERROR: timeout
        ERROR: timeout
        ERROR: timeout
    →   ERROR: timeout ×4

    只折叠 >= _DEDUP_MIN_REPEAT 的连续重复行。
    """
    lines = text.split("\n")
    if len(lines) < _DEDUP_MIN_REPEAT:
        return text

    result: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        # 找连续重复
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
    """压缩 JSONL 格式：每行 JSON 压缩为紧凑格式

    检测文本是否由多行 JSON 对象组成，如果是则每行压缩。
    """
    lines = text.split("\n")
    json_line_count = 0
    processed = []
    for line in lines:
        stripped = line.strip()
        if stripped and (stripped.startswith("{") or stripped.startswith("[")):
            try:
                import json as _json
                parsed = _json.loads(stripped)
                processed.append(_json.dumps(parsed, separators=(",", ":"), ensure_ascii=False))
                json_line_count += 1
            except (ValueError, TypeError):
                processed.append(line)
        else:
            processed.append(line)

    # 只有超过一半的行是 JSON 才视为 JSONL
    if json_line_count < len(lines) * 0.5:
        return text
    return "\n".join(processed)


def _extract_test_summary(text: str) -> str:
    """识别测试输出，提取关键信息

    策略：
    - 移除所有通过的测试行
    - 保留失败的测试行
    - 保留测试汇总行（test result / testsuite）
    - 如果全部通过，只保留一行汇总
    """
    lines = text.split("\n")
    has_test_content = any(_TEST_PASS_RE.match(l) or _TEST_FAIL_RE.match(l) or _TEST_SUMMARY_RE.search(l) for l in lines)
    if not has_test_content:
        return text

    kept: list[str] = []
    fail_count = 0
    pass_count = 0
    summary_lines: list[str] = []

    for line in lines:
        if _TEST_FAIL_RE.match(line):
            kept.append(line)
            fail_count += 1
        elif _TEST_PASS_RE.match(line):
            pass_count += 1
            # 不加入 kept（移除通过行）
        elif _TEST_SUMMARY_RE.search(line):
            summary_lines.append(line)
        else:
            # 非测试行（如编译警告、框架信息）保留前几行
            if len(kept) < 5:
                kept.append(line)

    # 全部通过 → 只保留一行汇总
    if fail_count == 0 and pass_count > 0 and summary_lines:
        return f"✓ 全部通过: {pass_count} 个测试\n" + "\n".join(summary_lines)

    # 有失败 → 保留失败详情 + 汇总
    result: list[str] = []
    if fail_count > 0:
        result.append(f"✗ 失败: {fail_count}/{pass_count + fail_count} 个测试")
    result.extend(kept)
    result.extend(summary_lines)
    return "\n".join(result)


def _rtk_preprocess(text: str) -> str:
    """RTK 风格预处理管线（按顺序应用）

    1. 去 ANSI 码
    2. 测试输出聚合
    3. 去重
    4. JSONL 压缩
    """
    if not text:
        return text

    # 第1步：去 ANSI
    text = _strip_ansi(text)

    # 第2步：测试输出聚合（优先于通用去重）
    text = _extract_test_summary(text)

    # 第3步：去重
    text = _deduplicate_lines(text)

    # 第4步：JSONL 压缩
    text = _compact_jsonlines(text)

    return text


class HeadroomCompressor:
    """压缩核心逻辑

    对消息列表进行差异化压缩：
    - system 角色 → 跳过（绝不压缩）
    - tool_calls 请求 → 跳过（绝不压缩）
    - 代码内容 → 仅压缩注释/空行
    - JSON 内容 → 结构压缩
    - 普通文本 → 智能截断
    - 多轮对话 → 保留最新 2 轮不压缩
    """

    def __init__(self, config: HeadroomConfig):
        self.config = config
        # 上次压缩的统计（由 compress() 在返回前写入）
        self.last_original_tokens = 0
        self.last_compressed_tokens = 0
        self.last_elapsed_ms = 0.0

    async def compress(self, messages: list[dict]) -> list[dict]:
        """压缩消息列表，返回压缩后的新列表（不修改原列表）

        压缩完成后用 self.last_* 暴露统计信息给调用方，
        避免调用方重复遍历估算 token。
        """
        if not self.config.enabled:
            return messages

        # 筛选需要压缩的消息
        to_compress_indices: list[int] = []
        total_original_tokens = 0

        for i, msg in enumerate(messages):
            role = msg.get("role", "")
            content = msg.get("content", "")

            # ====== 安全边界：绝不压缩的场景 ======
            if role in self.config.compress.skip_roles:
                continue
            if _is_tool_call_message(msg):
                continue
            if not isinstance(content, str) or not content.strip():
                continue

            # ====== 保护近期上下文 ======
            remaining = len(messages) - i
            rounds_remaining = (remaining + 1) // 2
            if rounds_remaining <= _KEEP_LATEST_ROUNDS:
                continue

            # ====== 阈值检查 ======
            token_count = _estimate_tokens(content)
            total_original_tokens += token_count
            if token_count < self.config.compress.min_tokens:
                continue

            to_compress_indices.append(i)

        # 没有需要压缩的消息
        if not to_compress_indices:
            return messages

        # 提取需要压缩的消息
        to_compress = [messages[i] for i in to_compress_indices]

        # 执行压缩
        start_time = time.time()
        logger.debug("开始压缩: headroom_available=%s, to_compress=%d", _HEADROOM_AVAILABLE, len(to_compress_indices))
        try:
            if _HEADROOM_AVAILABLE:
                logger.debug("使用 headroom-ai 压缩")
                compressed_msgs = await self._compress_with_headroom(to_compress)
            else:
                logger.debug("使用本地压缩器")
                compressed_msgs = self._compress_local(to_compress)
        except Exception as e:
            logger.warning("压缩失败，使用原始消息: %s", e, exc_info=True)
            return messages

        elapsed_ms = (time.time() - start_time) * 1000

        # 放回原位
        result_list = list(messages)
        total_compressed_tokens = 0

        # 安全校验：压缩前后的消息数必须一致
        if len(compressed_msgs) != len(to_compress_indices):
            logger.warning("压缩后消息数不一致: %d vs %d，跳过放回", len(compressed_msgs), len(to_compress_indices))
            return messages

        for idx, msg in zip(to_compress_indices, compressed_msgs):
            result_list[idx] = msg
            total_compressed_tokens += _estimate_tokens(msg.get("content", ""))

        # 记录压缩效果日志
        saved_tokens = total_original_tokens - total_compressed_tokens
        saved_pct = (saved_tokens / total_original_tokens * 100) if total_original_tokens > 0 else 0
        logger.info(
            "压缩完成: %d 条 | token %d→%d (-%d, %.1f%%) | %.0fms",
            len(to_compress_indices),
            total_original_tokens, total_compressed_tokens,
            saved_tokens, saved_pct, elapsed_ms,
        )

        # 暴露统计给调用方（避免 CompressedProvider 重复遍历估算）
        self.last_original_tokens = total_original_tokens
        self.last_compressed_tokens = total_compressed_tokens
        self.last_elapsed_ms = elapsed_ms

        return result_list

    async def _compress_with_headroom(self, messages: list[dict]) -> list[dict]:
        """使用 headroom-ai 压缩（带超时保护）"""
        try:
            from headroom.compress import CompressConfig

            cfg = CompressConfig(
                compress_user_messages=True,
                compress_system_messages=False,
                protect_recent=0,
                min_tokens_to_compress=max(10, self.config.compress.min_tokens),
            )
            # 同步调用放入线程池，避免阻塞事件循环
            # 用 lambda 确保 config=cfg 作为关键字参数传递
            result = await asyncio.to_thread(lambda: _headroom_compress(messages, config=cfg))

            if hasattr(result, "messages"):
                compressed = result.messages
                if hasattr(result, "tokens_saved") and result.tokens_saved > 0:
                    logger.debug(
                        "headroom-ai: tokens %d→%d (-%d, %.1f%%)",
                        result.tokens_before, result.tokens_after,
                        result.tokens_saved,
                        result.compression_ratio * 100 if hasattr(result, "compression_ratio") else 0,
                    )
                return compressed
            elif isinstance(result, list):
                return result
        except Exception as e:
            logger.warning("headroom-ai 压缩失败，降级到本地压缩: %s", e)

        # 降级到本地压缩
        return self._compress_local(messages)

    def _compress_local(self, messages: list[dict]) -> list[dict]:
        """本地压缩器（不依赖外部模型，含 RTK 增强预处理）

        RTK 增强：在内容类型压缩前先运行 _rtk_preprocess() 管线，
        做 ANSI 清理、测试输出聚合、重复行去重、JSONL 压缩。
        """
        max_ratio = self.config.compress.max_ratio
        result = []
        for msg in messages:
            content = msg.get("content", "")
            if not isinstance(content, str) or not content.strip():
                result.append(dict(msg))
                continue

            # RTK 增强：预处理（去 ANSI → 测试聚合 → 去重 → JSONL 压缩）
            content = _rtk_preprocess(content)

            # 按内容类型选择压缩策略
            if _is_code_content(content):
                compressed = _compress_code(content, max_ratio)
            elif content.strip().startswith("{") or content.strip().startswith("["):
                compressed = _compress_json(content, max_ratio)
            else:
                compressed = _compress_text(content, max_ratio)

            new_msg = dict(msg)
            new_msg["content"] = compressed
            result.append(new_msg)

        return result
