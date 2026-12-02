"""最小 MCP stdio 服务端：只实现 tools 能力。

协议选择 2024-11-05 并在 initialize 里回它：官方客户端会在握手时接受服务端
给出的受支持版本，因此不必跟随最新修订；工具的调用形状在几个修订之间没有变化。

一行一条 JSON-RPC 消息（MCP stdio 传输的约定），不做 Content-Length 分帧。
"""

from __future__ import annotations

import json
import sys
from typing import IO, Any

from .client import CloudClient, CloudError
from .tools import TOOLS, call_tool

PROTOCOL_VERSION = "2024-11-05"
SUPPORTED_VERSIONS = {"2024-11-05", "2025-03-26", "2025-06-18"}
SERVER_NAME = "edu-harness"
SERVER_VERSION = "0.1.0"

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INTERNAL_ERROR = -32603


def handle(message: dict, client: CloudClient | None, allowed: set[str] | None = None) -> dict | None:
    """处理一条消息；通知返回 None（不回应）。"""
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        return _error(None, INVALID_REQUEST, "请求不是 JSON-RPC 2.0 消息")
    method = message.get("method")
    if not isinstance(method, str):
        return None  # 客户端发来的响应，本服务端不发请求，忽略
    if method.startswith("notifications/"):
        return None
    request_id = message.get("id")

    if method == "initialize":
        params = message.get("params") or {}
        requested = params.get("protocolVersion") if isinstance(params, dict) else None
        version = requested if requested in SUPPORTED_VERSIONS else PROTOCOL_VERSION
        return _result(
            request_id,
            {
                "protocolVersion": version,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            },
        )
    if method == "ping":
        return _result(request_id, {})
    if method == "tools/list":
        tools = TOOLS if allowed is None else [tool for tool in TOOLS if tool["name"] in allowed]
        return _result(request_id, {"tools": tools})
    if method == "tools/call":
        params = message.get("params") or {}
        name = params.get("name") if isinstance(params, dict) else None
        arguments = params.get("arguments") if isinstance(params, dict) else None
        if not isinstance(name, str):
            return _error(request_id, INVALID_REQUEST, "缺少工具名")
        if arguments is not None and not isinstance(arguments, dict):
            return _error(request_id, INVALID_REQUEST, "工具参数必须是对象")
        if client is None:
            return _result(request_id, _tool_error("客户端未初始化"))
        if allowed is not None and name not in allowed:
            return _result(request_id, _tool_error(f"能力未开放：{name}；请学校在管理端开启对应能力包"))
        try:
            text = call_tool(name, arguments or {}, client)
        except CloudError as exc:
            return _result(request_id, _tool_error(f"{exc.message}（{exc.code}）"))
        except Exception as exc:  # 未预期失败也回给模型，而不是让连接断掉
            return _result(request_id, _tool_error(f"工具执行失败：{type(exc).__name__}: {exc}"))
        return _result(request_id, {"content": [{"type": "text", "text": text}], "isError": False})
    return _error(request_id, METHOD_NOT_FOUND, f"不支持的方法：{method}")


def serve(stdin: IO[str], stdout: IO[str], client: CloudClient | None = None, allowed: set[str] | None = None) -> int:
    """读取 stdin 的每一行并响应；EOF 时正常退出。"""
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            _write(stdout, _error(None, PARSE_ERROR, "无法解析的消息"))
            continue
        response = handle(message, client, allowed)
        if response is not None:
            _write(stdout, response)
    return 0


def _write(stdout: IO[str], response: dict) -> None:
    stdout.write(json.dumps(response, ensure_ascii=False, separators=(",", ":")) + "\n")
    stdout.flush()


def _result(request_id: Any, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _error(request_id: Any, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def _tool_error(text: str) -> dict:
    return {"content": [{"type": "text", "text": text}], "isError": True}


def load_allowed(client: CloudClient) -> set[str] | None:
    """读取学校开启的能力包；无法确认授权时 fail-closed（返回空集，拒绝全部）。

    授权闸门不能 fail-open：云端不可达、返回非预期结构、或学校未开启任何能力包，
    都只能按「未授权」处理，否则学校关闭的能力包会在云端短暂不可达时被放行。
    """
    try:
        payload = client.get("/api/capabilities")
    except CloudError:
        return set()
    items = payload.get("items") if isinstance(payload, dict) else None
    if not isinstance(items, list):
        return set()
    tools: set[str] = set()
    for item in items:
        if isinstance(item, dict) and item.get("enabled") and isinstance(item.get("tools"), list):
            tools.update(str(name) for name in item["tools"])
    return tools


def main() -> int:
    # Windows 上以管道启动时，标准流默认按本地代码页（cp936）编解码；
    # 协议的线上格式是 UTF-8，不显式切换会让中文内容在宿主侧变成乱码或解析失败。
    for stream in (sys.stdin, sys.stdout):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="strict")
    client = CloudClient.from_env()
    allowed = load_allowed(client)
    return serve(sys.stdin, sys.stdout, client, allowed)


__all__ = ["PROTOCOL_VERSION", "handle", "main", "serve"]
