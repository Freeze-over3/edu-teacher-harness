"""云端 API 的极简客户端。

只用标准库：MCP server 会被 harness 以子进程方式拉起，依赖越少启动越快、
越不容易在教师的机器上因为缺包而失败。
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass


class CloudError(RuntimeError):
    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


@dataclass
class CloudClient:
    base_url: str
    token: str
    timeout: float = 20.0

    @classmethod
    def from_env(cls) -> "CloudClient":
        base_url = os.environ.get("EDU_API_URL", "http://127.0.0.1:8810").rstrip("/")
        token = os.environ.get("EDU_TOKEN", "").strip()
        token_file = os.environ.get("EDU_TOKEN_FILE", "").strip()
        if not token and token_file:
            try:
                with open(token_file, encoding="utf-8") as handle:
                    token = handle.read().strip()
            except OSError:
                token = ""
        try:
            timeout = float(os.environ.get("EDU_API_TIMEOUT", "20"))
        except (TypeError, ValueError):
            timeout = 20.0
        return cls(base_url=base_url, token=token, timeout=timeout)

    def get(self, path: str, params: dict | None = None) -> dict:
        url = self.base_url + path
        if params:
            clean = {key: value for key, value in params.items() if value is not None}
            if clean:
                url += "?" + urllib.parse.urlencode(clean)
        return self._json("GET", url)

    def post(self, path: str, payload: dict) -> dict:
        return self._json("POST", self.base_url + path, payload)

    def get_bytes(self, path: str) -> bytes:
        request = urllib.request.Request(self.base_url + path, method="GET", headers=self._headers())
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            raise self._error(exc) from exc
        except urllib.error.URLError as exc:
            raise CloudError(0, "network_error", f"无法连接云端服务：{exc.reason}") from exc

    def _json(self, method: str, url: str, payload: dict | None = None) -> dict:
        body = None
        headers = self._headers()
        if payload is not None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json; charset=utf-8"
        request = urllib.request.Request(url, data=body, method=method, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read()
        except urllib.error.HTTPError as exc:
            raise self._error(exc) from exc
        except urllib.error.URLError as exc:
            raise CloudError(0, "network_error", f"无法连接云端服务：{exc.reason}") from exc
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            raise CloudError(0, "invalid_response", "云端返回了无法解析的内容") from exc

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    @staticmethod
    def _error(exc: urllib.error.HTTPError) -> CloudError:
        try:
            payload = json.loads(exc.read())
        except (ValueError, OSError):
            payload = {}
        error = payload.get("error") if isinstance(payload, dict) else None
        code = str((error or {}).get("code", "http_error"))
        message = str((error or {}).get("message", f"云端返回 HTTP {exc.code}"))
        return CloudError(exc.code, code, message)


__all__ = ["CloudClient", "CloudError"]
