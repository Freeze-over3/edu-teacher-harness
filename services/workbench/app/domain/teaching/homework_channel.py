"""作业外发渠道：manual / 钉钉群机器人 / 企业微信群机器人。

只负责把教师确认过的一条作业通知发出去；不发送答案、不发送学生个人信息。
群机器人不能接收学生提交，回收仍由教师上传/录入完成；要自动回收需要学校自建应用接口。
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
import urllib.error
import urllib.request
from typing import Protocol
from urllib.parse import quote_plus

from app.core.config import Settings
from app.core.errors import AppError, BadRequest

MANUAL = "manual"
DINGTALK = "dingtalk"
WECOM = "wecom"


class HomeworkChannel(Protocol):
    name: str

    def publish(self, *, delivery: dict) -> dict: ...


class ManualChannel:
    name = MANUAL

    def publish(self, *, delivery: dict) -> dict:
        return {
            "status": "recorded",
            "external_ref": "",
            "note": "未配置外发渠道；只记录发布，未发送给任何平台",
        }


def _post_json(url: str, payload: dict, timeout: int = 15) -> dict:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(url, data=data, method="POST", headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8", "replace")
    except (urllib.error.URLError, TimeoutError) as exc:
        raise AppError(502, "channel_unreachable", f"外发渠道不可达：{type(exc).__name__}") from exc
    try:
        result = json.loads(body or "{}")
    except ValueError as exc:
        raise AppError(502, "channel_bad_response", "外发渠道返回了非 JSON 结果") from exc
    code = result.get("errcode", result.get("code", 0))
    if code not in (0, "0"):
        raise AppError(502, "channel_rejected", f"外发渠道拒绝：{result.get('errmsg') or result.get('message') or code}")
    return result


class DingTalkChannel:
    """钉钉群自定义机器人：只发群通知。"""

    name = DINGTALK

    def __init__(self, webhook: str, secret: str = "") -> None:
        self.webhook = webhook
        self.secret = secret

    def publish(self, *, delivery: dict) -> dict:
        message = delivery.get("message") or {}
        text = message.get("markdown") or ""
        if not text:
            raise BadRequest("作业通知内容为空", code="empty_message")
        url = self.webhook
        if self.secret:
            stamp = str(round(time.time() * 1000))
            signature = base64.b64encode(
                hmac.new(self.secret.encode("utf-8"), f"{stamp}\n{self.secret}".encode("utf-8"), hashlib.sha256).digest()
            ).decode("utf-8")
            url += f"&timestamp={stamp}&sign={quote_plus(signature)}"
        _post_json(url, {"msgtype": "markdown", "markdown": {"title": message.get("title") or "作业通知", "text": text}})
        return {"status": "sent", "external_ref": "", "note": "已发送到钉钉群"}


class DingTalkRelayChannel:
    """钉钉群机器人：由中心服务器转发，教师机不需要在机器人 IP 白名单。"""

    name = "dingtalk_group"

    def __init__(self, settings: Settings, webhook: str, secret: str = "") -> None:
        self.settings = settings
        self.webhook = webhook
        self.secret = secret

    def publish(self, *, delivery: dict) -> dict:
        content = (delivery.get("message") or {}).get("markdown") or ""
        data = json.dumps({"webhook": self.webhook, "secret": self.secret, "content": content}, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            (self.settings.center_url or "").rstrip("/") + "/api/channels/dingtalk/group",
            data=data,
            method="POST",
            headers={"Content-Type": "application/json", "Authorization": "Bearer " + (self.settings.token or "")},
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                json.loads(response.read() or b"{}")
        except (urllib.error.URLError, TimeoutError) as exc:
            raise AppError(502, "dingtalk_unreachable", f"钉钉群机器人不可达：{type(exc).__name__}") from exc
        return {"status": "sent", "external_ref": "", "note": "已发到钉钉班级群"}


class DingTalkHomeworkChannel:
    """钉钉家校本通道：调用中心发布作业，家长在钉钉家校本提交。"""

    name = "dingtalk_homework"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def publish(self, *, delivery: dict) -> dict:
        class_id = (getattr(self.settings, "dingtalk_class_id", "") or "").strip()
        teacher = (getattr(self.settings, "dingtalk_teacher_userid", "") or "").strip()
        if not class_id or not teacher:
            raise BadRequest("未配置钉钉班级或教师 userid", code="dingtalk_not_configured")
        content = (delivery.get("message") or {}).get("markdown") or ""
        if len(content) > 4000:
            raise BadRequest("钉钉家校本的作业正文上限为 4000 字，请缩短内容或发布到班级端。", code="dingtalk_content_too_long")
        data = json.dumps({
            "class_id": class_id,
            "teacher_userid": teacher,
            "title": str(delivery.get("title") or "作业")[:64],
            "content": content,
        }, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            (self.settings.center_url or "").rstrip("/") + "/api/channels/dingtalk/homework",
            data=data,
            method="POST",
            headers={"Content-Type": "application/json", "Authorization": "Bearer " + (self.settings.token or "")},
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = json.loads(response.read() or b"{}")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")
            raise BadRequest("钉钉家校本发布失败：" + detail[:200], code="dingtalk_failed") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise AppError(502, "dingtalk_unreachable", f"钉钉家校本通道不可达：{type(exc).__name__}") from exc
        homework_id = str(payload.get("homework_id") or "").strip()
        if not homework_id:
            raise AppError(502, "dingtalk_missing_receipt", "钉钉未返回作业编号，请核对家校本发放记录。")
        return {"status": "sent", "external_ref": homework_id, "note": "已发布到钉钉家校本"}


class WeComAppChannel:
    """企业微信应用通道：调用中心服务器发应用消息，secret 不落教师机。"""

    name = "wecom_app"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def publish(self, *, delivery: dict) -> dict:
        recipient = (getattr(self.settings, "wecom_recipient", "") or "").strip()
        if not recipient:
            raise BadRequest("未配置企业微信接收人（EDU_WECOM_TOUSER）", code="missing_touser")
        message = delivery.get("message") or {}
        content = message.get("markdown") or ""
        if not content:
            raise BadRequest("作业通知内容为空", code="empty_message")
        data = json.dumps({"touser": recipient, "content": content}, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            (self.settings.center_url or "").rstrip("/") + "/api/channels/wecom/send",
            data=data,
            method="POST",
            headers={"Content-Type": "application/json", "Authorization": "Bearer " + (self.settings.token or "")},
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = json.loads(response.read() or b"{}")
        except (urllib.error.URLError, TimeoutError) as exc:
            raise AppError(502, "wecom_unreachable", f"企业微信通道不可达：{type(exc).__name__}") from exc
        return {"status": "sent", "external_ref": "", "note": "已通过企业微信应用发送给 " + recipient}


class WeComParentAppChannel:
    """企业微信「学校通知」家长通道：按家长 parent_userid 私发。"""

    name = "wecom_parent_app"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def publish(self, *, delivery: dict) -> dict:
        parents = [str(item) for item in (delivery.get("parent_userids") or []) if str(item).strip()]
        if not parents:
            single = (getattr(self.settings, "wecom_parent_userid", "") or "").strip()
            parents = [single] if single else []
        if not parents:
            raise BadRequest("没有可用的家长 parent_userid", code="missing_parent")
        content = (delivery.get("message") or {}).get("markdown") or ""
        if not content:
            raise BadRequest("作业通知内容为空", code="empty_message")
        data = json.dumps({"parent_userid": parents, "content": content}, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            (self.settings.center_url or "").rstrip("/") + "/api/channels/wecom/send-parent",
            data=data,
            method="POST",
            headers={"Content-Type": "application/json", "Authorization": "Bearer " + (self.settings.token or "")},
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = json.loads(response.read() or b"{}")
        except (urllib.error.URLError, TimeoutError) as exc:
            raise AppError(502, "wecom_unreachable", f"企业微信家长通道不可达：{type(exc).__name__}") from exc
        return _parent_receipt(delivery, parents, payload, "作业正文")


def _parent_receipt(delivery, parents, payload, kind):
    if payload.get("sent") is not True:
        raise AppError(502, "missing_receipt", "学校渠道未提供有效发送回执")
    invalid = payload.get("invalid_parent_userid") or []
    if isinstance(invalid, str):
        invalid = invalid.replace("|",",").split(",")
    failed = sorted(set(parents).intersection(str(v) for v in invalid))
    good = len(parents)-len(failed)
    note = f"{kind}已发送给 {good} 位家长"
    if failed:
        note += f"，{len(failed)} 位未送达：" + "、".join(failed)
    if delivery.get("unsubscribed"):
        note += f"；{delivery['unsubscribed']} 位家长尚未关注学校通知，可能无法收到"
    return {"status": ("partial" if good else "rejected") if failed else "sent", "note":note,
            "external_ref":"", "sent_count":good, "invalid_parent_userid":failed}


class WeComParentFileChannel:
    """学校通知文件通道：生成 Word 作业，家长点开文件看题。"""

    name = "wecom_parent_file"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def publish(self, *, delivery: dict) -> dict:
        from app.domain.teaching.homework_file import build_docx

        parents = [str(item) for item in (delivery.get("parent_userids") or []) if str(item).strip()]
        if not parents:
            single = (getattr(self.settings, "wecom_parent_userid", "") or "").strip()
            parents = [single] if single else []
        if not parents:
            raise BadRequest("没有可用的家长 parent_userid", code="missing_parent")
        content, filename = build_docx(delivery)
        data = json.dumps({
            "parent_userid": parents,
            "filename": filename,
            "content_base64": __import__("base64").b64encode(content).decode("ascii"),
        }, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            (self.settings.center_url or "").rstrip("/") + "/api/channels/wecom/send-parent-file",
            data=data,
            method="POST",
            headers={"Content-Type": "application/json", "Authorization": "Bearer " + (self.settings.token or "")},
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                payload = json.loads(response.read() or b"{}")
        except (urllib.error.URLError, TimeoutError) as exc:
            raise AppError(502, "wecom_unreachable", f"学校通知文件通道不可达：{type(exc).__name__}") from exc
        return _parent_receipt(delivery, parents, payload, "完整 Word 作业文件")


class WeComChannel:
    """企业微信群机器人：只发群通知。"""

    name = WECOM

    def __init__(self, webhook: str) -> None:
        self.webhook = webhook

    def publish(self, *, delivery: dict) -> dict:
        message = delivery.get("message") or {}
        text = message.get("markdown") or ""
        if not text:
            raise BadRequest("作业通知内容为空", code="empty_message")
        _post_json(self.webhook, {"msgtype": "markdown", "markdown": {"content": text}})
        return {"status": "sent", "external_ref": "", "note": "已发送到企业微信群"}


def build_message(delivery: dict) -> dict:
    """家长可见内容：纯文本、带题目、不带答案与学生姓名。"""
    title = str(delivery.get("title") or "作业通知")
    questions = delivery.get("questions") or []
    lines = [
        title,
        f"班级：{delivery.get('class_name') or '—'}    学科：{delivery.get('subject') or '—'}",
        f"范围：{delivery.get('scope') or '—'}    题量：{delivery.get('question_count') or len(questions) or '—'} 题",
        *( ["教师补充作业范围：" + str(delivery.get("extra_scope"))] if delivery.get("extra_scope") else [] ),
        "",
        *(["截止时间：" + delivery["due_at"]] if delivery.get("due_at") else []),
        "题目：",
    ]
    for question in questions:
        stem = str(question.get("stem") or "").strip()
        if stem:
            points = f"（{question['score']:g} 分）" if delivery.get("document_kind") == "exam" else ""
            lines.append(f"{question.get('no', len(lines))}. {stem}{points}")
    if delivery.get("document_kind") == "exam":
        lines.append(f"试卷总分：{round(sum(q['score'] for q in questions),3):g} 分")
    lines.extend([
        "",
        "请学生完成上面的题目，完成后拍照发给班主任，或在班级群回复“已完成”。",
        "本通知不包含答案与学生个人信息。",
    ])
    body = "\n".join(lines)
    return {"title": title, "markdown": body}


_CHANNELS = {MANUAL: ManualChannel}


def get_channel(settings: Settings, name: str = "") -> HomeworkChannel:
    name = (name or getattr(settings, "homework_channel", MANUAL) or MANUAL).strip().lower()
    if name == MANUAL:
        return ManualChannel()
    if name == DINGTALK:
        webhook = (getattr(settings, "dingtalk_webhook", "") or "").strip()
        if not webhook:
            raise BadRequest("未配置钉钉群机器人 webhook", code="channel_not_configured")
        return DingTalkChannel(webhook, (getattr(settings, "dingtalk_secret", "") or "").strip())
    if name == WECOM:
        webhook = (getattr(settings, "wecom_webhook", "") or "").strip()
        if not webhook:
            raise BadRequest("未配置企业微信群机器人 webhook", code="channel_not_configured")
        return WeComChannel(webhook)
    if name == "wecom_app":
        return WeComAppChannel(settings)
    if name == "wecom_parent_app":
        return WeComParentAppChannel(settings)
    if name == "wecom_parent_file":
        return WeComParentFileChannel(settings)
    if name == "dingtalk_homework":
        return DingTalkHomeworkChannel(settings)
    raise BadRequest(f"未知的作业外发渠道：{name}", code="unknown_channel")


__all__ = ["DingTalkChannel", "HomeworkChannel", "ManualChannel", "WeComChannel", "build_message", "get_channel"]
