"""默认打开方式：按扩展名解析本机文件关联，取出真正会打开它的程序图标。"""

from __future__ import annotations

import sys

from app.domain import default_apps


def test_resolve_returns_shape_for_known_extension():
    info = default_apps.resolve_default_app(".docx")
    assert info["ext"] == ".docx"
    assert set(info) == {"ext", "prog_id", "name", "exe", "icon"}
    if sys.platform == "win32":
        assert info["prog_id"], "本机应能解析出 .docx 的关联程序"
        assert info["icon"].startswith("data:image/png;base64,")
    else:
        assert info["icon"] == ""


def test_unknown_extension_has_no_program():
    info = default_apps.resolve_default_app(".zzz-not-a-real-extension")
    assert info["name"] == ""
    assert info["icon"] == ""


def test_default_apps_endpoint(client):
    response = client.get("/api/default-apps?exts=.docx,.html")
    assert response.status_code == 200, response.text
    data = response.json()
    assert set(data) == {".docx", ".html"}
    for info in data.values():
        assert info["ext"] in (".docx", ".html")
