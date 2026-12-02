"""钉钉家校本适配：在接口权限开通后发布/查询作业。

依赖 scope：
- qyapi_edu_homework_write
- qyapi_edu_homework_read
未开通时调用会返回 60011，前端应提示去开放平台申请。
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request

from app.core.config import Settings
from app.core.errors import AppError, BadRequest

_TOKEN_CACHE: dict[str, tuple[str, float]] = {}


def token(settings: Settings) -> str:
    if not settings.dingtalk_app_key or not settings.dingtalk_app_secret:
        raise BadRequest("未配置钉钉 appKey/appSecret", code="dingtalk_not_configured")
    cached = _TOKEN_CACHE.get(settings.dingtalk_app_key)
    if cached and cached[1] > time.time() + 60:
        return cached[0]
    url = "https://oapi.dingtalk.com/gettoken?" + urllib.parse.urlencode(
        {"appkey": settings.dingtalk_app_key, "appsecret": settings.dingtalk_app_secret}
    )
    try:
        with urllib.request.urlopen(url, timeout=15) as response:
            data = json.loads(response.read())
    except (urllib.error.URLError, TimeoutError) as exc:
        raise AppError(502, "dingtalk_unreachable", f"钉钉不可达：{type(exc).__name__}") from exc
    if data.get("errcode") != 0:
        raise AppError(502, "dingtalk_token_failed", f"获取钉钉 token 失败：{data.get('errmsg')}")
    value = str(data["access_token"])
    _TOKEN_CACHE[settings.dingtalk_app_key] = (value, time.time() + int(data.get("expires_in", 7200)))
    return value


def _post(settings: Settings, path: str, payload: dict) -> dict:
    access_token = token(settings)
    url = "https://oapi.dingtalk.com" + path + "?" + urllib.parse.urlencode({"access_token": access_token})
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
        raise AppError(502, "dingtalk_unreachable", f"钉钉不可达：{type(exc).__name__}") from exc
    if data.get("errcode") != 0:
        hint = str(data.get("sub_msg") or data.get("errmsg") or "")
        if data.get("sub_code") == "60011":
            raise AppError(403, "dingtalk_scope_missing", "钉钉家校本接口权限未开通：" + hint)
        raise AppError(502, "dingtalk_failed", "钉钉返回：" + hint)
    return data


def create_homework(settings: Settings, payload: dict) -> dict:
    class_id = payload.get("class_id")
    teacher_userid = str(payload.get("teacher_userid") or settings.dingtalk_teacher_userid or "")
    title = str(payload.get("title") or "").strip()
    content = str(payload.get("content") or "").strip()
    if not class_id or not teacher_userid or not title:
        raise BadRequest("缺少 class_id、teacher_userid 或 title", code="missing_field")
    body = {
        "class_id": int(class_id) if str(class_id).isdigit() else class_id,
        "teacher_userid": teacher_userid,
        "title": title[:64],
        "content": content[:4000],
    }
    data = _post(settings, "/topapi/edu/homework/create", body)
    result = data.get("result") or {}
    return {"homework_id": result.get("hw_id") or result.get("homework_id"), "raw": result}


def query_homework(settings: Settings, homework_id) -> dict:
    data = _post(settings, "/topapi/edu/homework/query", {"hw_id": int(homework_id) if str(homework_id).isdigit() else homework_id})
    return data.get("result") or {}
