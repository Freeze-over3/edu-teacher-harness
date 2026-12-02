"""入库前的视觉预处理：把图片/扫描页变成可检索的文字或说明。

政策（与 ADR-0017、教师确认规则一致）：
- 公开库 / 校本库：图片自动走多模态视觉；
- 教材正文、班级/学生、受控：必须教师逐次批准（approved=True）才处理；
  未批准时明确返回 skipped，只登记占位说明，不产生任何图像文本。

支持来源：png/jpg/webp 图片、pptx/docx 内嵌图片、pdf 页面（需要 pymupdf）。
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

from app.core.config import Settings
from app.core.errors import BadRequest
from app.domain import vision

MAX_IMAGES = 20
SENSITIVE_ZONES = ("class", "controlled")
PROMPT = (
    "这是教学资料中的一页或一张图。请输出：1) 图中文字（尽量完整，保留题目、表格与公式）；"
    "2) 图意说明（这张图在讲什么，一两句）。看不清就写“不确定”，不要编造。"
)


def _sensitive(zone: str, license_scope: str) -> bool:
    return zone in SENSITIVE_ZONES or license_scope == "textbook"


def _images_from_zip(data: bytes) -> list[bytes]:
    images: list[bytes] = []
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for name in archive.namelist():
            if name.startswith(("ppt/media/", "word/media/")) and name.lower().endswith(
                (".png", ".jpg", ".jpeg", ".webp", ".gif")
            ):
                images.append(archive.read(name))
    return images


def _images_from_pdf(data: bytes) -> list[bytes]:
    try:
        import fitz  # pymupdf
    except ImportError as exc:  # 明确报错，不静默跳过扫描件
        raise BadRequest("服务端未安装 PDF 渲染组件（pymupdf）", code="pdf_render_unavailable") from exc
    images: list[bytes] = []
    with fitz.open(stream=data, filetype="pdf") as document:
        for page in document:
            pixmap = page.get_pixmap(dpi=150)
            images.append(pixmap.tobytes("png"))
    return images


def collect_images(data: bytes, filename: str) -> list[bytes]:
    suffix = Path(filename).suffix.lower()
    if suffix in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
        return [data]
    if suffix in (".pptx", ".docx"):
        return _images_from_zip(data)
    if suffix == ".pdf":
        return _images_from_pdf(data)
    return []


def prepare(
    settings: Settings,
    *,
    data: bytes,
    filename: str,
    zone: str,
    license_scope: str,
    approved: bool,
) -> dict:
    images = collect_images(data, filename)
    if not images:
        return {"status": "no_images", "images": 0, "text": "", "blocks": [], "note": "这个文件没有可识别的图片"}
    if len(images) > MAX_IMAGES:
        raise BadRequest(f"单次最多处理 {MAX_IMAGES} 张图片", code="too_many_images")
    if _sensitive(zone, license_scope):
        if not approved:
            return {
                "status": "skipped",
                "images": len(images),
                "text": "",
                "blocks": [],
                "note": "教材/班级/受控图片需要教师批准后才会做视觉识别",
            }
    blocks = []
    for index, raw in enumerate(images, start=1):
        result = vision.analyze(settings, __import__("base64").b64encode(raw).decode("ascii"), PROMPT)
        text = str(result.get("text") or "").strip()
        blocks.append({"index": index, "text": text})
    merged = "\n\n".join(f"### 图片 {block['index']}（模型识别，待核对）\n{block['text']}" for block in blocks if block["text"])
    return {
        "status": "processed" if merged else "empty",
        "images": len(images),
        "text": merged,
        "blocks": blocks,
        "note": "识别结果按不可信材料对待，入库后标“待核对”",
    }


__all__ = ["collect_images", "prepare"]
