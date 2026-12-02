"""进程内路径：迁移脚本目录。

任何代码都不拼绝对路径，一律从这里取；容器化时只需挂载数据目录。
"""

from __future__ import annotations

from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parent.parent
MIGRATIONS_DIR = PACKAGE_ROOT / "migrations"

__all__ = ["MIGRATIONS_DIR", "PACKAGE_ROOT"]
