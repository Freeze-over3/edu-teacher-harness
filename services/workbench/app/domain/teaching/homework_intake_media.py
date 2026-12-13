"""把整叠扫描件、题图和群文件包逐页转成可校对的图像。"""
from io import BytesIO
from pathlib import PurePosixPath
from zipfile import ZipFile, BadZipFile

from app.core.errors import BadRequest

MAX_PAGES = 100
MAX_BYTES = 32 * 1024**2
MAX_PIXELS = 20_000_000
IMAGE_TYPES = (".png", ".jpg", ".jpeg")


def _page_parts(image):
    """优先沿整页分隔带切；仅对明显的长卷尝试寻找页间白边。"""
    small = image.convert("L").resize((48, image.height))
    rows = small.tobytes()
    cuts = []
    run_start, previous = 0, ""
    for y in range(image.height + 1):
        line = rows[y*48:(y+1)*48]
        kind = ""
        if line:
            sample = line[2:-2]
            if max(sample)-min(sample) < 9 and 105 < min(sample) < 210:
                kind = "divider"
            elif image.height > image.width*2.4 and min(sample) > 248:
                kind = "white"
        if kind == previous:
            continue
        if previous and run_start > (cuts[-1][1] if cuts else 0)+image.width*0.32 and image.height-y > image.width*0.32:
            minimum = max(8, image.width*0.016) if previous == "divider" else max(24, image.width*0.07)
            if y-run_start >= minimum:
                cuts.append((run_start,y))
        run_start, previous = y, kind
    start = 0
    for top, bottom in cuts:
        yield image.crop((0,start,image.width,top))
        start = bottom
    yield image.crop((0,start,image.width,image.height))


def _pages(name, data):
    # pymupdf / PIL 导入较慢，按需导入，避免拖慢本机服务冷启动。
    import pymupdf
    from PIL import Image, ImageOps
    ext = PurePosixPath(name).suffix.lower()
    if ext in IMAGE_TYPES:
        with Image.open(BytesIO(data), formats=["PNG", "JPEG"]) as im:
            if im.width*im.height > MAX_PIXELS or max(im.size)>32000 or getattr(im, "n_frames", 1) != 1:
                raise BadRequest("单图最多支持 2000 万像素、最长边 32000 像素且须为单帧")
            rgb = ImageOps.exif_transpose(im).convert("RGB")
        for n, page in enumerate(_page_parts(rgb), 1):
            yield name, n, page
    elif ext == ".pdf":
        with pymupdf.open(stream=data,filetype="pdf") as doc:
            if doc.needs_pass or not 1 <= len(doc) <= MAX_PAGES:
                raise BadRequest("请上传不带密码、1 至 100 页的 PDF")
            for n,page in enumerate(doc, 1):
                area = page.rect
                if area.is_empty or area.is_infinite:
                    raise BadRequest("扫描页尺寸无效")
                scale = min(2.0, 1800 / max(area.width,area.height))
                pix = page.get_pixmap(matrix=pymupdf.Matrix(scale,scale), colorspace=pymupdf.csRGB, alpha=False)
                yield name, n, Image.frombytes("RGB", (pix.width,pix.height), pix.samples)
    else:
        raise BadRequest("支持 JPG、PNG、PDF 和群文件 ZIP")


def pages(filename, data):
    from PIL import Image
    name = PurePosixPath(filename.replace("\\","/")).name
    if not data or len(data)>MAX_BYTES:
        raise BadRequest("每个文件须小于等于 32 MiB")
    try:
        if name.lower().endswith(".zip"):
            with ZipFile(BytesIO(data)) as zip_file:
                files=[i for i in zip_file.infolist() if not i.is_dir() and not i.filename.startswith("__MACOSX/")
                       and PurePosixPath(i.filename).suffix.lower() in (*IMAGE_TYPES, ".pdf")]
                if not 1 <= len(files) <= MAX_PAGES or sum(i.file_size for i in files)>64*1024**2:
                    raise BadRequest("压缩包须包含 1 至 100 个答卷文件，解包总量最多 64 MiB")
                for info in files:
                    if info.flag_bits & 1 or info.file_size>MAX_BYTES:
                        raise BadRequest("压缩包中的答卷不支持加密，单项最多 32 MiB")
                    yield from _pages(PurePosixPath(info.filename).name, zip_file.read(info))
        else:
            yield from _pages(name,data)
    except (OSError, ValueError, RuntimeError, BadZipFile, Image.DecompressionBombError) as exc:
        raise BadRequest("答卷文件损坏或无法读取，请重新选择") from exc

