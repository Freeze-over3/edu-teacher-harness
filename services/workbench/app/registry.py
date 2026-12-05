"""路由清单：装配顺序即产品顺序（身份 → 配置 → 教学 → 事件）。

新增领域只改这一处；``main`` 不做条件导入，装配结果在测试里可以直接对照。
"""

from __future__ import annotations

from app.api import health
from app.domain import events_routes, knowledge_routes, meetings_routes, recording_routes, state_routes
from app.domain.lesson_prep import routes as lesson_routes
from app.domain.teaching import routes as teaching_routes, lesson_cocreate_routes

ROUTERS = (
    health.router,
    state_routes.router,
    knowledge_routes.router,
    lesson_routes.router,
    recording_routes.router,
    events_routes.router,
    teaching_routes.router,
    lesson_cocreate_routes.router,
    meetings_routes.router,
)

__all__ = ["ROUTERS"]
