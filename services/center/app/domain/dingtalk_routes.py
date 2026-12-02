"""钉钉家校本接口：发布、查询。"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import Principal, current_principal, get_settings
from app.core.config import Settings
from app.domain import dingtalk_homework, dingtalk_structure

router = APIRouter(prefix="/api/channels/dingtalk", tags=["channels"])


@router.post("/homework")
def create_homework(payload: dict, principal: Principal = Depends(current_principal), settings: Settings = Depends(get_settings)) -> dict:
    return dingtalk_homework.create_homework(settings, payload)


@router.get("/homework/{homework_id}")
def query_homework(homework_id: str, principal: Principal = Depends(current_principal), settings: Settings = Depends(get_settings)) -> dict:
    return dingtalk_homework.query_homework(settings, homework_id)


@router.get("/structure")
def get_structure(principal: Principal = Depends(current_principal), settings: Settings = Depends(get_settings)) -> dict:
    """自动读取校区/学段/年级/班级，供工作台建立映射。"""
    return dingtalk_structure.structure(settings)


@router.post("/group")
def send_group(payload: dict, principal: Principal = Depends(current_principal)) -> dict:
    import base64, hashlib, hmac, json, time, urllib.error, urllib.parse, urllib.request
    from app.core.errors import AppError, BadRequest

    webhook = str(payload.get("webhook") or "").strip()
    secret = str(payload.get("secret") or "").strip()
    content = str(payload.get("content") or "").strip()
    if not webhook.startswith("https://oapi.dingtalk.com/robot/send"):
        raise BadRequest("钉钉群机器人 webhook 不正确", code="bad_webhook")
    if not content:
        raise BadRequest("消息内容为空", code="empty_message")
    if secret:
        timestamp = str(int(time.time() * 1000))
        sign = base64.b64encode(hmac.new(secret.encode(), f"{timestamp}\n{secret}".encode(), hashlib.sha256).digest()).decode()
        webhook += "&timestamp=" + timestamp + "&sign=" + urllib.parse.quote(sign)
    request = urllib.request.Request(
        webhook,
        data=json.dumps({"msgtype": "text", "text": {"content": content[:2000]}}, ensure_ascii=False).encode(),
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
