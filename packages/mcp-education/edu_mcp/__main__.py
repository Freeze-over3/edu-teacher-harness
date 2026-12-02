"""``python -m edu_mcp`` 入口：由 harness 的 MCP 客户端以 stdio 子进程拉起。"""

from __future__ import annotations

import sys

from .server import main

if __name__ == "__main__":
    sys.exit(main())
