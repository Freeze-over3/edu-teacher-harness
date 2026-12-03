"""教案/课件预览 PDF：用 DSH 自带的 libreoffice-kit 转成 PDF，前端用 iframe 按文档样式展示。"""

from __future__ import annotations

import hashlib
import io
import shutil
import subprocess
import threading
import uuid
from pathlib import Path

from app.core.errors import BadRequest, AppError

TIMEOUT = 180
_LOCKS: dict[str, threading.Lock] = {}
_LOCKS_GUARD = threading.Lock()


def _key_lock(key: str) -> threading.Lock:
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(key, threading.Lock())


def _find_cli(start: Path) -> Path:
    for parent in [start, *start.parents]:
        candidate = parent / "packages" / "composition" / "node_modules" / "@deepseek-ai" / "libreoffice-kit" / "lib" / "cli.js"
        if candidate.is_file():
            return candidate
    raise AppError(500, "libreoffice_kit_missing", "找不到内置的 libreoffice-kit")


def _cache_key(body: bytes, cache_key: str | None) -> str:
    if cache_key:
        return "k-" + hashlib.sha256(cache_key.encode("utf-8")).hexdigest()
    return hashlib.sha256(body).hexdigest()


def _pdf_cache_path(settings, key: str) -> Path:
    return settings.files_dir / "previews" / f"{key}.pdf"


def _page_cache_path(settings, key: str, page_no: int) -> Path:
    return settings.files_dir / "previews" / "pages" / key / f"{page_no}.png"


def cached_page(settings, *, cache_key: str, page_no: int) -> bytes | None:
    cached = _page_cache_path(settings, _cache_key(b"", cache_key), page_no)
    return cached.read_bytes() if cached.is_file() else None


def cached_page_count(settings, *, cache_key: str) -> int | None:
    import fitz
    cached = _pdf_cache_path(settings, _cache_key(b"", cache_key))
    if not cached.is_file():
        return None
    document = fitz.open(stream=cached.read_bytes(), filetype="pdf")
    try:
        return int(document.page_count)
    finally:
        document.close()


def render_pdf(settings, *, filename: str, body: bytes, cache_key: str | None = None) -> bytes:
    suffix = Path(filename).suffix.lower()
    if suffix not in (".docx", ".pptx"):
        raise BadRequest("只支持预览 .docx 与 .pptx", code="unsupported_preview")
    digest = _cache_key(body, cache_key)
    cache_dir = settings.files_dir / "previews"
    cache_dir.mkdir(parents=True, exist_ok=True)
    cached = cache_dir / f"{digest}.pdf"
    if cached.is_file():
        return cached.read_bytes()

    with _key_lock(digest):
        if cached.is_file():
            return cached.read_bytes()
        return _render_pdf_locked(settings, body=body, suffix=suffix, cached=cached, cache_dir=cache_dir)


def _render_pdf_locked(settings, *, body: bytes, suffix: str, cached: Path, cache_dir: Path) -> bytes:
    node = shutil.which("node")
    if not node:
        raise AppError(500, "node_missing", "本机没有 Node.js，无法渲染 PDF 预览")
    cli = _find_cli(Path(__file__).resolve())
    work = cache_dir / f"tmp-{uuid.uuid4().hex}"
    work.mkdir(parents=True, exist_ok=True)
    source = work / f"input{suffix}"
    target = work / "preview.pdf"
    try:
        source.write_bytes(body)
        completed = subprocess.run(
            [node, str(cli), "convert", "--input", str(source), "--output", str(target)],
            capture_output=True,
            text=True,
            timeout=TIMEOUT,
        )
        if completed.returncode != 0 or not target.is_file():
            detail = (completed.stderr or completed.stdout or "").strip()[-300:]
            raise AppError(500, "preview_failed", "文档预览转换失败：" + (detail or "未知错误"))
        payload = target.read_bytes()
        cached.write_bytes(payload)
        return payload
    except subprocess.TimeoutExpired as exc:
        raise AppError(504, "preview_timeout", "文档预览转换超时") from exc
    finally:
        shutil.rmtree(work, ignore_errors=True)


def page_count(settings, *, filename: str, body: bytes, cache_key: str | None = None) -> int:
    import fitz
    payload = render_pdf(settings, filename=filename, body=body, cache_key=cache_key)
    document = fitz.open(stream=payload, filetype="pdf")
    try:
        return int(document.page_count)
    finally:
        document.close()


def render_page(settings, *, filename: str, body: bytes, page_no: int, cache_key: str | None = None) -> bytes:
    import fitz
    digest = _cache_key(body, cache_key)
    page_cache = settings.files_dir / "previews" / "pages" / digest
    cached = page_cache / f"{page_no}.png"
    if cached.is_file():
        return cached.read_bytes()
    payload = render_pdf(settings, filename=filename, body=body, cache_key=cache_key)
    document = fitz.open(stream=payload, filetype="pdf")
    try:
        if page_no < 1 or page_no > document.page_count:
            raise BadRequest("页码超出范围", code="bad_page")
        page = document.load_page(page_no - 1)
        pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
        image = pixmap.tobytes("png")
        page_cache.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(image)
        return image
    finally:
        document.close()


__all__ = ["cached_page", "cached_page_count", "page_count", "render_page", "render_pdf"]
