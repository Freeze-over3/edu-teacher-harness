"""教师工作台文档存储：与源码、工作区分离的结构化目录。

所有生成或导入后需要长期保留的文件都放在 ``data/documents``，按英文模块目录存放。
旧版本使用中文目录，启动时迁移到英文目录。
"""

from __future__ import annotations

import shutil
from pathlib import Path

MODULE_DIRS: dict[str, str] = {
    "lesson": "lesson",
    "knowledge": "knowledge",
    "homework": "homework",
    "meeting": "meeting",
    "class": "class",
    "other": "other",
}

# 旧中文目录 -> 英文目录。迁移后旧目录删除。
LEGACY_DIRS: dict[str, str] = {
    "备课": "lesson",
    "资源中心": "knowledge",
    "作业": "homework",
    "会议": "meeting",
    "班级育人": "class",
    "其他": "other",
}

PERSONAL_LIBRARY = "knowledge/personal"
LESSON_ATTACHMENTS = "lesson/attachments"


def ensure_tree(root: Path) -> None:
    """创建固定一级模块目录；可重复调用。"""
    root.mkdir(parents=True, exist_ok=True)
    for name in MODULE_DIRS.values():
        (root / name).mkdir(parents=True, exist_ok=True)


def module_dir(root: Path, module: str, *parts: str) -> Path:
    """返回模块目录（及子目录），并确保存在。"""
    label = MODULE_DIRS.get(module, MODULE_DIRS["other"])
    path = root / label
    for part in parts:
        path = path / part
    path.mkdir(parents=True, exist_ok=True)
    return path


def personal_library(root: Path) -> Path:
    return module_dir(root, "knowledge", "personal")


def lesson_attachments(root: Path) -> Path:
    return module_dir(root, "lesson", "attachments")


def migrate_layout(root: Path) -> list[tuple[Path, Path]]:
    """把旧中文目录移动到英文目录，返回 (旧路径, 新路径) 供数据库路径迁移。"""
    root.mkdir(parents=True, exist_ok=True)
    moved: list[tuple[Path, Path]] = []
    for old_name, new_name in LEGACY_DIRS.items():
        old = root / old_name
        new = root / new_name
        if not old.is_dir() or old == new:
            continue
        new.mkdir(parents=True, exist_ok=True)
        shutil.copytree(old, new, dirs_exist_ok=True)
        shutil.rmtree(old)
        moved.append((old, new))
    personal_old = root / "knowledge" / "个人库"
    personal_new = root / "knowledge" / "personal"
    if personal_old.is_dir():
        personal_new.mkdir(parents=True, exist_ok=True)
        shutil.copytree(personal_old, personal_new, dirs_exist_ok=True)
        shutil.rmtree(personal_old)
        moved.append((personal_old, personal_new))
    ensure_tree(root)
    return moved


def resolve_under(root: Path, raw: str) -> Path:
    """把路径解析到 root 下；拒绝目录穿越。"""
    value = (raw or "").strip()
    if not value:
        raise ValueError("empty path")
    candidate = Path(value)
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved = candidate.resolve()
    root_resolved = root.resolve()
    if resolved != root_resolved and root_resolved not in resolved.parents:
        raise ValueError("outside documents root")
    return resolved


__all__ = [
    "LEGACY_DIRS",
    "LESSON_ATTACHMENTS",
    "MODULE_DIRS",
    "PERSONAL_LIBRARY",
    "ensure_tree",
    "lesson_attachments",
    "migrate_layout",
    "module_dir",
    "personal_library",
    "resolve_under",
]
