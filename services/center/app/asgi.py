"""uvicorn 入口：``uvicorn app.asgi:app``。

与 ``app.main.create_app`` 分开，是为了让测试与嵌入方可以自带 Settings 构造应用，
而不会在 import 时创建默认数据目录。
"""

from __future__ import annotations

from app.main import create_app

app = create_app()
