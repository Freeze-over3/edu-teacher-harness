"""企业微信应用通道：从中心服务器发应用消息给家长/教师。

凭据只保存在中心环境变量；教师工作台通过中心 API 发送，不接触 secret。
"""

from __future__ import annotations

import base64
import json
import time
import uuid
import urllib.error
import urllib.parse
import urllib.request

from fastapi import APIRouter, Depends

from app.api.deps import Principal, current_principal, get_settings, require_admin
from app.core.config import Settings
from app.core.errors import AppError, BadRequest
from app.domain.knowledge import access_requests  # noqa: F401  (保持模块导入顺序)

router = APIRouter(prefix="/api/channels/wecom", tags=["channels"])

_TOKEN_CACHE: dict[str, tuple[str, float]] = {}


def _get_token(settings: Settings) -> str:
    if not settings.wecom_corp_id or not settings.wecom_secret:
        raise BadRequest("未配置企业微信 corpId/secret", code="wecom_not_configured")
    cached = _TOKEN_CACHE.get(settings.wecom_corp_id)
    if cached and cached[1] > time.time() + 60:
        return cached[0]
    url = "https://qyapi.weixin.qq.com/cgi-bin/gettoken?" + urllib.parse.urlencode(
        {"corpid": settings.wecom_corp_id, "corpsecret": settings.wecom_secret}
    )
    try:
        with urllib.request.urlopen(url, timeout=15) as response:
            data = json.loads(response.read())
    except (urllib.error.URLError, TimeoutError) as exc:
        raise AppError(502, "wecom_unreachable", f"企业微信不可达：{type(exc).__name__}") from exc
    if data.get("errcode") != 0:
        raise AppError(502, "wecom_token_failed", f"获取企业微信 token 失败：{data.get('errmsg')}")
    token = str(data["access_token"])
    _TOKEN_CACHE[settings.wecom_corp_id] = (token, time.time() + int(data.get("expires_in", 7200)))
    return token


def _api_post(settings: Settings, path: str, payload: dict) -> dict:
    token = _get_token(settings)
    url = "https://qyapi.weixin.qq.com" + path + "?" + urllib.parse.urlencode({"access_token": token})
    request = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            data = json.loads(response.read())
    except (urllib.error.URLError, TimeoutError) as exc:
        raise AppError(502, "wecom_unreachable", f"企业微信不可达：{type(exc).__name__}") from exc
    if data.get("errcode") != 0:
        raise AppError(502, "wecom_send_failed", f"企业微信返回：{data.get('errmsg')}")
    return data


@router.post("/send")
def send_message(payload: dict, principal: Principal = Depends(current_principal), settings: Settings = Depends(get_settings)) -> dict:
    content = str(payload.get("content") or "").strip()
    if not content:
        raise BadRequest("消息内容为空", code="empty_message")
    recipients = payload.get("touser") or settings.wecom_default_touser
    if not recipients:
        raise BadRequest("未指定接收人（touser）", code="missing_touser")
    if isinstance(recipients, list):
        recipients = "|".join(str(item) for item in recipients)
    if not settings.wecom_agent_id:
        raise BadRequest("未配置企业微信 agentId", code="wecom_not_configured")
    _api_post(settings, "/cgi-bin/message/send", {
        "touser": recipients,
        "msgtype": "text",
        "agentid": int(settings.wecom_agent_id),
        "text": {"content": content[:2000]},
    })
    return {"sent": True, "touser": recipients}


@router.get("/users")
def list_users(principal: Principal = Depends(require_admin), settings: Settings = Depends(get_settings)) -> dict:
    token = _get_token(settings)
    url = "https://qyapi.weixin.qq.com/cgi-bin/user/simplelist?" + urllib.parse.urlencode(
        {"access_token": token, "department_id": 1}
    )
    try:
        with urllib.request.urlopen(url, timeout=15) as response:
            data = json.loads(response.read())
    except (urllib.error.URLError, TimeoutError) as exc:
        raise AppError(502, "wecom_unreachable", f"企业微信不可达：{type(exc).__name__}") from exc
    if data.get("errcode") != 0:
        raise AppError(502, "wecom_users_failed", f"企业微信返回：{data.get('errmsg')}")
    return {"items": data.get("userlist", [])}


@router.post("/send-parent")
def send_parent_message(payload: dict, principal: Principal = Depends(current_principal), settings: Settings = Depends(get_settings)) -> dict:
    """通过「学校通知」接口私发家长（需要应用在家长可使用的应用列表）。"""
    content = str(payload.get("content") or "").strip()
    if not content:
        raise BadRequest("消息内容为空", code="empty_message")
    parents = payload.get("parent_userid") or []
    if isinstance(parents, str):
        parents = [parents]
    parents = [str(item) for item in parents if str(item).strip()]
    if not parents:
        raise BadRequest("未指定家长 parent_userid", code="missing_parent")
    if not settings.wecom_agent_id:
        raise BadRequest("未配置企业微信 agentId", code="wecom_not_configured")
    result = _api_post(settings, "/cgi-bin/externalcontact/message/send", {
        "to_parent_userid": parents,
        "msgtype": "text",
        "agentid": int(settings.wecom_agent_id),
        "text": {"content": content[:2000]},
    })
    return {
        "sent": True,
        "invalid_parent_userid": result.get("invalid_parent_userid", []),
        "invalid_student_userid": result.get("invalid_student_userid", []),
    }


def _departments(settings: Settings) -> dict[int, dict]:
    token = _get_token(settings)
    url = "https://qyapi.weixin.qq.com/cgi-bin/school/department/list?" + urllib.parse.urlencode({"access_token": token})
    try:
        with urllib.request.urlopen(url, timeout=20) as response:
            data = json.loads(response.read())
    except (urllib.error.URLError, TimeoutError) as exc:
        raise AppError(502, "wecom_unreachable", f"企业微信不可达：{type(exc).__name__}") from exc
    if data.get("errcode") != 0:
        raise AppError(502, "wecom_departments_failed", f"企业微信返回：{data.get('errmsg')}")
    return {int(item["id"]): item for item in data.get("departments", [])}


def _class_path(departments: dict[int, dict], department_id: int) -> str:
    names: list[str] = []
    current = departments.get(int(department_id))
    guard = 0
    while current is not None and guard < 8:
        names.append(str(current.get("name") or ""))
        parent = current.get("parentid")
        current = departments.get(int(parent)) if parent not in (None, 0) else None
        guard += 1
    return " ".join(reversed([name for name in names if name]))


@router.get("/students")
def school_students(department_id: int = 1, principal: Principal = Depends(current_principal), settings: Settings = Depends(get_settings)) -> dict:
    token = _get_token(settings)
    url = "https://qyapi.weixin.qq.com/cgi-bin/school/user/list?" + urllib.parse.urlencode(
        {"access_token": token, "department_id": department_id, "fetch_child": 1}
    )
    try:
        with urllib.request.urlopen(url, timeout=20) as response:
            data = json.loads(response.read())
    except (urllib.error.URLError, TimeoutError) as exc:
        raise AppError(502, "wecom_unreachable", f"企业微信不可达：{type(exc).__name__}") from exc
    if data.get("errcode") != 0:
        raise AppError(502, "wecom_students_failed", f"企业微信返回：{data.get('errmsg')}")
    departments = _departments(settings)
    items = []
    for student in data.get("students", []):
        departments_ids = student.get("department") or []
        class_name = _class_path(departments, int(departments_ids[0])) if departments_ids else ""
        items.append({**student, "class_name": class_name})
    return {"items": items}


def _upload_media(settings: Settings, filename: str, content: bytes) -> str:
    token = _get_token(settings)
    boundary = "----wecom" + uuid.uuid4().hex
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="media"; filename="{filename}"\r\n'
        "Content-Type: application/octet-stream\r\n\r\n"
    ).encode("utf-8") + content + f"\r\n--{boundary}--\r\n".encode("utf-8")
    request = urllib.request.Request(
        "https://qyapi.weixin.qq.com/cgi-bin/media/upload?" + urllib.parse.urlencode({"access_token": token, "type": "file"}),
        data=body,
        method="POST",
        headers={"Content-Type": "multipart/form-data; boundary=" + boundary},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.loads(response.read())
    except (urllib.error.URLError, TimeoutError) as exc:
        raise AppError(502, "wecom_unreachable", f"企业微信文件上传失败：{type(exc).__name__}") from exc
    if data.get("errcode") != 0 or not data.get("media_id"):
        raise AppError(502, "wecom_upload_failed", f"企业微信文件上传失败：{data.get('errmsg')}")
    return str(data["media_id"])


@router.post("/send-parent-file")
def send_parent_file(payload: dict, principal: Principal = Depends(current_principal), settings: Settings = Depends(get_settings)) -> dict:
    """把作业文件通过学校通知发给家长；家长点开文件即可看题。"""
    parents = payload.get("parent_userid") or []
    if isinstance(parents, str):
        parents = [parents]
    parents = [str(item) for item in parents if str(item).strip()]
    filename = str(payload.get("filename") or "作业.docx")[:120]
    try:
        content = base64.b64decode(str(payload.get("content_base64") or ""))
    except ValueError:
        raise BadRequest("文件内容不是合法 base64", code="bad_file") from None
    if not parents or not content:
        raise BadRequest("缺少家长或文件内容", code="missing_file")
    if len(content) > 15 * 1024 * 1024:
        raise BadRequest("文件超过 15MB", code="file_too_large")
    media_id = _upload_media(settings, filename, content)
    result = _api_post(settings, "/cgi-bin/externalcontact/message/send", {
        "to_parent_userid": parents,
        "msgtype": "file",
        "agentid": int(settings.wecom_agent_id),
        "file": {"media_id": media_id},
    })
    return {
        "sent": True,
        "invalid_parent_userid": result.get("invalid_parent_userid", []),
        "filename": filename,
    }


@router.post("/dingtalk/group")
def send_dingtalk_group(payload: dict, principal: Principal = Depends(current_principal)) -> dict:
    """由中心服务器转发钉钉群机器人消息，避免教师机 IP 不在机器人白名单。"""
    webhook = str(payload.get("webhook") or "").strip()
    secret = str(payload.get("secret") or "").strip()
    content = str(payload.get("content") or "").strip()
    if not webhook.startswith("https://oapi.dingtalk.com/robot/send"):
        raise BadRequest("钉钉群机器人 webhook 不正确", code="bad_webhook")
    if not content:
        raise BadRequest("消息内容为空", code="empty_message")
    if secret:
        timestamp = str(int(time.time() * 1000))
        sign = base64.b64encode(
            __import__("hmac").new(secret.encode("utf-8"), f"{timestamp}\n{secret}".encode("utf-8"), __import__("hashlib").sha256).digest()
        ).decode("ascii")
        webhook += "&timestamp=" + timestamp + "&sign=" + urllib.parse.quote(sign)
    request = urllib.request.Request(
        webhook,
        data=json.dumps({"msgtype": "text", "text": {"content": content[:2000]}}, ensure_ascii=False).encode("utf-8"),
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            data = json.loads(response.read())
    except (urllib.error.URLError, TimeoutError) as exc:
        raise AppError(502, "dingtalk_unreachable", f"钉钉群机器人不可达：{type(exc).__name__}") from exc
    if data.get("errcode") != 0:
        raise AppError(502, "dingtalk_group_failed", "钉钉群机器人返回：" + str(data.get("errmsg")))
    return {"sent": True}
