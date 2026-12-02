"""本机服务路径：迁移脚本与内置数据的位置。"""

from __future__ import annotations

from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parent.parent
MIGRATIONS_DIR = PACKAGE_ROOT / "migrations"

__all__ = ["MIGRATIONS_DIR", "PACKAGE_ROOT"]
