"""家长消息渠道接口：当前只记录，不真正外发。

未来接钉钉/企微/微信时新增实现并注册到 `get_channel`；消息内容必须先经教师确认，
任何实现都不得自动群发。
"""

from __future__ import annotations

from typing import Protocol

from app.core.config import Settings
from app.core.errors import BadRequest

MANUAL = "manual"


class ParentChannel(Protocol):
    name: str

    def send(self, *, message: dict) -> dict:
        """发送一条家长消息；返回 {status, external_ref, note}。"""


class ManualParentChannel:
    name = MANUAL

    def send(self, *, message: dict) -> dict:
        return {
            "status": "recorded",
            "external_ref": "",
            "note": "未配置家长外发渠道；已记录，未发送给任何平台",
        }


_CHANNELS = {MANUAL: ManualParentChannel}


def get_channel(settings: Settings) -> ParentChannel:
    name = (getattr(settings, "parent_channel", MANUAL) or MANUAL).strip()
    channel = _CHANNELS.get(name)
    if channel is None:
        raise BadRequest(f"未知的家长外发渠道：{name}", code="unknown_channel")
    return channel()


__all__ = ["ManualParentChannel", "ParentChannel", "get_channel"]
