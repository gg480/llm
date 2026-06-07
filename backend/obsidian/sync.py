"""Obsidian Vault 同步模块

直接写入 Obsidian Vault 文件系统（不依赖 REST API 插件）。
Vault 路径: D:\001ob\个人\
"""
import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

logger = logging.getLogger("llm-router.obsidian")

VAULT_ROOT = Path("D:/001ob/个人")

NOTEBOOK_DIRS = {
    "project": VAULT_ROOT / "1-项目",
    "domain": VAULT_ROOT / "2-领域",
    "resource": VAULT_ROOT / "3-资源",
    "diary": VAULT_ROOT / "日记",
    "archive": VAULT_ROOT / "4-存档",
    "template": VAULT_ROOT / "模板",
}


def _ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def _frontmatter(title: str, tags: list[str], note_type: str = "note", status: str = "seed", source: str = "") -> str:
    now = datetime.now().strftime("%Y-%m-%d")
    fm = {
        "title": title,
        "created": now,
        "modified": now,
        "tags": tags,
        "type": note_type,
        "status": status,
        "source": source,
    }
    lines = ["---"]
    for k, v in fm.items():
        if isinstance(v, list):
            lines.append(f"{k}: [{', '.join(v)}]")
        else:
            lines.append(f"{k}: {v}")
    lines.append("---\n")
    return "\n".join(lines)


def write_note(title: str, content: str, category: str = "project",
               subdir: str = "", tags: list[str] = None,
               note_type: str = "note", status: str = "seed",
               source: str = "autoRunning") -> Optional[str]:
    """写入笔记到 Obsidian Vault

    Args:
        title: 笔记标题（用作文件名）
        content: Markdown 正文
        category: 分类（project/domain/resource/diary/archive）
        subdir: 子目录（项目名/领域名等）
        tags: 标签列表
        note_type: 笔记类型
        status: 成熟度（seed/growing/evergreen）
        source: 来源

    Returns:
        文件路径（成功）或 None（失败）
    """
    try:
        base_dir = NOTEBOOK_DIRS.get(category)
        if not base_dir:
            logger.error("未知分类: %s", category)
            return None

        target_dir = _ensure_dir(base_dir / subdir) if subdir else base_dir
        filename = f"{title}.md"
        filepath = target_dir / filename

        fm = _frontmatter(title, tags or [], note_type, status, source)
        full_content = fm + content + "\n"

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(full_content)

        logger.info("Obsidian 笔记已写入: %s", filepath)
        return str(filepath)

    except Exception as e:
        logger.exception("写入 Obsidian 笔记失败: %s", e)
        return None


def append_to_note(title: str, section: str, content: str,
                   category: str = "project", subdir: str = "") -> bool:
    """追加内容到已有笔记的指定章节

    如果笔记不存在，先创建。如果章节存在，在章节末尾追加。
    """
    try:
        base_dir = NOTEBOOK_DIRS.get(category)
        if not base_dir:
            return False
        target_dir = _ensure_dir(base_dir / subdir) if subdir else base_dir
        filepath = target_dir / f"{title}.md"

        if not filepath.exists():
            return bool(write_note(title, f"\n## {section}\n\n{content}", category, subdir))

        with open(filepath, "r", encoding="utf-8") as f:
            existing = f.read()

        section_marker = f"## {section}"
        if section_marker in existing:
            existing += f"\n\n### {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n{content}"
        else:
            existing += f"\n\n## {section}\n\n{content}"

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(existing)

        logger.info("Obsidian 笔记已追加: %s § %s", filepath, section)
        return True

    except Exception as e:
        logger.exception("追加 Obsidian 笔记失败: %s", e)
        return False


def write_sprint_review(project_name: str, sprint_id: str,
                        summary: str, metrics: dict, decisions: list[str]) -> Optional[str]:
    """写入 Sprint 复盘笔记"""
    content = f"""## Sprint {sprint_id} 复盘

### 摘要
{summary}

### 指标
"""
    for k, v in metrics.items():
        content += f"- {k}: {v}\n"

    if decisions:
        content += "\n### 关键决策\n"
        for d in decisions:
            content += f"- {d}\n"

    return write_note(
        title=f"{project_name}-Sprint{sprint_id}-复盘",
        content=content,
        category="project",
        subdir=project_name,
        tags=["sprint", "review", project_name.lower()],
        note_type="note",
        status="evergreen",
        source="review-reporter",
    )


def write_decision_adr(project_name: str, adr_id: str,
                       title: str, context: str, decision: str,
                       consequences: str) -> Optional[str]:
    """写入架构决策记录（ADR）"""
    content = f"""## {adr_id}: {title}

### 背景
{context}

### 决策
{decision}

### 影响
{consequences}
"""
    return append_to_note(
        title="架构决策",
        section=f"{adr_id}: {title}",
        content=content,
        category="project",
        subdir=project_name,
    )


def write_daily_note(date_str: str = None, entries: list[str] = None) -> Optional[str]:
    """写入或追加日记"""
    if not date_str:
        date_str = datetime.now().strftime("%Y-%m-%d")
    year, month = date_str.split("-")[0], f"{date_str.split('-')[0]}-{date_str.split('-')[1]}"
    subdir = f"{year}/{month}"
    content = ""
    if entries:
        for entry in entries:
            content += f"- {entry}\n"
    return write_note(
        title=date_str,
        content=content,
        category="diary",
        subdir=subdir,
        tags=["diary"],
        note_type="daily",
        status="seed",
        source="autoRunning",
    )
