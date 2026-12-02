"""企业微信回调：接收消息服务器 URL 验证与消息接收。

只做签名校验、解密、落库；不直接执行业务动作。
凭据来自环境变量：EDU_WECOM_TOKEN、EDU_WECOM_AES_KEY、EDU_WECOM_CORP_ID。
"""

from __future__ import annotations

import base64
import hashlib
import json
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import PlainTextResponse

from app.api.deps import get_db, get_settings
from app.core.config import Settings
from app.core.db import Database
from app.core.errors import BadRequest

router = APIRouter(tags=["wecom"])


def _pkcs7_unpad(data: bytes) -> bytes:
    pad = data[-1]
    if pad < 1 or pad > 32:
        raise ValueError("bad padding")
    return data[:-pad]


def _pkcs7_pad(data: bytes) -> bytes:
    pad = 32 - len(data) % 32
    return data + bytes([pad]) * pad


def _aes_key(encoding_aes_key: str) -> bytes:
    key = base64.b64decode((encoding_aes_key + "=").encode("ascii"))
    if len(key) != 32:
        raise BadRequest("EncodingAESKey 长度不正确", code="bad_aes_key")
    return key


def decrypt(settings: Settings, encrypted: str) -> tuple[str, str]:
    key = _aes_key(settings.wecom_aes_key)
    raw = base64.b64decode(encrypted)
    cipher = Cipher(algorithms.AES(key), modes.CBC(key[:16]))
    decryptor = cipher.decryptor()
    plain = _pkcs7_unpad(decryptor.update(raw) + decryptor.finalize())
    if len(plain) < 20:
        raise ValueError("plaintext too short")
    length = int.from_bytes(plain[16:20], "big")
    message = plain[20:20 + length]
    receive_id = plain[20 + length:].decode("utf-8", "replace")
    return message.decode("utf-8", "replace"), receive_id


def encrypt(settings: Settings, message: str, receive_id: str) -> str:
    key = _aes_key(settings.wecom_aes_key)
    payload = message.encode("utf-8")
    random_prefix = uuid.uuid4().bytes[:16]
    body = random_prefix + len(payload).to_bytes(4, "big") + payload + receive_id.encode("utf-8")
    cipher = Cipher(algorithms.AES(key), modes.CBC(key[:16]))
    encryptor = cipher.encryptor()
    return base64.b64encode(encryptor.update(_pkcs7_pad(body)) + encryptor.finalize()).decode("ascii")


def _signature(token: str, timestamp: str, nonce: str, encrypted: str) -> str:
    values = sorted([token, timestamp, nonce, encrypted])
    return hashlib.sha1("".join(values).encode("utf-8")).hexdigest()


def _parse_xml(text: str) -> dict[str, str]:
    root = ET.fromstring(text)
    result = {}
    for child in root:
        result[child.tag] = child.text or ""
    return result


@router.get("/wecom/callback", response_class=PlainTextResponse)
def verify_callback(
    msg_signature: str = Query(...),
    timestamp: str = Query(...),
    nonce: str = Query(...),
    echostr: str = Query(...),
    settings: Settings = Depends(get_settings),
) -> PlainTextResponse:
    if not settings.wecom_token or not settings.wecom_aes_key:
        raise BadRequest("未配置企业微信回调凭据", code="wecom_not_configured")
    if _signature(settings.wecom_token, timestamp, nonce, echostr) != msg_signature:
        raise BadRequest("签名不匹配", code="bad_signature")
    message, _receive_id = decrypt(settings, echostr)
    return PlainTextResponse(message)


@router.post("/wecom/callback", response_class=PlainTextResponse)
async def receive_callback(
    request: Request,
    msg_signature: str = Query(...),
    timestamp: str = Query(...),
    nonce: str = Query(...),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PlainTextResponse:
    if not settings.wecom_token or not settings.wecom_aes_key:
        raise BadRequest("未配置企业微信回调凭据", code="wecom_not_configured")
    body = (await request.body()).decode("utf-8", "replace")
    outer = _parse_xml(body)
    encrypted = outer.get("Encrypt", "")
    if not encrypted:
        raise BadRequest("缺少 Encrypt", code="missing_encrypt")
    if _signature(settings.wecom_token, timestamp, nonce, encrypted) != msg_signature:
        raise BadRequest("签名不匹配", code="bad_signature")
    plain, receive_id = decrypt(settings, encrypted)
    if settings.wecom_corp_id and receive_id and receive_id != settings.wecom_corp_id:
        raise BadRequest("receiveid 不匹配", code="bad_receive_id")
    try:
        message = _parse_xml(plain)
    except ET.ParseError:
        message = {"raw": plain[:4000]}
    db.execute(
        """INSERT INTO wecom_messages
               (id, msg_type, event, from_user, content, raw, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (
            uuid.uuid4().hex,
            str(message.get("MsgType") or "")[:32],
            str(message.get("Event") or "")[:64],
            str(message.get("FromUserName") or "")[:128],
            json.dumps({key: str(value)[:1000] for key, value in message.items()}, ensure_ascii=False),
            plain[:8000],
            datetime.now().isoformat(timespec="seconds"),
        ),
    )
    return PlainTextResponse("success")
