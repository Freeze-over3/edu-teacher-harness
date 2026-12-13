"""图片读取的目录边界：越界路径、非图片扩展名、缺失文件都必须是 400。

对应修复：/kb/vision 只能在资料目录内读图，越界路径不外传；/knowledge/import-file
的 base64 解不开要 400；/textbook/points 的查询参数改用 params 传递。
"""

from __future__ import annotations

from app.api.deps import CenterResult


class _FakeCenter:
    def __init__(self) -> None:
        self.posts: list[tuple[str, dict]] = []
        self.gets: list[tuple[str, dict]] = []

    def post(self, path, token, *, json=None, timeout=None):
        self.posts.append((path, json or {}))
        return CenterResult(True, {"text": "识别结果"}, "")

    def get(self, path, token, *, params=None):
        self.gets.append((path, params or {}))
        return CenterResult(True, {"items": []}, "")


def _write_image(settings, name: str = "教材页.png", data: bytes = b"\x89PNG\r\n\x1a\n"):
    path = settings.documents_dir / "knowledge" / "personal" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def test_vision_rejects_path_outside_managed_roots(client, settings, tmp_path):
    fake = _FakeCenter()
    client.app.state.center = fake
    outside = tmp_path / "secret.png"
    outside.parent.mkdir(parents=True, exist_ok=True)
    outside.write_bytes(b"\x89PNG")

    response = client.post("/api/kb/vision", json={"path": str(outside)})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "outside_documents"
    # 越界的文件一个字节都不该发出去
    assert fake.posts == []


def test_vision_reads_image_inside_workspace_root(client, settings):
    """教师工作区里的图片要能读：edu_read_image 工具传的就是工作区绝对路径。"""
    fake = _FakeCenter()
    client.app.state.center = fake
    image = settings.workspace_root / "教材页.png"
    image.parent.mkdir(parents=True, exist_ok=True)
    image.write_bytes(b"\x89PNG\r\n\x1a\n")

    response = client.post("/api/kb/vision", json={"path": str(image)})
    assert response.status_code == 200, response.text
    assert fake.posts and fake.posts[0][0] == "/api/vision/ocr"


def test_vision_rejects_directory_traversal(client, settings):
    fake = _FakeCenter()
    client.app.state.center = fake
    escape = settings.documents_dir / ".." / "outside.png"

    response = client.post("/api/kb/vision", json={"path": str(escape)})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "outside_documents"
    assert fake.posts == []


def test_vision_rejects_non_image_and_missing_file(client, settings):
    fake = _FakeCenter()
    client.app.state.center = fake
    text_file = settings.documents_dir / "knowledge" / "personal" / "讲义.txt"
    text_file.parent.mkdir(parents=True, exist_ok=True)
    text_file.write_text("不是图片", encoding="utf-8")

    unsupported = client.post("/api/kb/vision", json={"path": str(text_file)})
    assert unsupported.status_code == 400
    assert unsupported.json()["error"]["code"] == "unsupported_image"

    missing = client.post("/api/kb/vision", json={"path": str(text_file.with_suffix(".png"))})
    assert missing.status_code == 400
    assert missing.json()["error"]["code"] == "image_missing"
    assert fake.posts == []


def test_vision_reads_image_inside_documents(client, settings):
    fake = _FakeCenter()
    client.app.state.center = fake
    image = _write_image(settings)

    response = client.post("/api/kb/vision", json={"path": str(image), "prompt": "读出公式"})
    assert response.status_code == 200, response.text
    assert response.json()["text"] == "识别结果"
    path, payload = fake.posts[0]
    assert path == "/api/vision/ocr"
    assert payload["prompt"] == "读出公式"
    assert payload["image_base64"]


def test_import_file_rejects_invalid_base64(client):
    response = client.post("/api/knowledge/import-file", json={"filename": "a.txt", "data": "not-base64!!"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "bad_base64"


def test_textbook_points_uses_query_params(client):
    fake = _FakeCenter()
    client.app.state.center = fake
    response = client.get("/api/textbook/points?subject=数学&grade=九年级&unit=二次函数&x=1")
    assert response.status_code == 200, response.text
    path, params = fake.gets[0]
    assert path == "/api/kb/textbook/points"
    assert params["subject"] == "数学"
    assert params["unit"] == "二次函数"
