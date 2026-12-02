"""作业外发渠道：消息内容与渠道选择。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.core.errors import BadRequest
from app.domain.teaching import homework_channel


def _settings(**values):
    base = {
        "homework_channel": "manual",
        "dingtalk_webhook": "",
        "dingtalk_secret": "",
        "wecom_webhook": "",
    }
    base.update(values)
    return SimpleNamespace(**base)


def test_message_contains_scope_but_not_answers():
    message = homework_channel.build_message({
        "title": "作业发放：数学 小数除法",
        "class_name": "五年级（1）班",
        "subject": "数学",
        "scope": "小数除法",
        "question_count": 10,
    })
    assert "小数除法" in message["markdown"]
    assert "五年级（1）班" in message["markdown"]
    assert "答案" not in message["markdown"] or "不包含答案" in message["markdown"]


def test_manual_channel_records_only():
    channel = homework_channel.get_channel(_settings())
    receipt = channel.publish(delivery={"message": {"markdown": "内容"}})
    assert receipt["status"] == "recorded"
    assert "未发送" in receipt["note"]


def test_dingtalk_requires_webhook():
    with pytest.raises(BadRequest):
        homework_channel.get_channel(_settings(homework_channel="dingtalk"))


def test_wecom_channel_selected():
    channel = homework_channel.get_channel(_settings(homework_channel="wecom", wecom_webhook="https://example.invalid/hook"))
    assert channel.name == "wecom"
