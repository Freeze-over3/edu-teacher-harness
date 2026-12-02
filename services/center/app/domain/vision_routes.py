"""图像理解路由：教师上传/选中的图片 → 多模态模型 → 文字与要点。"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import Principal, current_principal, get_settings
from app.core.config import Settings
from app.domain import vision

router = APIRouter(prefix="/api/vision", tags=["vision"])


class ImageIn(BaseModel):
    image_base64: str = Field(min_length=16, max_length=12_000_000)
    prompt: str = Field(default="", max_length=500)


@router.post("/ocr")
def analyze_image(
    payload: ImageIn,
    principal: Principal = Depends(current_principal),
    settings: Settings = Depends(get_settings),
) -> dict:
    return vision.analyze(settings, payload.image_base64, payload.prompt)
