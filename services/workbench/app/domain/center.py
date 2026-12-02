"""校内中心调用：统一超时、统一错误翻译、统一"离线"语义。

教师端不能因为中心抖一下就报 500：所有中心调用都返回 :class:`CenterResult`，
调用方决定是"用本地数据继续"还是"明确告诉教师中心不可用"。这里不做自动重试——
重试属于 DSH 的循环，不属于数据访问层（ADR-0013 D1）。
"""

from __future__ import annotations

from typing import Any

import httpx

from app.api.deps import CenterResult
from app.core.config import Settings


class Center:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def url(self) -> str:
        return self.settings.center_url

    def enabled(self) -> bool:
        return bool(self.settings.center_url)

    def get(self, path: str, token: str, *, params: dict | None = None) -> CenterResult:
        return self._request("GET", path, token, params=params)

    def post(self, path: str, token: str, *, json: dict | None = None, timeout: float | None = None) -> CenterResult:
        return self._request("POST", path, token, json=json, timeout=timeout)

    def post_file(self, path: str, token: str, *, filename: str, data: bytes, timeout: float | None = None) -> CenterResult:
        """上传原始字节；文件名百分号编码，避免非 ASCII header。"""
        from urllib.parse import quote
        return self._request(
            "POST", path, token, content=data,
            headers={"content-type": "application/octet-stream", "x-filename": quote(filename)},
            timeout=timeout,
        )

    def login(self, account: str, password: str) -> CenterResult:
        return self._request(
            "POST",
            "/api/auth/login",
            "",
            json={"account": account, "password": password, "client": "harness"},
            public=True,
        )

    def _request(
        self,
        method: str,
        path: str,
        token: str,
        *,
        params: dict | None = None,
        json: dict | None = None,
        content: bytes | None = None,
        headers: dict | None = None,
        timeout: float | None = None,
        public: bool = False,
    ) -> CenterResult:
        if not self.settings.center_url:
            return CenterResult(False, None, "未配置校内中心地址")
        if not public and not token:
            return CenterResult(False, None, "缺少教师令牌，请联网登录一次")
        request_headers = {"authorization": f"Bearer {token}"} if token else {}
        request_headers.update(headers or {})
        try:
            with httpx.Client(timeout=timeout or self.settings.center_timeout) as client:
                response = client.request(
                    method,
                    f"{self.settings.center_url}{path}",
                    headers=request_headers,
                    params=params,
                    json=json,
                    content=content,
                )
        except httpx.HTTPError as exc:
            return CenterResult(False, None, f"校内中心不可达：{type(exc).__name__}")
        if response.status_code >= 400:
            return CenterResult(False, None, _error_message(response))
        try:
            payload = response.json()
        except ValueError:
            return CenterResult(False, None, "校内中心返回了非 JSON 响应")
        if not isinstance(payload, dict):
            return CenterResult(False, None, "校内中心返回了非对象响应")
        return CenterResult(True, payload, "")


def _error_message(response: httpx.Response) -> str:
    try:
        payload: Any = response.json()
    except ValueError:
        return f"校内中心返回 {response.status_code}"
    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, dict):
            message = str(error.get("message", "")).strip()
            code = str(error.get("code", "")).strip()
            if message:
                return f"{message}（{code}）" if code else message
    return f"校内中心返回 {response.status_code}"


__all__ = ["Center"]
