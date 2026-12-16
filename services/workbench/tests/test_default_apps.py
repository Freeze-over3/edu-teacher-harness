"""默认打开方式：按扩展名解析本机文件关联，取出真正会打开它的那个程序图标。"""

from __future__ import annotations

from app.domain import default_apps


def test_resolve_returns_shape_for_known_extension():
    info = default_apps.resolve_default_app(".docx")
    assert info["ext"] == ".docx"
    assert set(info) == {"ext", "prog_id", "name", "exe", "icon"}
    # 这台机器（CI 镜像）未必装了 Office / 浏览器关联：有关联时图标须是 PNG data URL，没有关联时留空
    if info["prog_id"]:
        assert info["icon"] == "" or info["icon"].startswith("data:image/png;base64,")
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
        assert info["icon"] == "" or info["icon"].startswith("data:image/png;base64,")
