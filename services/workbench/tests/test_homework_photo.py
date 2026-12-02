import base64
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from PIL import Image

from app.core.errors import AppError, BadRequest
from app.domain.teaching import homework_photo


def encoded_image(fmt):
    stream = BytesIO()
    Image.new("RGB", (4, 3), color="white").save(stream, fmt)
    return base64.b64encode(stream.getvalue()).decode()


@pytest.mark.parametrize(("name", "fmt"), [("题图.jpg", "JPEG"), ("题图.png", "PNG")])
def test_recognize_photo_uses_center_only(name, fmt):
    encoded = encoded_image(fmt)
    settings = SimpleNamespace(token="test-session")
    with patch.object(homework_photo.Center, "post", return_value=SimpleNamespace(
        ok=True, data={"text": "  抄写题干  ", "engine": "test-vision"}
    )) as call:
        result = homework_photo.recognize_photo(settings, name, encoded)
        assert (result["text"],result["engine"]) == ("抄写题干","test-vision")
        assert result["requires_review"] and result["confidence"] is None
    args, options = call.call_args
    assert args == ("/api/vision/ocr", "test-session")
    assert options["json"] == {"image_base64": encoded, "prompt": homework_photo.PROMPT}


@pytest.mark.parametrize(("name", "data"), [
    ("a.pdf", "QQ=="), ("a.jpg", ""), ("a.jpg", "!"), ("a.jpg", "YWJjZA=="),
    ("a.jpg", encoded_image("PNG")), ("a.png", "A" * (4 * 1024 * 1024 + 1)),
])
def test_invalid_photo_never_calls_center(name, data):
    with patch.object(homework_photo.Center, "post") as call, pytest.raises(BadRequest):
        homework_photo.recognize_photo(SimpleNamespace(token="test-session"), name, data)
    call.assert_not_called()


@pytest.mark.parametrize(("result", "code"), [
    (SimpleNamespace(ok=False, data=None, error="离线"), "vision_unavailable"),
    (SimpleNamespace(ok=True, data={"text": " "}), "vision_empty"),
])
def test_recognize_photo_failure(result, code):
    with patch.object(homework_photo.Center, "post", return_value=result), pytest.raises(AppError) as err:
        homework_photo.recognize_photo(SimpleNamespace(token="test-session"), "a.jpg", encoded_image("JPEG"))
    assert err.value.code == code
